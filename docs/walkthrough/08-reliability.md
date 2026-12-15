---
title: Reliability
nav: Reliability
eyebrow: System reliability
summary: How AniOS behaves when a part of it fails, how it proves it is healthy, and how its data survives the loss of a machine.
---

<div class="keypoints" markdown="1">

- Every dependency has a declared failure behaviour: degrade to a weaker answer, park the work and retry, or say plainly that the capability is unavailable. Nothing fails by guessing.
- Health is proven by exercising the path a user takes. Several outages here happened while every health check was green.
- Work that must happen once is recorded before it is dispatched and reconciled after a crash, never retried blind.
- Data survives the loss of a disk: nightly dumps on three machines, WAL archived every five minutes, and both restore paths rehearsed end to end.

</div>

## Failure modes

| Failure | What the person sees | Mechanism |
| --- | --- | --- |
| Backend restarting or database unreachable | An iMessage is held, one "give me a minute" reply follows, then an answer or an apology | Parked and retried on every poll for ten minutes; the bridge cursor moves only after a message is handled |
| Worker or Mac offline | Nothing is lost; replies arrive late | The Messages database is the ledger, read from the last handled message when the worker returns |
| Worker crashes mid-step | The run finishes on another worker | Leases expire and another worker claims the run. A step dispatched without a recorded outcome is reconciled, never repeated |
| Image machine off | "The machine that runs image generation is off; try again later" | The desktop GPU is declared intermittent; the reply never tells the person to start it |
| Web search provider down | A slower or thinner answer | Tavily, then Brave; a repeated question within 30 minutes is answered from the previous result |
| Reranker weights absent | Slightly worse ordering | Fail-soft: the embedding order is kept |
| Embedding model replaced | "Not yet rebuilt" for affected items, never a wrong match | Every vector carries a model and scheme signature; retrieval filters on it; one idempotent backfill rebuilds a space |
| Model output truncated | A visible failure, not plausible text | vLLM returns empty content on truncation, and decisions are grammar-constrained, so a cut-off answer cannot parse as a valid one |
| A client stops mid-transaction | Nothing; the lock is released | `idle_in_transaction_session_timeout` ends the session after five minutes. Before it existed, one such session held a lock for fifteen hours and stalled three deploys |
| Redis restarts | At most about a second of coordination state | Append-only file with `everysec` fsync. Everything in Redis expires or can be rebuilt; losing the bridge cursor replays recent messages rather than dropping them |
| Trace collector unreachable | Nothing | Spans are batched and dropped in the background; tracing never blocks a request |
| Alert path unreachable | Nothing; the failure is logged | An alert that fails must never itself become a failure |

## Degradation policy

1. **Say so rather than guess.** An unavailable capability is reported as unavailable. Before this was explicit, an image edit sent while the image server was down became an ordinary chat turn, and the model replied that it could not edit images: an outage that read as a refusal.
2. **Fail closed where safety depends on it.** Web queries and tool arguments bound for third-party servers pass one central egress screen. Login and registration refuse requests when the shared rate limiter is unavailable, rather than admitting them unthrottled.
3. **Fail soft on ranking aids.** Rerankers and cross-encoders improve an order; their absence never removes results.
4. **A loud failure beats plausible output.** Empty content on truncation is preferred to a truncated chain of thought returned as an answer, which one inference engine did.
5. **Never repeat an external effect blindly.** A retry is allowed only where the tool's contract declares it replay-safe; otherwise the outcome is reconciled first.

## Health that tells the truth

The backend's `/health` route answers without touching a dependency. It proves the process is alive and nothing more, and each of these outages happened while a check like it was green:

| Outage | What reported healthy |
| --- | --- |
| Containers resolved the Sparks' `.local` names to nothing, so every model and database call failed | `/health` returned 200 |
| A loopback port binding refused every new database connection for an hour | `/health` returned 200 |
| The gateway cached a recreated backend's old IP and returned 502 to every user for hours | Both containers reported healthy |
| The image server lost its CUDA context; every GPU call failed | Its web page returned 200 |
| A tensor-parallel rank wedged during start-up | systemd showed the unit active and running |
| The tunnel service ran with no arguments and registered no connector for an hour | Windows reported the service as Running |

What replaced them checks the path a request takes:

- **The serving path.** After every deploy, a request through the gateway to an authenticated route must return 401. A 502 means the gateway cannot reach the backend; a 200 from a static page would prove nothing.
- **Every capability.** The journey sweep walks each capability over HTTP as a real guest account and asserts on the reply, the database row it should have changed, and the turn's trace.
- **Public ingress.** Checked from inside a container against every published address, because on the host some ingress resolved back to the local machine and returned 200 while the public path was dead.
- **Backups.** A weekly check asks whether every copy holds a dump newer than 36 hours, which catches a timer that silently stopped firing. `pg_stat_archiver.failed_count` covers the WAL archive.
- **Paging.** A failed backup job, a stale backup copy, and a red post-deploy check page the operator through the iMessage bridge. The bridge was once down for nine days before anyone noticed; that is why alerts exist.

## Data durability

| Layer | Mechanism | Recovery point |
| --- | --- | --- |
| Logical dump | Nightly at 03:30, kept 30 days, on spark1 and mirrored to spark2 and the Mac | Last night |
| Point-in-time recovery | WAL archived with a five-minute `archive_timeout`; a nightly base backup; a week of both | Up to five minutes on spark1; up to a day of archive on the mirrors |
| Coordination state | Redis append-only file | About one second |
| Sensitive columns | Encrypted in the application; the key is escrowed away from every backup | A dump without the key is unreadable by design |

Both restore paths were rehearsed against live data rather than assumed:

- **Restore from a dump** (2026-08-23): every table loaded into a scratch database with `ON_ERROR_STOP`, 37 tables and 2,506 rows identical to live, and 65 of 65 sampled encrypted values decrypted with the escrowed key. The second check matters most. It distinguishes a backup from a file.
- **Point-in-time recovery** (2026-08-25): the newest base backup plus archived WAL promoted in a scratch container with the same newest conversation turn as live. The rehearsal found two silent failures that were then fixed: a new archive volume owned by root, so archiving failed without an error, and a recovery target later than the last commit, which Postgres refuses to promote.

**Known limits.** Every copy is in one house, so the backups survive a failed disk but not a fire. The dump encrypts sensitive columns but not the file. Alerts depend on the bridge they would report on.

## Correctness under concurrency

- **Exactly once.** Scheduled slots and durable-run steps are claimed under leases and recorded before dispatch. A capacity test ran 24 runs for 6 people on 3 competing workers: every run completed once, with every receipt present.
- **Approvals cannot be replayed.** An approval binds to a hash of the exact arguments, expires, and is consumed once.
- **Ownership at every hop.** Retrieval that walks lineage (an edited image back to its original) checks ownership at each step inside one bounded recursive query.
- **Storage leaks are expected.** Deleting a row and its bytes cannot be one atomic act across a database and a filesystem. A sweep reclaims orphaned files and verifies the reference set before deleting anything; it once found 460 MB of 556 MB unreachable.
