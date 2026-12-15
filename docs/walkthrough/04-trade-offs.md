---
title: Trade-offs and design choices
nav: Trade-offs
eyebrow: Architectural trade-offs
summary: The decisions that shaped AniOS, the alternatives considered, what each one cost, and what would reverse it.
---

<div class="keypoints" markdown="1">

- Privacy set the hardware, and the hardware's 273 GB/s of memory bandwidth set the model: a sparse MoE, because decoding streams every active weight for every token.
- Latency beat marginal quality. An answer in about 11 seconds was chosen over a better one in 50 to 90.
- The inference engine was chosen for enforced structured output, not for speed. That one property decided whether the application's reasoning could run on the main model.
- Simplicity over distribution: a modular monolith, PostgreSQL for vectors and queues, and one agent rather than a framework running beside it.

</div>

## Decision log

| Decision | Chosen | Rejected | Deciding factor |
| --- | --- | --- | --- |
| Where models run | Locally, on two DGX Sparks | Hosted APIs; a hybrid | No conversation leaves the house |
| Reply model | DeepSeek-V4-Flash (284B MoE, 13B active) | Dense 27–31B models; a smaller MoE | Bandwidth-bound decode; intelligence per token per second |
| Inference engine | vLLM | ds4-server | Enforced JSON Schema; continuous batching |
| Parallelism | Tensor-parallel across 2 nodes | Pipeline; a single node | The weights exceed one node |
| Model roles | One model for every text role, later vision too | A model per role | Memory headroom; grammars removed the reason for a second model |
| Service shape | Modular monolith with workers | Microservices | In-process boundaries not yet stable; one operator |
| Vector store | pgvector inside PostgreSQL | FAISS; a separate vector database | Owner filter, transactions, and encryption in one place |
| Work queues | Leased rows in PostgreSQL | A message broker | Transactional with the data; one less system |
| Orchestration | LangGraph composes the reply; the turn stays a generator | The whole turn as a graph | Disconnects stop downstream nodes; writes must not live in the graph |
| Memory writes | Automatic, through a conservative classifier | Approval for every fact | Friction; the classifier is pinned by functional tests |
| Sharing | Copy on accept | Access grants | The single-owner invariant at 133 query sites |
| Outside agents | Enter as MCP tools | Adopting an agent framework | One registry, one approval policy, one egress screen |
| Image generation | Desktop GPU, intermittently available | On the Sparks | No memory left on the Sparks; about 397 s per image there |

<div class="decision" markdown="1">

### Local inference on fixed hardware

**Decision.** Every model that reads a person's words runs in the house. The reply model spans two DGX Sparks, embeddings and reranking run beside it, and image generation runs on a desktop GPU.

**Alternatives.** Hosted model APIs, or a hybrid that sends only hard questions out.

**Why.** The premise of the product is that conversations and memory stay on hardware the owner controls. A hybrid would make the privacy posture depend on a classifier's mistakes.

**Cost.** Capacity is fixed: one model replica, no failover, and memory budgeted as a safety margin, because over-allocating a GB10 hangs it and recovery takes a press of the power button. Web search remains the one outbound path, and it is screened centrally.

**Revisit if.** The privacy requirement changes, or demand outgrows one replica.

</div>

<div class="decision" markdown="1">

### A sparse MoE model, chosen for latency over marginal quality

**Decision.** DeepSeek-V4-Flash: 284B parameters in total, 13B active per token.

**Alternatives.** Dense Gemma 4 31B at NVFP4, measured at 7 tok/s. Qwen3.8-27B, which won a blind quality comparison 18–9 but took 50 to 90 seconds per reply. Qwen3.6-35B-A3B, which is fast and fits on one node but scored 32 against 52 on an intelligence index.

**Why.** Decoding on a GB10 is bound by memory bandwidth (273 GB/s). A dense model streams every weight for every token; a sparse one streams only the experts it uses. An answer in 11 seconds beats a slightly better one in 90.

**Cost.** The weights fill both Sparks. Image generation moved to another machine, and vision had to fit in what remained until a later model version read images itself.

**Revisit if.** Hardware with more bandwidth arrives, or a smaller model closes the quality gap.

</div>

<div class="decision" markdown="1">

### vLLM over a faster single-user engine

**Decision.** vLLM, tensor-parallel across both nodes, running the official FP8 weights.

**Alternatives.** ds4-server running a 2-bit quantisation on one Spark, at 10–19 tok/s with aggressive speculative decoding and a disk KV cache.

**Why.** ds4 ignored `response_format`: asked for `{"capital": …}`, it answered "Paris". Structured output decides whether routing, memory classification, decks, and diagrams can run on the main model, and three outages traced back to its absence. vLLM is a serving engine, with continuous batching, paged KV, and cross-node parallelism, and the advantage of speculative decoding shrinks as batches grow. ds4 wins the demo; vLLM wins the product.

**Cost.** A heavier deployment, with nine distinct setup problems that each looked like something else: a missing model class, a newer release that was slower, NICs running at half bandwidth, and downloads that stalled silently.

**Outcome.** Six roles had been pinned to a 4B model purely because it enforced grammars; all six moved to the main model. 287 lines of fallback code were deleted, including a standby model that answered worse without saying so.

