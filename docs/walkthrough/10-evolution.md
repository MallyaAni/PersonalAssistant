---
title: Architecture evolution
nav: Evolution
eyebrow: Architecture evolution
summary: How the system changed while people were using it, how each change was made safe, and what kept it maintainable.
---

<div class="keypoints" markdown="1">

- AniOS moved from one desktop GPU to two DGX Sparks, through three inference configurations, and replaced its router, without taking the assistant away from the people using it.
- Each migration had a reversible step, a measurement before and after, and a defined point of no return that was crossed on purpose.
- Heuristics were replaced by measured decisions. Regular expressions and hand-set thresholds gave way to model judgements scored against labelled sets.
- Maintainability came from deletion and single ownership: one resolver per concept, one egress screen, one registry per kind of thing, and boundaries enforced by tests.

</div>

## Timeline

<div class="timeline" markdown="1">

- **2026-07-15. First commit.** A FastAPI and LangGraph skeleton with a memory repository, served by models on a desktop's 16 GB GPU.
- **July. The foundations.** A modular structure, typed memory on pgvector, web research, presentations, qualified model roles, and a provider-neutral inference boundary. ADRs 0001 to 0009.
- **2026-08-02. Other people.** Invite-only accounts and revocable sessions (ADR 0010).
- **2026-08-13. The first DGX Spark.** It soon ran DeepSeek-V4-Flash at 2 bits on a single-stream engine.
- **2026-08-23. Two Sparks.** vLLM serves the FP8 checkpoint tensor-parallel across both. Every text role moves to one model, and the desktop keeps only image work (ADRs 0012, 0015).
- **2026-08-24 to 25. Hardening.** iMessage becomes conversational. Point-in-time recovery, a third backup copy, keyed digests, and signed embedding spaces arrive.
- **2026-08-28 to 29. Groups and grounding.** A group chat becomes an account (ADR 0016). Replies may only state what a source stated (ADR 0017). Outside agents enter as tools or not at all (ADR 0018).
- **2026-09-03 to 05. The agent platform.** The tool catalogue (ADR 0023), effect contracts on every tool, and durable runs. Trajectory evaluation rises from 10 to 15 of 18.
- **2026-10-02. Gate first, touch second.** Deploys verify the target commit before changing anything.
- **2026-10-27. DeepSeek-V4.1-Flash-1017.** The new model reads images, so the separate vision model is retired and its GPU memory returned.
- **2026-11-06. Last code change.** The system ran in daily use through the autumn and is now archived on its own branch.

</div>

## How each change was made safe

| Change | Technique |
| --- | --- |
| A new reply model | Capture every measurement from the incumbent first, because a challenger can only run in the memory the incumbent gives up. Stopping the old server was the point of no return, and it was crossed knowingly |
| The vision model folded into the reply model | Compatibility aliases kept the old model names resolving, so callers did not have to move on cutover day |
| Replacing the router | A labelled matrix scored the old and new decision paths before the old one was deleted; the tool catalogue shipped switched off until it was measured |
| Restructuring the turn (ADR 0012) | A staged plan of nine commits. The first six were deployed one at a time; the last three were reconsidered with what the first six taught and dropped |
| Swapping embedding models | Every vector carries the model that made it, so a partial migration shows "not yet rebuilt" rather than a wrong match |
| Schema changes | Additive migrations go out ahead of their code; breaking ones go out with it; migrations are verified in a throwaway database |
| Raising the step limit | Only after effect contracts existed to restrict what later steps may do |

## From heuristics to measured decisions

| Decision | Before | After |
| --- | --- | --- |
| Does this question need the web? | A regular-expression cascade and a freshness classifier | One tool-calling decision by the main model, scored on a labelled set of routing cases |
| Edit this picture or describe it? | The first word matched against a verb list | A model answering into a two-value enum, measured by a functional test |
| Which tools reach the prompt? | A hand-set similarity threshold that silently discarded correct tools | A threshold derived from the measured distributions of correct and unrelated tools |
| Which model to run? | Published benchmarks | A blind judge over the system's own cases, on this hardware |
| How much GPU memory to claim? | Defaults that boot, pass a smoke test, and fail under load | A measured ceiling with a margin, and the effective configuration read from the boot log |
| Which tools are always loaded? | Every tool, every turn | Core tools chosen by live usage; above 30 tools, the rest are found on demand |

## What kept it maintainable

- **One owner per concept.** Follow-up references ("this", "it", "again") are resolved in one module before the router. Outbound screening lives in one place, because a second implementation is how the first gets bypassed. A boundary test fails if a duplicate appears.
- **Enforced boundaries.** A test fails when a lower layer imports the API, when unrelated code appears in a domain package, or when a second egress policy is defined.
- **Deletion as progress.** Once the main model enforced grammars, 287 lines of fallback code were deleted, including a standby provider that answered worse instead of failing, with nothing in the reply saying so. The regex router, its classifier, and their settings were later deleted too.
- **Registries over conditionals.** Tools, prompts, and capabilities are declared in registries that tests can enumerate, which is what lets the coverage guard fail when something has no test.
- **Written reasoning.** Twenty-three ADRs, design documents with status tables, and a required comment above every new function saying what it is for. See [Communicating decisions](12-communicating-decisions.md).

## What was next

The system was frozen with these open, in priority order:

1. **Re-measure serving for V4.1.** The published serving numbers are for the earlier FP8 configuration.
2. **An off-site backup.** Every copy is currently in one house.
3. **Sharing by copy** (ADR 0011). Accepted, not built.
4. **The inference scaling target.** Replicated pools behind application-owned placement, described in [Scalability](07-scalability.md).
5. **The remaining agent-platform phases.** Personalisation, then a security-investigation agent, then isolation and recovery hardening under load.
