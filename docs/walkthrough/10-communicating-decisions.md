---
title: Communicating decisions
nav: Communicating decisions
eyebrow: Technical communication
summary: How decisions, measurements, and status are written down so another engineer can trust them, and how the documentation stays true to the running system.
---

<div class="keypoints" markdown="1">

- Every significant decision is an ADR that states the alternatives, the cost, and the evidence that would reverse it.
- Every number carries its provenance: measured here (with a date and a configuration), inherited from a named source, or a default.
- Status uses a small fixed vocabulary, and a claim of completion carries its evidence.
- Diagrams are code. Each picture carries a hash of its source, so a stale diagram fails a check instead of misleading a reader.

</div>

## Architecture decision records

The repository holds twenty-three ADRs: twenty-two decisions and one brief that never reached a decision. Later records are titled with the decision itself, so the index reads as a list of rules:

| ADR | Decision |
| --- | --- |
| [0008](../adr/0008-provider-neutral-inference-boundary.md) | The application calls model roles through a provider-neutral boundary |
| [0011](../adr/0011-sharing-by-copy-on-accept.md) | Sharing is a copy on accept, never an access grant |
| [0012](../adr/0012-the-graph-answers-the-turn-it-does-not-run-it.md) | The graph answers the turn; it does not run the turn |
| [0015](../adr/0015-deepseek-on-two-sparks-text-roles-consolidated.md) | One model on two Sparks serves every text role |
| [0016](../adr/0016-a-group-is-an-account.md) | A group is an account |
| [0017](../adr/0017-a-reply-may-only-say-what-something-else-stated.md) | A reply may only say what something else stated |
| [0018](../adr/0018-an-outside-agent-enters-as-a-tool-or-not-at-all.md) | An outside agent enters as a tool, or not at all |
| [0023](../adr/0023-the-router-keeps-a-catalogue-not-a-list.md) | The router keeps a catalogue, not a list |

Each record follows the same shape:

- **Context** opens with the incident or measurement that forced the decision. ADR 0017 begins with the invented links that reached a real phone.
- **Decision** is a short list of rules that code can enforce.
- **Alternatives** say why each one lost, including the instruction-only fixes that were rejected because they could not be checked.
- **Status** changes over time and says so. ADR 0009 is superseded by 0015; ADR 0012 records that three of its nine planned commits were dropped, and why.
- **Supporting detail**, such as a staged plan or a research brief, lives in a separate file, so the decision itself stays short enough to read.

[All decisions](../adr/)

## Every number has a provenance

The serving configuration is documented flag by flag. Each flag is classified as *measured here*, *inherited* from a named reference or a documented failure, or a *default*, and each row names the measurement that would change it. An inherited flag is not a criticism. It is a flag nobody here can yet defend with a number, and the table says which number would.

| Flag | Origin | Why | What would change it |
| --- | --- | --- | --- |
| Tensor parallelism across 2 nodes | Measured here | About 149 GiB of weights does not fit one 121.7 GiB node | A node with the memory, or a smaller model |
| GPU memory utilisation 0.81 | Measured here | 0.90 was refused and hung the node; 0.81 leaves about 1.9 GiB of margin | Freeing the second model's memory on that node |
| Maximum 6 sequences | Inherited, not measured | Admission control for foreground latency; memory is not the limit | Per-stream latency measured at 8 and 12 concurrent |
| Sampling from the caller, not the checkpoint | Inherited | Otherwise the model's recommended sampling silently applies, and decisions drift | Nothing; the decoding policy depends on it |

Measurements carry their date and configuration, and superseded numbers stay visible but labelled. The serving document opens by stating that its figures describe the earlier FP8 configuration and have not been re-measured for the current model.

The documentation is reconciled against the running system, not the reverse. The serving document once recorded a feature as off while the engine's boot log showed it on; the boot log's list of non-default arguments is now compared with the flag table after every change.

## A fixed status vocabulary

| Where | Vocabulary | Rule |
| --- | --- | --- |
| Design documents | Current, `PLANNED`, historical | Future design is labelled where it appears. In diagrams, yellow dashed nodes mark scaffolding, known limitations, or planned infrastructure, and never claim the behaviour exists |
| Completion reports | `VERIFIED`, `FAILED`, `UNVERIFIED` | Each criterion carries concrete evidence and the numbers; a skipped check is `UNVERIFIED`, never a pass |
| Change log | Verified changes only | Code is not recorded as complete until its intended behaviour passed functional validation |
| Diagram impact | `UPDATED — <names>` or `NONE — <reason>` | Required on every change, so diagram drift is a decision rather than an accident |

## Diagrams as code

![Architecture maintenance](../diagrams/architecture-maintenance-subsystem.svg "How diagram sources, rendering, and review stay synchronized with the code.")

- **Mermaid sources are authoritative.** Each `.mmd` file renders to an SVG through a pinned toolchain, and the SVG records a SHA-256 of the normalised source, the shared configuration, and the renderer version. A check fails when any stamp no longer matches its source.
- **One question per diagram.** A view answers one engineering question, reads in one direction, and normally stays within 15 nodes and 18 edges. Endpoint lists, schemas, and retry details belong in prose.
- **An ownership map** says which diagrams to reassess for each kind of change, so a change to the run worker leads to the durable-runs view and not to a guess.
- **A model can draft, never publish.** A model can propose a candidate diagram from named source files, but the candidate is written beside the canonical one and promoted only after a person reviews it.

## Writing for the reader

- **One owner per topic.** Architecture facts, procedures, security posture, decisions, and status each have one owning document. Others link to it rather than restating it, so a fact changes in one place.
- **An engineering contract.** The repository's [agent instructions](../../AGENTS.md) hold the source-of-truth rule, the completion rule, and the operational traps. Every contributor, human or coding agent, works from the same page.
- **Answers before detail.** Documents open with the decision or the result, then the evidence, then the history. Each diagram caption says which question the diagram answers.
- **This site.** It is generated from the repository on every documentation push. Credentials, internal addresses, and personal identifiers are redacted in the rendering, and historical documents are published with a label rather than hidden.
