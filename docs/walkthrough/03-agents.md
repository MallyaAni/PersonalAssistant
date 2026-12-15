---
title: The agents
nav: The agents
eyebrow: Agent design
summary: Seven specialised agents, the work each one produces, what the model decides in each, and what code decides for it.
---

<div class="keypoints" markdown="1">

- An agent produces work a person asked for and reports itself in the Agents tab. A model call that only routes, such as the upload inspector, is a policy, not an agent.
- The mechanism for calling a model is shared; the prompt never is. Each agent owns its prompts, its card, its functional tests, and its diagram.
- In every agent the model decides content and code decides authority: what qualifies, what is written, what may render, and whether a finding stands.
- Four agents answer once, inside a turn or a background job. Three run as durable runs under a run controller that records every step before it acts, replays by key after a restart, and asks for approval before any consequential effect.

</div>

## The agents at a glance

| Agent | Produces | Runs as | The model decides | Code decides |
| --- | --- | --- | --- | --- |
| [Scout](#scout-standing-work) | Scheduled searches, local-event digests, recurring reports and reminders | A scheduled sweep, and the task runner | Search subjects, the ranking vector, the order of a qualified shortlist, how a find reads | What qualifies, the clock, every URL |
| [Deck](#deck-presentations) | Editable slide decks | A leased background job | The outline, and the content and shape of each slide | Geometry, layouts, storage, validation, promotion |
| [Diagram](#diagram-editable-drawings) | Editable Mermaid diagrams | One call inside the turn | The Mermaid source | Size and content bounds; whether the diagram may render |
| [Memory capture](#memory-capture) | Typed memories | A step in every turn | What is worth remembering | Whether anything is written, and where |
| [Reviewer](#reviewer-and-security) | Findings on one commit | A durable run | Which files to read; each finding and its evidence | Stage order, read-only access, whether a finding stands |
| [Security](#reviewer-and-security) | Security findings on one commit | A durable run | Whether each flagged line is a weakness | The authorised scope, the shapes searched, the evidence check |
| [Experience review](#experience-review) | Daily findings on where the assistant let a person down | A durable run, once a day | Where the experience degraded, with a quote and a likely cause | Quote and cause checked against the record; forgetting needs the person's yes |

## How an agent is built

- **One folder per agent.** `backend/agents/<name>/` holds the agent's prompts and its card. A domain package (`backend/discovery/`, `backend/presentations/`, `backend/runs/`) holds the machinery the agent drives. The calling code is shared because it is mechanism; a prompt is the agent's judgement written out, so it never is.
- **One model, pinned per role.** DeepSeek-V4.1-Flash-1017 serves every agent. Each role's model setting is pinned explicitly, so changing one never silently moves another. The model occupies most of both Sparks' memory, so a better model for one call would mean replacing the model for every call. Nothing loads a model at request time, because over-allocating a Spark hangs it.
- **Greedy, grammar-constrained decisions.** Every decision call decodes at temperature 0 inside a JSON Schema grammar. Deck and the image-style call still sample at the provider default, so the same request can produce a different deck.
- **A functional test for every prompt.** Each prompt is exercised against the running model, and the test asserts on what came back. A prompt without one is treated as an untested feature, however many structural tests surround it.
- **One loop.** An agent that needs to loop calls the turn's step loop (`run_steps`) rather than writing its own. A loop is held to the whole trajectory, an injected failure, and a rate over several passes.

Adding an agent follows a six-step checklist: the folder, a registry entry for its card, no re-export from the package (a re-export once created an import cycle), a diagram, a functional test, and a row in the [agent catalogue](../AGENT_CATALOG.md).

## Scout: standing work

![Scout agent](../diagrams/agent-scout.svg "What each sweep searches for, what a candidate is scored against, and how a find reads. What qualifies is deterministic.")

Scout handles anything a person wants done on a schedule rather than now. It began as a weekly sweep for local events that match a person's interests. It now also carries any recurring search, lookup, report, or reminder, which fires as an ordinary turn and is delivered to the person's channel.

- **Qualification is deterministic.** Novelty, familiarity, lead time, geography, and the request budget are rules in code. A sweep runs unattended, and a sampled judgement would make the same feed produce different results on different days. The model aims each search, orders the qualified shortlist, and writes how each find reads.
- **The message is written by the model; the facts are not.** Two things stay in code. The clock is rendered in the reader's time zone and required back verbatim, after a concert listed for 3 October was announced as "Fri Oct 2". Every URL comes from the typed record, because the message reaches people over a channel that cannot be unsent.
- **Feedback without training.** Each find is sent as its own message so that it can carry a reaction. Later sweeps read thumbs-up and thumbs-down reactions back as evidence for the aimer, the reranker, and the describer, and a thumbs-down keeps that find out of later digests. A handful of reactions is evidence, not a training set.
- **Measured on the final model.** Given an approved fact that bears on an interest, the fact now reaches the search 5 times in 5, in each of three consecutive runs. The previous prompt managed 2 in 5 on the profile and 0 in 5 on the search subject.

## Deck: presentations

![Deck agent](../diagrams/agent-deck.svg "The model decides content and slide shape; geometry, storage, and promotion are application decisions.")

Deck plans and builds editable slide decks in a leased background worker, so a long build never blocks the conversation.

- **A staged pipeline.** The turn delegates an explicit request to a durable job. The worker runs one grounded search. The model plans the outline and each slide's shape, then writes one slide at a time. A deterministic compiler places the content on one of seven layouts with stable object ids. Images are optional and best effort. The deck is rendered as Office Open XML, and every revision is appended rather than overwritten.
- **No invented figures.** Every number on a slide must come from a supplied source. Where no source supports a figure, the contract asks for a layout that needs none, because an invented statistic is the most damaging output this system can produce.
- **Shared capacity.** Decks run on the same model as chat. [ML systems](04-ml-systems.md#foreground-priority-needs-a-bound) shows what a deck costs the foreground, and why background work yields for a bounded time.

## Diagram: editable drawings

![Diagram agent](../diagrams/agent-diagram.svg "The Mermaid, within bounds the prompt asks for and the validator enforces.")

The diagram agent turns a request into an editable Mermaid diagram in a single call.

- **Bounds enforced in code.** The prompt asks for no HTML, no click or init directives, no URLs, and at most forty nodes and eighty edges. A validator enforces the same bounds, retries once, and refuses rather than ship a diagram that will not draw.
- **Greedy decoding exposed the real defect.** At the provider's default temperature, the same eight requests scored 0 of 8 and then 3 of 8 with nothing changed, which looked like flakiness. Decoded greedily, the defect reproduced every time: inside a JSON string, the model joined Mermaid lines with `<br/>` instead of escaped newlines. Normalising that took the set to 7 of 8.
- **A known limit, recorded.** Asked for a state machine, the model returns the diagram type with no body. That is a model failure rather than an encoding error, so it is recorded and excluded from the test set. Flowcharts, which nearly every request asks for, pass 6 of 6.

## Memory capture

![Memory capture agent](../diagrams/agent-memory.svg "Typed candidates saved automatically; the model holds no write authority beyond those typed fields.")

Memory capture reads every chat turn and classifies typed candidates worth remembering.

- **No write authority.** The model classifies; it does not persist. The conversation service writes each candidate to its typed store in the same turn, before the reply is generated, and projects a Scout fact where one applies. A failed save drops only that candidate, and the failure is logged.
- **Automatic, with the person in control.** There is no approval step. The classifier is conservative and pinned by functional tests that include a positive control, and the person can see, correct, export, or delete everything saved.
- **One writer per concern.** The classifier never proposes a schedule, because Scout's cadence has exactly one writer, the `scout_schedule` tool.
- **Budgets sized for reasoning.** Its token budget rose from 256 to 1,024 after real turns were cut off mid-JSON. A reasoning model spends part of any budget thinking before it answers.

## Reviewer and Security

![Reviewer agent](../diagrams/agent-review.svg "Fixed read stages, two model judgements, and an evidence check in code.")

Both agents run on the durable-run runtime and change nothing. The reviewer reads a commit's summary, its diff, and the files worth reading in full, through a repository MCP server that exposes only reads. It then writes findings.

- **The evidence check.** Code drops any finding that names a file the commit did not change or the review did not read, cites a line outside what was read, or quotes evidence that is not that line, and it records why. A finding cannot survive on a plausible quotation.
- **Injection-resistant by construction.** The run has no other tools and its stages cannot be reordered, so an instruction planted in the repository cannot change what the run does. The prompts also frame repository text as material under review.
- **Security adds scope and shapes.** A run that names an asset outside the authorised list fails before any read, and the refusal is recorded. Code searches the commit for lines shaped like secrets or dangerous calls. The model judges each flagged line in its context, and every flagged line appears in the report as reported, dismissed with a reason, or unjudged.
- **Not yet built:** triggers from chat or repository events, and a precision floor measured on a labelled corpus of diffs.

![Security agent](../diagrams/agent-security.svg "Scope checked before any read, secret and dangerous-call shapes found by code, one model judgement, and the reviewer's evidence check.")

## Experience review

![Experience review agent](../diagrams/agent-experience.svg "Each day's conversations, read for where the assistant let a person down.")

The operator asked for this agent on 5 September 2026, after reporting two failures by hand. A photo shared in a group chat was dropped before anything looked at it, so "a bird" three turns later meant nothing. A weekly reminder for one place was read as a standing habit, so the assistant kept suggesting a place the person had said they disliked. Both failures were visible in the conversation and in each turn's record. The agent now reads them the same way, once a day.

- **The model names the fault:** a correction, a repeat, frustration, a reference to something the assistant never had, a wrong subject, an empty reply, or a wrong memory, each with an exact quote and a likely cause.
- **Code checks the judge.** A finding whose quote is not in the exchange is dropped. A cause that the turn's record contradicts is corrected: a "missing attachment" on a turn with a picture in view becomes a model fault.
- **Repairs need consent.** Memories saved within 180 seconds of a flagged exchange become candidates for forgetting, and nothing is forgotten without the person's yes, which they can give from chat. Every other finding is delivered with the exchanges that show it, so a defect reaches the code with its evidence the same day.
- **Off by default,** behind its own flag beside the durable-runs flag.

## Not agents: model calls that route

Two model calls produce no work, so they are policies, with no folder and no card. Visual-memory selection decides which of a person's images help answer the current message. Upload inspection decides whether an upload is an edit or a question, what it shows, and whether stronger reasoning is needed. Two earlier routing classifiers, for search freshness and image recall, were deleted once the main routing call could make those judgements with the conversation in front of it.

Every prompt file, functional test, and entry point is listed in the [agent catalogue](../AGENT_CATALOG.md). The durable-run runtime is described in [runs architecture](../RUNS_ARCHITECTURE.md).
