---
title: AniOS
nav: Overview
eyebrow: Architecture walkthrough
summary: A self-hosted, multi-channel agentic assistant. Every model runs on two DGX Sparks in one house, and no conversation is sent to a model provider.
---

## Architecture at a glance

![System overview](../diagrams/anios-system.svg "Major components, ownership, and external boundaries.")

Two entry points reach one FastAPI backend: a React console behind a Cloudflare tunnel, and an iMessage bridge on a Mac that carries both one-to-one and group chats. Identity is resolved first. The main action selector then asks the model, through a native tool call, what the turn needs. Orchestration, memory, and the specialised agents are application code. Models sit behind provider-neutral adapters. PostgreSQL with pgvector is the system of record, and Redis holds only coordination state. Background workers run scheduled work and durable agent runs from leased rows in the same database.

<div class="stats">
<div><b>1 model</b><span>DeepSeek-V4.1-Flash-1017 serves every text and vision role, tensor-parallel across two DGX Sparks</span></div>
<div><b>3</b><span>channels: web, iMessage one-to-one, iMessage groups</span></div>
<div><b>4</b><span>model calls in a plain turn; up to 3 agent steps in 45 s</span></div>
<div><b>23</b><span>architecture decision records, superseded ones kept</span></div>
<div><b>7,797</b><span>automated tests, 523 of them against the real models</span></div>
<div><b>16 weeks</b><span>built and run in daily use, July to November 2026</span></div>
</div>

## What it does

- **Converses** in a browser and over iMessage, one-to-one and in group chats, where it reads the room but answers only when addressed.
- **Remembers.** It saves durable facts as they are stated, can recall anything either side has said, and shows the person everything it holds so they can correct, export, or delete it.
- **Acts.** It searches the web and cites sources, generates and edits images, and produces diagrams, slide decks, and documents as editable artifacts. It also calls the person's connected MCP tools.
- **Works unattended.** It runs reminders and recurring tasks and a weekly sweep for local events. Durable agent runs (code review, security review, a daily review of its own conversations) survive restarts and ask before any consequential step.

## Requirements and constraints

| Requirement | What it meant for the design |
| --- | --- |
| **Privacy.** No conversation goes to a model provider. | All inference on local hardware; one screened egress path for web search; encryption at rest. |
| **Fixed hardware.** Two GB10 nodes, each with 121.7 GiB of unified memory and 273 GB/s of bandwidth, and no remote power control. | A sparse MoE model split across both nodes; memory headroom kept as a safety margin; image generation on a separate desktop GPU. |
| **Conversational latency.** A person is waiting for the reply. | Few, bounded model calls per turn; prompts laid out for prefix caching; admission control. |
| **Trustworthy actions.** The assistant acts on a person's behalf. | Tools declare their effects; consequential steps need approval; nothing is reported done without evidence. |
| **Measurable behaviour.** Model decisions drift silently. | Functional tests against the real model, labelled routing cases with floors, and gates before every deploy. |
| **One operator.** | A single deploy path, scripted recovery, and operational knowledge that is written down. |

Out of scope: multi-tenant scale, high availability (one model replica, no failover), and voice.

## Design principles

1. **The model decides meaning; the application decides authority.** Intent, relevance, and wording are model judgements. Code decides who may act, what is stored, and what runs.
2. **Restrict in code, not in the prompt.** When a model ignores an instruction, the fix is a schema, a bound, or a deterministic step, never a louder sentence.
3. **Every effect is declared, keyed, and receipted.** A retry, a replay, or a restart cannot repeat an effect that is unsafe to repeat.
4. **Measure on this hardware.** Model, quantisation, and serving choices rest on numbers measured here, and every setting records where its value came from.
5. **Degrade honestly.** An unavailable capability says so. Optional stages fail soft and safety checks fail closed.

## How this walkthrough is organised

<!-- chapters:start -->

| Chapter | Covers |
| --- | --- |
| [1. Architecture](01-architecture.md) | Deployment, components, the life of a request, boundaries, trust |
| [2. Agentic design](02-agentic-design.md) | The agent loop, tool contracts, structured decisions, grounding, memory |
| [3. The agents](03-agents.md) | Seven specialised agents: what each produces, what the model decides, what code decides |
| [4. ML systems](04-ml-systems.md) | Model selection, serving, memory arithmetic, decoding, retrieval, evaluation |
| [5. Trade-offs](05-trade-offs.md) | The decisions that shaped the system, with alternatives and costs |
| [6. Distributed systems](06-distributed-systems.md) | How processes and machines interact; queues, leases, idempotency |
| [7. Scalability](07-scalability.md) | Today's limits, what breaks first, and the path to scale |
| [8. Reliability](08-reliability.md) | Failure modes, degradation, and data durability |
| [9. Operations](09-operations.md) | Deploy pipeline, testing, observability, runbooks |
| [10. Evolution](10-evolution.md) | How the architecture changed, and how changes were made safely |
| [11. Lessons](11-lessons.md) | Incidents, root causes, and the principles they produced |
| [12. Communicating decisions](12-communicating-decisions.md) | Decision records, provenance, status language, diagrams as code |

<!-- chapters:end -->

<p class="footnote">AniOS ran in daily use from July to November 2026 and is now frozen. The final runtime was DeepSeek-V4.1-Flash-1017 (EXL3, tensor-parallel across both Sparks, 262k-token context), which also served vision. Numbers from earlier configurations are labelled with the configuration they describe. <a href="../STATUS.md">Status</a></p>
