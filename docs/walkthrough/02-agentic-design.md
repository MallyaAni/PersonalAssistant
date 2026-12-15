---
title: Agentic design
nav: Agentic design
eyebrow: Agentic system design
summary: One bounded agent loop, tools that declare their effects, decisions that are structured and reproducible, and grounding enforced in code.
---

<div class="keypoints" markdown="1">

- The model decides meaning and the application decides authority. No regex or keyword list routes intent.
- There is one loop (decide, act, observe), and it has five stopping rules. Code restricts later steps to tools whose contracts allow them.
- Every tool declares an effect contract: what it changes, what it costs, its idempotency key, whether it needs approval, and whether it may be retried.
- Every parsed decision is grammar-constrained and decoded at temperature 0. A malformed answer cannot be represented, and the same question routes the same way.
- A reply may only state what its evidence stated. Code checks links, dates, and listings, or renders them itself.

</div>

## Who decides what

| The model decides | The application decides |
| --- | --- |
| What a message asks for: search, recall, image, diagram, deck, schedule, a connected tool, or nothing | Which tools are offered at each step, and what each step may change |
| What "that one", "it", or "again" refers to | Who the caller is, and which data they own |
| Whether a statement is worth remembering | What is persisted, encrypted, exported, or deleted |
| The wording of a reply, a slide, or a find | Links, dates, prices, and listings, which are verified against sources or rendered by code |
| The order of a qualified shortlist | What qualifies, by deterministic rules |

Each regex router written to make the left-hand judgements failed on phrasing its author had not anticipated, and was deleted (`SearchRoutingPolicy`, `CascadingSearchRouter`, `image_subject.py`, `QueryFreshnessClassifier`). Patterns remain only for shape (is this a PNG, does this parse as a UUID), never for intent.

## The turn loop

![Chat orchestration](../diagrams/chat-orchestration.svg "How one chat request becomes a visible result: the action decision, tools, delegation, and streaming.")

The main action selector shows the model the tool catalogue and the conversation, and the model answers with a native tool call or with none. The loop runs decide, act, observe, decide, and stops at the first of:

1. **No next action.** The model is asked for the next step, never "is that enough?", because a yes/no question invites the cheap answer.
2. **Step ceiling:** three steps per turn.
3. **Wall clock:** 45 seconds, checked before every decision and every action.
4. **Repeat guard:** an identical action, judged on each tool's own idempotency key.
5. **Creation allowance:** a limit on how many new things one turn may create.

Code enforces two rules that prompts failed to hold. A later step is offered only tools whose contracts allow it: reads and internal writes that are fast and need no approval. It never gets an image render, a send, or a spend. A scheduled firing runs unattended and gets no tool that changes schedules or skills, so a reminder cannot reschedule itself. Told plainly not to repeat itself, the router once scheduled the same reminder three times in a row. The prompt asked, but only the guard actually stopped it.

