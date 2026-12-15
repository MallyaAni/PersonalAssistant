---
title: Trade-offs and design choices
nav: Trade-offs
eyebrow: Architectural trade-offs
summary: The decisions that shaped AniOS, the options considered, the evidence behind each choice, what it cost, and what would reverse it.
---

<div class="keypoints" markdown="1">

- Privacy fixed the deployment model: all inference runs on owned hardware. The hardware's memory bandwidth, 273 GB/s per GB10 node, then narrowed the model choice to a sparse mixture-of-experts.
- Interactive latency took priority over marginal quality. A reply in about 11 seconds was preferred to a slightly stronger one that took 50 to 90 seconds.
- The serving engine was chosen for schema-enforced structured output rather than raw speed. That capability decided whether routing and classification could run on the main model.
- Operational simplicity took priority over distribution: a modular monolith, PostgreSQL for vectors and queues, and a single agent runtime.

</div>

## Decision log

| Decision | Chosen | Alternatives | Deciding factor |
| --- | --- | --- | --- |
| Deployment | All inference on two local DGX Sparks | Hosted APIs; hybrid routing | Conversations and memory never leave owned hardware |
| Reply model | DeepSeek-V4.1-Flash-1017, a sparse MoE (since 2026-10-27; previously DeepSeek-V4-Flash) | Dense 27–31B models; smaller MoE models | Decoding is bound by memory bandwidth; the best quality at interactive latency |
| Serving engine | vLLM | ds4-server | Schema-enforced structured output; continuous batching |
| Parallelism | Tensor parallelism across both nodes | Pipeline parallelism; a single node | The original FP8 weights exceeded one node; the final runtime kept the layout |
| Model roles | One model for every text role, and for vision since V4.1 | A model per role | Memory headroom; enforced schemas removed the need for a separate structured-output model |
| Service shape | Modular monolith with background workers | Microservices | Module boundaries still changing; one operator |
| Vector store | pgvector in PostgreSQL | FAISS; a dedicated vector database | Ownership filter, transactions, and encryption in one system |
| Work queues | Leased rows in PostgreSQL | A message broker | Transactional with the data it describes; one fewer system to run |
| Orchestration | LangGraph composes the reply; the turn remains an async generator | The entire turn as a graph | Graph nodes stop when a streaming client disconnects; persistence stays outside the graph |
| Memory writes | Automatic, through a conservative classifier | Approval for every fact | Lower friction; classifier behaviour pinned by functional tests |
| Sharing | Copy on accept (accepted, not built) | Access grants | Preserves the single-owner invariant relied on at 133 query sites |
| External agents | Integrated as MCP tools | Adopting an agent framework | One tool registry, one approval policy, one egress screen |
| Image generation | Desktop GPU, available intermittently | On the Sparks | No memory headroom on the Sparks; about 397 s per image there |

<div class="decision" markdown="1">

### Local inference on owned hardware

**Decision.** Every model that processes a person's messages runs on hardware in the house. The reply model spans two DGX Sparks, embeddings and reranking run alongside it, and image generation runs on a desktop GPU.

**Alternatives.** Hosted model APIs, or a hybrid that sends only difficult requests to a hosted model.

**Rationale.** The product's core commitment is that conversations and memory stay on hardware the owner controls. A hybrid would make that guarantee only as reliable as the classifier deciding what leaves.

**Cost.** Capacity is fixed: one model replica and no failover. Memory is budgeted with deliberate headroom, because over-allocating a GB10 hangs the node and recovery needs a physical power cycle. Web search is the only outbound path, and it passes through a single screened egress point.

**Revisit if.** The privacy requirement is relaxed, or demand exceeds what one replica can serve.

</div>

<div class="decision" markdown="1">

### A sparse mixture-of-experts model, chosen for interactive latency

**Decision.** DeepSeek-V4.1-Flash-1017 serves every text and vision role. It replaced DeepSeek-V4-Flash (284B total parameters, 13B active per token) on 2026-10-27. The selection evidence below was gathered for V4-Flash.

**Alternatives.** Gemma 4 31B, a dense model at NVFP4, measured at 7 tok/s. Qwen3.8-27B, preferred 18 to 9 in a blind quality comparison but taking 50 to 90 seconds per reply. Qwen3.6-35B-A3B, fast and small enough for one node, but scoring 32 against 52 on an intelligence index.

**Rationale.** Decoding on a GB10 is bound by memory bandwidth (273 GB/s). A dense model reads every weight for each generated token; a sparse model reads only the experts it activates. For a conversational product, an answer in about 11 seconds is worth more than a marginally better one in 90.

