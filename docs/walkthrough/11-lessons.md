---
title: Impact and lessons
nav: Lessons
eyebrow: Impact and lessons learned
summary: What the system achieved, the incidents that taught the most, and what would be done differently with hindsight.
---

<div class="keypoints" markdown="1">

- The biggest wins came from measurement, not new components: a kernel flag more than doubled code decoding, and enforced schemas removed a second model and 287 lines of fallback.
- Most incidents shared one shape: a signal reported success about something it never checked.
- The durable fixes were structural. Each one replaced something a person or a prompt had to remember with something code enforces.

</div>

## Impact

| Area | Result |
| --- | --- |
| Use | In daily use through autumn 2026 by a household and invited friends, over the web, iMessage, and group chats |
| Decode speed | 2 to 4 times faster per stream than the first Spark deployment (code 19.0 to 63.5 tok/s, math 10.1 to 40.0); six concurrent streams where there had been one |
| Against published numbers | 85.7 tok/s at one stream and 383.5 at six, against 61.0 and 197.3 published for the same two-Spark setup |
| Simplicity | Six model roles consolidated onto one model; 287 lines of fallback code deleted |
| Messaging latency | iMessage replies from about 6 s to about 1.5 s, through adaptive polling |
| Reliability | 24 durable runs on 3 competing workers completed exactly once; a restore proven row for row, with 65 of 65 encrypted values readable |
| Cost | Deploy-time searches cut from 344 of the month's 403 to only the deploys that change search |
| Engineering record | 23 ADRs, 7,797 tests (523 against the real model), and a coverage guard that fails on an untested tool |

## Lessons

<div class="lesson" markdown="1">

### A check proves only what it touches

**What happened.** The stack failed completely while `/health` answered 200: containers could not resolve the Sparks' names. Later, a port-binding change refused every database connection for an hour, also with health green. The image server answered its web page while every GPU call failed, and a wedged inference rank looked active to systemd.

**Lesson.** Liveness is not readiness, and readiness is not correctness. A check is evidence only about the path it exercises.

**Now.** Post-deploy checks go through the gateway to an authenticated route, and the sweep asserts on the reply, the database row, and the trace. Dependencies are verified from inside the container that uses them.

</div>

<div class="lesson" markdown="1">

### A check nobody runs is indistinguishable from one that passes

**What happened.** The routing gate's first real run failed on tests unrelated to the change: no-tool accuracy stood at 0.63 against a 0.85 floor, and drafting follow-ups at 2 of 4. Both had been failing for an unknown time, because pytest was missing from every image and the tests skipped outside it.

**Lesson.** Before trusting a floor, check when it last ran.

**Now.** In the gate a skip is a failure, and a coverage guard fails the build when a tool has no live test or a capability has no journey.

</div>

<div class="lesson" markdown="1">

### Assert that the state changed, not that the command succeeded

**What happened.** Three queued deploys hit a merge conflict, rebuilt and verified the old commit, and printed success. A browser suite reported 60 of 60 while it was exercising the previous deploy rather than the new code. A scripted edit matched nothing and reported success.

**Lesson.** Success codes describe the command. Only the resulting state describes the outcome.

**Now.** Deploys gate a pinned commit in their own worktree and tag images with its SHA. Journeys assert on database rows. Scripted edits assert that the text they replace was found.

</div>

<div class="lesson" markdown="1">

### Models decide meaning; code decides authority

**What happened.** Three defects were a prompt still asserting a rule that had stopped being true, including one that made the assistant disown a change it had just made. In the other direction, a regular expression deciding whether to edit or describe a picture got ordinary phrasings such as "put a hat on me" wrong.

**Lesson.** Put judgement in a model, answering into a typed schema, and put limits in code. A prompt sentence is a request; a code path is a guarantee.

**Now.** Intent is a grammar-constrained model decision measured by functional tests. What a later step may do is restricted by each tool's effect contract, never by an instruction.