A turn that runs out of clock with work left hands the rest to a [durable run](03-distributed-systems.md#durable-runs) and says so. It never claims the work is done.

## Tools are contracts

Each tool is one module and one registry row, and each carries an effect contract:

| Field | Values | Read by |
| --- | --- | --- |
| `effect` | read · write · send · spend · mutate_external | Later-step policy and approval |
| `cost` | fast · slow · expensive | Later-step policy; an expensive call is never a later step |
| `idempotency` | the call's natural key | Repeat guard; replay on resume |
| `creates` | yes or no | Creation allowance |
| `reversible` | the receipt kind it writes | "Undo that" |
| `approval` | never · consequential · always | Approval gate |
| `retry` | replay_safe · once · never | Retry after a dropped call; only reads and keyed calls replay |

**A tool is not shipped until the router is measured choosing it.** Each tool has labelled routing cases and a per-tool accuracy floor, and the matrix (124 cases) runs against the real router before every deploy. Four tools once shipped without cases, so the evaluator scored every decision they made as "no tool". The first visible failure was a reminder the assistant said it had moved, with no write in the database.

**Give a capability its whole verb set.** The router makes one decision per step. A tool that can create a reminder but not reschedule one makes "move my reminder" inexpressible, and the model answered as though it had done it.

**The tool list grows without every turn paying for it** ([ADR 0023](../adr/0023-the-router-keeps-a-catalogue-not-a-list.md)). Core tools, chosen by a week of live usage, stay loaded. The rest appear as one-line catalogue entries that the model expands with `find_tools`, which interleaves BM25 and embedding rankings in a single search round. The catalogue sits outside the system prompt, so the cached prefix stays byte-identical. Measured at about 20 tools, the catalogue made no difference (87 of 96 correct either way), so it switches on at 30.

**Outside capabilities enter as tools, behind one boundary** ([ADR 0018](../adr/0018-an-outside-agent-enters-as-a-tool-or-not-at-all.md)). Connected MCP servers pass through the same invocation service, which applies argument egress screening, descriptor fingerprinting, risk classification, and confirmation for consequential calls. Two agent frameworks were evaluated and declined as runtimes, because a second agent brings its own registry, approvals, and egress.

![Tool memory and MCP](../diagrams/tool-memory-subsystem.svg "How AniOS finds and invokes one eligible MCP tool.")

## Structured, reproducible decisions

- **A grammar on every parsed reply.** Every boundary that reads model output as data sends a JSON Schema derived from the Pydantic type that validates it, and the server decodes that schema as a grammar. An invalid field cannot be produced, so it never has to be retried.
- **Temperature 0 for every decision.** At the runtime default, one unchanged request alternated between search, delegation, and no tool. Only prose is sampled.
- **Budgets sized for reasoning models.** At 1,024 tokens, one reply in six came back empty; at 4,096, none did. A reasoning model given a small `max_tokens` returns an empty string, not a short answer.
- **Rates, not examples.** Temperature 0 still varies between runs. Behaviour is measured over several passes, and floors are set below the measured minimum.

## Grounding: a reply may only say what something else stated

A recommendation once reached a phone with invented short links, and with a venue's opening hours printed as an event time. Three rules moved into code as a result ([ADR 0017](../adr/0017-a-reply-may-only-say-what-something-else-stated.md)):

1. **Link fence.** A URL survives only if the turn's evidence carried it or code built it from a fixed template. The fence runs as the reply streams, and again at the iMessage send boundary.
2. **Quote, then verify.** Event extraction asks the model to quote the phrase that states the day and the price. Code checks each quotation against its source and drops any that are not there.
3. **Code writes listings.** For a turn about events, code renders the listing from verified records, and the model cannot change it.

The reviewer and security agents follow the same rule. A finding whose quoted line is not at the cited location is dropped before anyone sees it.

![Reviewer agent](../diagrams/agent-review.svg "Fixed read stages, two model judgements, and an evidence check in code.")

## Memory and context

![Memory overview](../diagrams/memory-overview.svg "How each form of memory helps a turn and stays under the person's control.")

- **Typed long-term memory** lives in PostgreSQL: profile, episodic, semantic, entities and relations, procedures, and knowledge documents. A conservative classifier saves facts automatically, and the person can see, correct, export, and delete all of it ([ADR 0002](../adr/0002-typed-agent-memory-manager-and-pgvector-indexes.md)).
- **Total recall.** Every exchange is embedded, both sides of it, and indexed with HNSW. When a question refers to something not in view, the router chooses history search. That fetches the top 40 matches by vector distance, a cross-encoder reranks them to 12, and the model reads those as evidence. Text is encrypted at rest, so search works only by meaning.
- **Vectors carry a signature.** Each vector records the model and scheme that produced it. Retrieval matches only the current signature, and an idempotent backfill rebuilds a space. A changed embedder therefore degrades to "not yet rebuilt", never to wrong answers.
- **Budgeted context.** Each section has a token budget and a priority. The system prompt and the query are never trimmed, evidence outranks history, and history keeps at least two turns. Append-only history comes first and volatile material last, which kept 87.9% of prompt tokens in the prefix cache.

![Context management](../diagrams/context-management.svg "How a turn's material becomes a bounded prompt, and what makes the second turn fast.")

## Specialised agents

| Agent | The model decides | Decided for it |
| --- | --- | --- |
| Scout (standing work) | What to search for, the order of a qualified shortlist, and how a find reads | What qualifies, schedules, delivery |
| Deck | Content and slide shape | Geometry, theme, editable objects, promotion after Office validation |
| Diagram | The Mermaid source | Validation, size limits, storage |
| Memory capture | What is worth remembering | Typed fields only; no write authority beyond them |
| Reviewer and Security | Findings over one commit | Read-only access, scope checks, the evidence check |
| Experience review | Where the assistant let someone down that day | Each finding checked against the turn's record; changes only on the person's yes |

The turn loop is the only loop. An agent that needs to loop calls it rather than writing its own, because each of its stopping rules took an incident to discover.