**Cost.** The model occupies both Sparks. Image generation moved to a separate machine, and vision needed a second model until V4.1 added image understanding.

**Revisit if.** Hardware with materially higher memory bandwidth becomes available, or a smaller model closes the quality gap.

</div>

<div class="decision" markdown="1">

### vLLM, chosen for structured output over single-stream speed

**Decision.** vLLM, with tensor parallelism across both nodes. The first deployment served the official FP8 weights. The final runtime serves DeepSeek-V4.1-Flash-1017 as a 2.75-bit EXL3 quantisation on a vLLM build for the GB10, with a 262,144-token context.

**Alternatives.** ds4-server, running a 2-bit quantisation on one Spark at 10 to 19 tok/s, with speculative decoding and an on-disk KV cache.

**Rationale.** ds4-server did not enforce `response_format`: asked for `{"capital": …}`, it returned "Paris". Schema-enforced output decides whether routing, memory classification, decks, and diagrams can run on the main model, and three earlier outages traced back to its absence. vLLM also provides what a multi-user service needs: continuous batching, a paged KV cache, and cross-node parallelism. Speculative decoding's advantage narrows as the batch grows.

**Cost.** A heavier deployment. Bring-up surfaced nine distinct setup problems, each with misleading symptoms, among them a missing model class, a newer release that was slower on this hardware, network interfaces negotiating half bandwidth, and downloads that stalled silently.

**Outcome.** Six roles had been pinned to a 4B model only because it enforced schemas. All six moved to the main model, and 287 lines of fallback code were removed, including a standby path that degraded answers without reporting it.

</div>

<div class="decision" markdown="1">

### A modular monolith, with PostgreSQL for everything durable

**Decision.** One FastAPI service plus background workers. PostgreSQL with pgvector stores records, embeddings, and work queues.

**Alternatives.** Microservices; FAISS or a dedicated vector database; a message broker; RAGFlow as the document store.

**Rationale.** Service boundaries are premature while module boundaries inside the process are still changing, and a single operator carries the running cost of every additional system ([ADR 0001](../adr/0001-clean-architecture-and-modular-structure.md)). At about 439 vectors, an unindexed top-10 search took 0.5 ms. A separate store would hold copies of the data outside the ownership filter, the transaction boundary, and encryption at rest.

**Cost.** One database that scales vertically, and module boundaries enforced by tests rather than by network separation.

**Revisit if.** Claim contention or vector volume reaches the thresholds described in [Scalability](07-scalability.md).

</div>

<div class="decision" markdown="1">

### The graph composes the reply; it does not own the turn

**Decision.** LangGraph composes the reply across nine nodes. The turn itself remains an async generator, and persistence stays at explicit call sites ([ADR 0012](../adr/0012-the-graph-answers-the-turn-it-does-not-run-it.md)).

**Alternatives.** Modelling the entire turn as a checkpointed graph.

**Rationale.** Probes run against the installed library found three blocking behaviours: downstream nodes stop once the streaming client disconnects, subgraph events are lost, and duplicate writes raise errors. Three designs that made the turn a graph received nine independent reviews, and every one scored between 3.2 and 4.5 out of 10.

**Cost.** Two orchestration patterns to understand instead of one.

</div>

<div class="decision" markdown="1">

### One agent runtime; external capabilities integrate as tools

**Decision.** An external capability joins as an MCP tool behind the existing invocation boundary, or not at all ([ADR 0018](../adr/0018-an-outside-agent-enters-as-a-tool-or-not-at-all.md)).

**Alternatives.** Adopting an agent framework as the runtime, or running one alongside AniOS for complex tasks.

**Rationale.** A second agent brings its own tool registry, approval flow, session log, and outbound network access. Two agents acting for the same owner under different rules do not double the capability; they weaken the security boundary.

**Cost.** New capabilities arrive more slowly, one audited server at a time.

</div>

<div class="decision" markdown="1">

### Sharing by copy rather than by access grant

**Decision.** Accepting a shared item copies it, with its provenance, into the recipient's own store ([ADR 0011](../adr/0011-sharing-by-copy-on-accept.md); accepted, not yet built).

**Alternatives.** A grant table that gives read access into another person's data.

**Rationale.** The single-owner invariant is relied on at 133 query sites, 33 of them in deletion and export. With grants, every site the change missed would become either a disclosure or a silent omission.

**Cost.** Copies diverge from their originals, and storage is duplicated.

</div>

## Where the evidence lives

The measurements behind the model and serving decisions, the memory arithmetic, and the approaches tried and rejected are in [ML systems](04-ml-systems.md). Each decision record is listed in [Communicating decisions](12-communicating-decisions.md).
