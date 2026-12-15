---
title: Distributed systems
nav: Distributed systems
eyebrow: Distributed systems
summary: How the processes and machines cooperate. PostgreSQL is both system of record and queue, work is leased, effects are idempotent, and one model spans two nodes.
---

<div class="keypoints" markdown="1">

- PostgreSQL is the system of record and the work queue. Redis holds coordination state only, never prompts, replies, or user ids.
- All background work follows one pattern: leased claims, renewed leases, exactly-once slots, retries with a deadline, and fair claiming across people.
- Durable runs keep agent effects safe through crashes. Each action is recorded before dispatch, replayed by its idempotency key, and reconciled rather than blindly retried when its outcome is unknown.
- The model tier is a two-node tensor-parallel group. The application owns admission and priority, and fails honestly when a node is gone.

</div>

## Who talks to whom

| From → to | Protocol | Mode | When the far side is down |
| --- | --- | --- | --- |
| Browser → gateway | HTTPS through a Cloudflare tunnel; SSE for replies | Sync, streaming | Site unreachable; nothing is queued |
| Gateway → API | HTTP, with DNS re-resolved per request | Sync | 502 until the backend returns; no gateway restart needed |
| API → model servers | OpenAI-compatible HTTP, streaming | Sync | The turn fails with a stated reason; no weaker model substitutes silently |
| API → PostgreSQL and Redis | asyncpg pool; Redis protocol | Sync | Requests fail; login admission fails closed |
| Worker → PostgreSQL | Leased claims over SQL | Async | Leases lapse and the work is reclaimed |
| Worker → Mac bridge | MCP over HTTP, polled every 3 s, or 1.5 s during a conversation | Async | Texts wait on the Mac; the cursor resumes |
| Backend → desktop (ComfyUI, Docling) | HTTP, after a health probe | Sync, or queued | Images: "that machine is off, try later". Documents: a durable parse queue |
| spark1 ↔ spark2 | NCCL over RoCE, tensor-parallel collectives | Every token | The model is down; there is no replica |
| PostgreSQL → spark2 and the Mac | Nightly dump | Batch | The next run retries; a freshness check flags a missed backup |

## One queue pattern for all background work

Scout sweeps, scheduled tasks, and agent runs are rows in PostgreSQL, not messages in a broker. All three follow the same rules:

- **Leased claims.** A worker claims a row under a lease and renews it while working. If the worker crashes, the row is reclaimed when its lease lapses.
- **Exactly-once slots.** Each scheduled firing is unique on (task, scheduled time), so two workers cannot run the same slot.
- **Retry with a deadline.** A failure retries until its deadline and then closes, so a failing job never blocks the pass.
- **Fair claiming.** Runs are claimed by how many the same person already has running, then by age, so one person's queue cannot occupy every worker.
- **Typed work.** A worker claims only the kinds of work it hosts, so hosts sharing a table never take each other's work.

The queue lives in the database rather than a broker for three reasons. The work and its data commit in one transaction, there is one less system to operate, and the volume (hundreds of jobs a day) is far below what row leasing handles. A broker becomes worthwhile once claim contention or throughput becomes the problem rather than correctness ([Scalability](07-scalability.md)).

![Tasks and skills](../diagrams/scheduled-tasks-subsystem.svg "How a request becomes a durable task and later runs as an ordinary turn.")

A scheduled task is the person's own instruction, replayed later as an ordinary turn under their identity, so nothing conversational has to be reimplemented for the background path.

## Durable runs

A run is the turn's step loop hosted by a worker over leased rows. It survives restarts, can wait for a person, can be cancelled, and finishes only on evidence ([design](../RUNS_ARCHITECTURE.md)).

![Durable runs](../diagrams/agent-runs-subsystem.svg "Leased runs, recorded actions, approvals, resume, and cancel.")

| Guarantee | Mechanism |
| --- | --- |
| A crash never loses track of an effect | The action row is written as `dispatched` before the call and closed after it |
| A completed step is never redone | On resume, the step's idempotency key finds the earlier row, and its recorded outcome stands in for the call |
| An unknown outcome is never retried blind | The run's world is asked to reconcile; if it cannot tell, the run fails with `unknown_effect` for a person to review |
| An approval authorises exactly one call | It is bound to the tool and a hash of the arguments, carries an expiry, and is consumed once |
| Cancellation is safe | Checked before every decision and honoured between steps |
| "Done" means verified | Acceptance criteria written when the run is created are checked; the model naming no further step does not count as completion |
| A run calls only what it was granted | Each kind of run has an allowlist of tools, checked before dispatch; a violation fails the run without retry |

**Tested under load and failure.** Three concurrent workers on one table processed 24 runs for 6 people. Every run completed, every effect happened exactly once, no run was held twice, and no receipt was missing. A drill kills a worker process mid-step and resumes the run elsewhere.

Most of the work was idempotency. A checkpointer that re-executes a step from the top still repeats the step's effect unless every effect is keyed, which is why a framework checkpointer was rejected as a substitute.

## Consistency and coordination

- **One system of record.** Rows, vectors, and work queues share one PostgreSQL, so related writes commit together. Advisory locks serialise writes that share a natural key.
- **Files and rows cannot commit atomically.** Deleting a row and its bytes spans a database and a filesystem, so storage leaks even when every call site is correct. A collector reconciles the two. On one run it found 460 MB of 556 MB unreachable. It only reports unless run with `--apply`.
- **Redis is disposable coordination.** It holds the model-execution lease, login attempt windows, and the iMessage cursor. Losing it costs a retry, not data.
- **Provenance belongs to the record.** Image lineage is an indexed `parent_artifact_id`, walked by one bounded recursive query that checks ownership at every hop. It is never reconstructed from whichever rows a search happened to return.

## The model tier

- **Tensor parallelism across nodes.** The original FP8 checkpoint loaded about 149 GiB, more than one 121.7 GiB node holds, so every layer is split across both Sparks and every token needs collectives over RoCE. The final runtime kept the same two-node layout. Pipeline parallelism would leave one node idle per stage.
- **Admission and priority.** The server admits six concurrent sequences, and the limit is foreground latency, not memory. A Redis lease gives chat priority over background deck work, and the deck worker releases the lease between slides so a waiting chat can go first.
- **Shared failure.** A wedged rank takes the model down while systemd still reports it `active`, so readiness is judged by an end-to-end request rather than by process state.
- **The network is part of the model.** The QSFP port appears as two virtual NICs, and addressing only one halves collective bandwidth (98 Gb/s against 161). The serving script must be byte-identical on both nodes, or startup hangs in NCCL.

## Channels

![iMessage bridge](../diagrams/imessage-bridge.svg "How a text from an allowed sender becomes a full turn and returns through the Mac.")

Only the Mac can read or send iMessages, so the bridge runs there as an MCP server and the backend polls it. The Mac decides who may be heard: messages from strangers are filtered inside the bridge process and never leave it. Polling faster during a conversation cut the wait for a reply from about 6 s to 1.5 s. A cursor and dedup receipts make sure each message is processed once, even when a poll repeats.