</div>

<div class="lesson" markdown="1">

### A reply may only say what something else stated

**What happened.** A recommendation reached a real phone carrying invented map links with placeholder IDs, and a venue's opening hours printed as an event's start time. Separately, a context rebuild dropped retrieved passages before the prompt, and a reply invented a hotel.

**Lesson.** "Never invent a link" cannot be checked by the model asked to follow it. A model cannot tell whether a link came from a source or from its own weights.

**Now.** A link survives only if the turn's evidence carried it or code built it, enforced as the reply streams (ADR 0017). Typed records carry facts; the model writes prose around them.

</div>

<div class="lesson" markdown="1">

### A trap that relies on memory eventually fires

**What happened.** After a backend rebuild the gateway kept the old address and returned 502 until it was restarted. The runbook said so for months, and it still caused hours of errors for every user.

**Lesson.** Documenting a trap is the first step, not the fix.

**Now.** The gateway resolves the backend on every request. One test asserts the configuration's shape; another moves the backend to a new address and proves the gateway follows it.

</div>

<div class="lesson" markdown="1">

### Verification has a blast radius

**What happened.** To verify a migration path, the schema of the live database was dropped and rebuilt. Migrations recreate structure, never data, so the check passed while every conversation and memory was lost.

**Lesson.** A verification step must be safer than the change it verifies.

**Now.** Migrations are verified in a throwaway database that is dropped however the run exits. A backup precedes anything risky, and point-in-time recovery now exists.

</div>

<div class="lesson" markdown="1">

### When the premise is false, stop and report

**What happened.** A request to extend a scheduled shutdown found that no shutdown existed. One was created anyway, on a machine serving the live site. The node has no remote management, it had only ever been reached by name, and it took a physical press of the power button to recover.

**Lesson.** When an instruction's premise turns out to be false, report that and stop. Do not construct the thing you were asked to modify.

**Now.** The rule is written into the engineering contract, every node's address is recorded, and nothing schedules a shutdown for later.

</div>

<div class="lesson" markdown="1">

### Read the effective configuration, not the intended one

**What happened.** The inference engine fell back to a generic kernel without an error, and a single flag made code decoding 2.42 times faster. A comment inside a multi-line start command silently dropped every flag after it, so the server ran on defaults for two hours, and speculative decoding, lost in the same edit, stayed off for a month. A value in `.env` overrode a raised default. The documentation said one feature was off while the engine ran it on.

**Lesson.** Configuration is what the running process reports, not what the files say.

**Now.** The engine's boot log of non-default arguments is diffed against the documented flag table after every change, and settings are read back from the running container.

</div>

<div class="lesson" markdown="1">

### Small text changes move model behaviour

**What happened.** An optional prompt block added one space to every prompt without it. At temperature 0 that space flipped the memory classifier on a pinned case: 6 of 6 wrong with it, 6 of 6 right without. Separately, a reranker skipped an optional output field until the schema made it required.

**Lesson.** Treat prompts and schemas as code with byte-level contracts.

**Now.** Optional blocks carry their own separators, the no-block prompt is pinned byte for byte, and any field a decision needs is required in its schema.

</div>

## With hindsight

- **Build the gate before the features.** The first gate run found regressions of unknown age. Every later gain in confidence came from tests that ran on every deploy.
- **Make the deploy script the only path from the first day.** A hand-built release once carried a seven-test regression for hours.
- **Put effect contracts in before the loop takes several steps.** A review measured mixed-tool and multi-write trajectories at 1 of 6 and 0 of 3. The contracts that fixed them could have come first.
- **Choose the inference engine for enforced structure.** The fallback code that was later deleted existed only because the first engine ignored schemas.
- **Record out-of-band access before it is needed.** Hardware without remote management turns a mistake into a trip to the machine.
- **Keep status in one owned place.** The session log grew past 30,000 lines. A short status page with an owner, which this site now provides, would have served readers better.