</div>

<div class="decision" markdown="1">

### A modular monolith with PostgreSQL for everything durable

**Decision.** One FastAPI service plus workers. PostgreSQL with pgvector holds records, vectors, and work queues.

**Alternatives.** Microservices; FAISS or a dedicated vector database; a message broker; RAGFlow as the document store.

**Why.** Microservices are premature while in-process boundaries are still settling, and a single operator pays for every extra system ([ADR 0001](../adr/0001-clean-architecture-and-modular-structure.md)). With about 439 vectors, a top-10 search took 0.5 ms without an index. A separate store would duplicate the data outside the owner filter, the transaction, and the encryption.

**Cost.** One database that scales vertically, and module boundaries held by tests rather than by networks.

**Revisit if.** Claim contention or vector counts reach the levels described in [Scalability](05-scalability.md).

</div>

<div class="decision" markdown="1">

### The graph answers the turn; it does not run it

**Decision.** LangGraph composes the reply in nine nodes. The turn remains an async generator, and persistence stays at its call sites ([ADR 0012](../adr/0012-the-graph-answers-the-turn-it-does-not-run-it.md)).

**Alternatives.** Making the whole turn a graph with a checkpointer.

**Why.** Executed probes found three problems: a downstream node does not run once the streaming client disconnects, subgraph events vanish, and double writes raise errors. Designs in which the turn was the graph scored 3.2 to 4.5 out of 10.

**Cost.** Two orchestration shapes to understand instead of one.

</div>

<div class="decision" markdown="1">

### One agent; outside capabilities enter as tools

**Decision.** An external capability joins as an MCP tool behind the existing invocation boundary, or not at all ([ADR 0018](../adr/0018-an-outside-agent-enters-as-a-tool-or-not-at-all.md)).

**Alternatives.** Adopting an agent framework as the runtime, or running one beside AniOS for hard tasks.

**Why.** A second agent brings its own tool registry, approval prompt, session log, and outbound calls. Two agents acting for the owner under different rules do not add up to twice the capability. They leave a boundary that no longer means anything.

**Cost.** Capabilities arrive more slowly, one audited server at a time.

</div>

<div class="decision" markdown="1">

### Sharing by copy, not by grant

**Decision.** When a person accepts something shared with them, it is copied into their own store along with its provenance ([ADR 0011](../adr/0011-sharing-by-copy-on-accept.md)).

**Alternatives.** A grant table that gives read access into another person's data.

**Why.** The single-owner invariant is relied on at 133 query sites, 33 of them in deletion and export. With grants, every site that was missed becomes a disclosure or an invisible omission.

**Cost.** Copies diverge from their originals, and storage is duplicated.

</div>

## Serving trade-offs, measured

These figures were measured on the FP8 configuration that preceded the final runtime ([ML system design](../ML_SYSTEM_DESIGN.md)).

| Decision | Measured basis | Trade-off |
| --- | --- | --- |
| Tensor-parallel across 2 nodes, not pipeline | About 149 GiB loaded; one node holds 121.7 GiB | Both nodes stream weights on every token; pipeline would idle one per stage |
| 4-bit KV cache (`nvfp4_ds_mla`) | A 2.29M-token pool at 0.81 utilisation; 87.9% of prompt tokens served from the prefix cache | A documented accuracy caveat; an FP8 KV cache halves the pool and is the first knob to turn |
| Context sized to what fits, not to demand | Median prompt 4.4k tokens, p90 11.7k, maximum 16.1k over 61 turns | 1M context kept because it fit, then lowered to 393k when speculative decoding needed the memory |
| Six concurrent sequences | 85.7 tok/s for one stream, 383.5 tok/s aggregate for six | Memory was never the limit; foreground latency is |
| Kernel verified in the boot log | Forcing the SM12x MoE kernel raised code decode from 26.2 to 63.5 tok/s | A silent fallback costs more than any model choice, and never raises an error |
| GPU memory utilisation 0.81 | At 0.90, spark2 refused and the head hung | Headroom is a safety margin on a node with no remote console |

![ML serving design](../diagrams/ml-serving-design.svg "Historical FP8 configuration: which model ran where, at what precision, and every measured serving setting.")

## Tried and rejected

| Tried | Result | Kept instead |
| --- | --- | --- |
| Speculative decoding, first attempt | The engine crashed, or booted and then died under load | Off until load-tested; enabled later with 75% of draft tokens accepted |
| LMCache | KV divergence at temperature 0; an IPC deadlock | vLLM prefix caching plus prompt layout |
| A newer vLLM release | 9–29% slower on this hardware | The measured version |
| A served Qwen3 reranker | 2 of 5 correct at 67.6 ms, holding 3.6 GB | An in-process MiniLM cross-encoder: 5 of 5 at 39.6 ms |
| Replacing the embedders | No measurable gain at about 500 vectors; text and image spaces must move together | Kept, with a target named for the next hardware step |
| Image generation on a Spark | About 397 s per image, bound by bandwidth | The desktop's RTX 5080 |
| Enforcing the context budget | No measured priorities yet | Observe and record first |
