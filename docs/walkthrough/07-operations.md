---
title: Operational excellence
nav: Operations
eyebrow: Operational excellence
summary: How a change reaches production, what each test layer proves, how the running system is observed, and how an incident becomes a permanent fix.
---

<div class="keypoints" markdown="1">

- There is one deploy path. It gates the exact commit in its own worktree before touching anything, so a failed gate changes nothing.
- Tests are layered by what they prove. Model behaviour is tested against the real model, and in the gate a skipped test counts as a failure.
- Observability is shaped by what the operator actually sees: pages to a phone, a written post-deploy verdict, and a decrypted trace of any turn.
- Every incident ends in a mechanism: a test, a gate, or a configuration change. A trap that relies on someone remembering it eventually fires.

</div>

## The deploy pipeline

Pushing to git changes nothing. Deploying is a deliberate, manual step, because the public URL has real users and rebuilding on push turns a typo into an outage someone else notices first.

<div class="steps" markdown="1">

1. **Lock and check.** One deploy at a time, enforced with a file lock. The script refuses to start during the nightly batch window and warns when the checkout is not the commit last deployed.
2. **Gate in isolation.** The target commit is checked out in its own worktree against its own test database. The unit suite runs first (2,513 tests, about 2 minutes), then the routing gate: functional tests against the real models, including the 124-case routing matrix (about 20 minutes).
3. **Back up, then migrate.** A fresh dump comes before any schema change, and the migration runs before the code that expects it.
4. **Build, tag, restart.** Only the images whose inputs changed are rebuilt, tagged with the commit SHA, and restarted. A failure between moving the checkout and restarting puts the checkout and the image tags back.
5. **Verify live.** Every deploy checks the serving path through the gateway. A change to search or routing also runs the 55-journey sweep and the search harness. A red result pages the operator and is written to a status file the next session reads.

</div>

The pipeline was tuned from measurement. Four deploys on 2026-09-03 each took 56 minutes, nearly all of it model-bound. Since then:

| Change | Effect |
| --- | --- |
| Post-deploy checks detached from the deploy | 40 minutes no longer spent waiting on a system that was already serving |
| A short path for frontend and documentation changes | No unit suite, model gate, backup, or migration for a diff the backend cannot see |
| The credit-consuming sweep only when search or routing changed | Deploy sweeps had spent 344 of the month's 403 paid searches |
| Gate first, touch second (2026-10-02) | Previously a failed gate left scheduled jobs and the dev server running code that had just failed |

`--skip-gate` exists on purpose. A model-backed gate can flake, and a hotfix that cannot ship is a worse outage than the regression the gate guards against. Using it is the operator's decision.

## What each test layer proves

| Layer | Proves | Runs |
| --- | --- | --- |
| Unit and structure (`backend/tests/`) | Wiring: a call is made, a schema is shaped, a failure degrades safely, module boundaries hold | Every backend deploy |
| Functional (`backend/tests/functional/`, 523 tests) | What the real model answers, asserted on properties rather than wording | The routing subset on every backend deploy; all on demand |
| Routing matrix (124 cases) | Tool selection, with a per-tool accuracy floor | Every backend deploy |
| Journey sweep (55 journeys) | Each capability end to end over HTTP: the reply, the database row it should change, and the turn's trace | After deploys that touch search or routing |
| Browser end-to-end (Playwright) | What a person sees and can do | On interface changes |
| Drills | A worker killed mid-step; 24 runs on 3 competing workers | On demand |
| Coverage guard | Fails when a tool has no live test, a capability has no journey, or a prompt names no test that pins it | Every backend deploy |

The rules that make these layers trustworthy:

- **A skip is a failure.** Functional tests skip when no model is reachable, which is right on a laptop and wrong in a gate. In the gate, "the models were down" and "the prompts still work" must not both read as green.
- **Assert on properties, not wording.** An interest becomes more than two words; a subject carries no place or date; a page saying the event is over is reported as over. A reworded prompt survives; a changed behaviour fails.
- **A real defect is marked, never loosened.** A failing functional test becomes an expected failure with the evidence in its reason. Loosening the assertion turns a finding into a false clean run.
- **Measure rates, not single runs.** Judgements vary even at temperature 0, so decisions are sampled repeatedly with the cache cleared between passes. Loops are measured as whole paths, because three steps at 90% each succeed 73% of the time end to end.
- **Gate on the weakest category.** A routing matrix once printed PASS overall while its no-tool cases stood at 55 of 75. Floors are now enforced per tool.
- **Write cases from real sentences.** Every incident over two days in August was a phrasing the tests had not imagined ("DC" for Arlington, "adjust this" for moving a reminder), so test cases are drawn from what people actually typed.

## Observability

| Question | Instrument |
| --- | --- |
| Why did a turn do that? | `explain_turn` decrypts a person's recent turns with what each decided and did: the route chosen, the task picked, the memories saved, and whether a search ran. Full prompt capture is a separate switch |
| Is the deployed system serving? | The post-deploy verdict, written to a status file and paged when red |
| Are the backups real? | Nightly-job failure pages, a weekly freshness check on every copy, and the WAL archiver's failure count |
| Is the model running the configuration we think? | The inference server's boot log, whose non-default arguments line is diffed against the documented flag table after every change |
| Did quality move? | Evaluation runs filed per commit under `docs/evals/runs/`, with per-category comparison against history |
| Where is time spent? | OpenTelemetry spans, off by default and carrying no conversation content |
| Is the memory store healthy? | Prometheus-compatible gauges: expiry backlog, stale vectors, invariant violations, database latency |

**Gap.** The gauges are exposed but nothing scrapes them into a time series, and there are no SLOs or dashboards. With one operator, pages and verdict files were the better investment. Model-labelled metrics and SLOs are part of the scaling target.

## Incident practice

1. **Find the earliest divergence.** Start from the first turn or step where the system departed from the expected path, not from the symptom the person reported.
2. **Verify against the running system.** A rebuilt image, a stale container, and an edited file are three different states. Ask the live system what it actually has.
3. **Fix the structure, not the habit.** The gateway once needed a manual restart after every backend rebuild, and the runbook said so for months. It still caused hours of 502s, so the configuration was changed to resolve the backend on every request. Two tests guard it: one checks the configuration's shape, the other restarts the backend on a new address and asserts the gateway follows it.
4. **Record what the code cannot show.** Traps that cost real time or data, and cannot be discovered by reading the code, are written into the repository's agent instructions, which every contributor and coding agent reads before working.
5. **Report with evidence.** A completion report marks each criterion VERIFIED, FAILED, or UNVERIFIED, with the numbers.

## Selected operational traps

| Trap | What it cost | What changed |
| --- | --- | --- |
| A value in `.env` overrides a raised default in compose | A raised token limit had no effect | Change every place that sets a value, then read it back from the running container |
| Each service declares an explicit environment allowlist | A new setting reached nothing, three separate times | New keys go into compose for every service that reads them, proven with `printenv` |
| The unit gate runs before migrations | A commit adding a column failed its own deploy | Additive migrations are applied ahead of the deploy; breaking ones ship with their code |
| Database connections are limited server-wide | A second test suite failed 42 unrelated tests | One full suite at a time; check `pg_stat_activity` before blaming code |
| A command inside a `while read` loop consumes the loop's input | A retry checked one of two failing journeys and reported the sweep green | Redirect the inner command's input, and assert the loop reached every item |
| Docker's build log prints `DONE` for every layer | Chained deploys collided mid-build | Waiters key on the chain's own marker |
