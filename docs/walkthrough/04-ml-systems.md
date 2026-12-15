---
title: ML systems
nav: ML systems
eyebrow: Machine learning systems
summary: How the models were chosen, served, decoded, retrieved from, evaluated, and replaced on fixed hardware, with every setting backed by a measurement and its provenance.
---

<div class="keypoints" markdown="1">

- Every model, quantisation, and serving setting was chosen from measurements on this hardware, not from model cards. Each serving flag records whether it was measured here, inherited, or left at the engine default.
- Decoding on a GB10 is bound by memory bandwidth, not compute. The levers are sparsity, batching, speculative decoding, and the prefix cache.
- Structured output is an engine property, and it decided the engine. Every parsed decision decodes at temperature 0 inside a JSON Schema grammar.
- Retrieval stays inside PostgreSQL: one aligned text-and-image embedding space, pgvector, a CPU cross-encoder, and thresholds derived from measured distributions.
- Model behaviour is held by evaluation: a blind judge harness, labelled routing cases with per-tool floors, and functional tests against the real model, all measured as rates over several passes.

</div>

## The model stack

| Role | Final configuration |
| --- | --- |
| Replies, routing, structured decisions, vision | DeepSeek-V4.1-Flash-1017, EXL3 at 2.75 bits per weight, on a vLLM build for the GB10. Tensor parallelism across both Sparks; 262,144-token context. The previous model names resolve as aliases. |
| Text embeddings | `nomic-embed-text-v1.5` on vLLM's pooling runner |
| Image embeddings | `nomic-embed-vision-v1.5` on CPU (ONNX), in the same 768-dimension space as text |
| Reranking | A MiniLM cross-encoder, in process, on CPU (ONNX) |
| Vector search | pgvector HNSW indexes inside PostgreSQL |
| Image generation and edits | FLUX.2 Klein 9B and FLUX.1 Kontext in ComfyUI, on the desktop's RTX 5080 |
| Document parsing | Docling on the desktop, with a durable queue on spark1 for the hours it is off |

The serving measurements below were taken on DeepSeek-V4-Flash in FP8, which ran from August to October 2026. They were not repeated after the move to V4.1. They are the evidence behind each decision, not the final runtime's figures ([ML system design](../ML_SYSTEM_DESIGN.md)).

## Choosing the model: bandwidth decides

A GB10 node has 273 GB/s of memory bandwidth, and decoding reads every active weight once per generated token. For DeepSeek-V4-Flash, 13B active parameters at FP8 are about 13 GB per token, split across two ranks: about 24 ms at full bandwidth, a ceiling near 42 tokens per second for one stream. Prose and maths measured 29.8 and 40.0 tok/s, 70 to 95% of that ceiling. Code and counting measured 63.5 and 79.5, above it. The likely cause, repetitive text routing to a stable set of experts whose weights stay cache-resident, is recorded as unmeasured rather than asserted.

The same arithmetic rules out dense models. A dense 31B model streams every weight for every token and measured 7 tok/s. `nvidia-smi` reported 94 to 95% utilisation at 35 W while generating one stream, because the counter measures kernel residency, not work. For a single conversation no flag draws more from the hardware; only batching and speculative decoding do.

| Candidate | Measured | Outcome |
| --- | --- | --- |
| Gemma 4 31B, dense, NVFP4 | 7 tok/s | Rejected: bandwidth-bound on every weight |
| Qwen3.8-27B, BF16 | 4.57 tok/s decode, 71.7 s to first content; preferred 18 to 9 in a blind comparison | Rejected: better answers at unusable latency |
| Qwen3.6-35B-A3B, NVFP4 | Fast, and fits on one node; 32 against 52 on the Artificial Analysis intelligence index | Rejected on quality; it was the better engineering answer |
| DeepSeek-V4-Flash, 2-bit, ds4-server, one node | 10 to 19 tok/s; ignored `response_format` | Rejected: no structured output |
| DeepSeek-V4-Flash, NVFP4 re-quantisation | 41.4 against 41.5 tok/s in a published measurement; larger on disk | Rejected: no upside over the FP8 release |
| DeepSeek-V4-Flash, FP8, vLLM, two nodes | 29.8 to 79.5 tok/s decode by content; 383.5 tok/s aggregate at six streams | Chosen, August 2026 |
| DeepSeek-V4.1-Flash-1017, EXL3 2.75 bpw | Reads images; a chart probe read the trend and a labelled level correctly | Final runtime from 27 October 2026; vision folded in |

### How a model choice is made

Public benchmarks could not settle DeepSeek against Qwen, so the repository carries its own judge harness: 46 cases in 22 categories, each built with the production system-prompt builder so both models see identical context. Comparisons are blind and position-swapped, and a split verdict counts as a tie. The judge is Claude, calibrated first against a known outcome and a planted trap. Results are reported per category, because two models can tie on the total with opposite failure modes. No case uses string matching, and a test enforces that.

The speed profile issues requests strictly one at a time, because parallel load could take down the engine it is measuring. One node holds one large model, so measuring a challenger means stopping the incumbent: collect the incumbent's numbers first.

## Serving on two nodes

| Lever | Evidence | Trade-off |
| --- | --- | --- |
| Tensor parallelism across both nodes, NCCL over RoCE | About 149 GiB loaded; one node holds 121.7 GiB | Both nodes stream weights for every token; pipeline parallelism would idle one node per stage |
| The SM12x MoE kernel (`flashinfer_b12x`, DeepGEMM disabled) | 1.12× maths, 1.15× prose, 2.42× code; code decoding rose from 26.2 to 63.5 tok/s | The fallback is silent; one boot-log line is the only check |
| Six concurrent sequences | 85.7 tok/s aggregate at one stream, 383.5 at six; no preemptions in 1,511 requests | Admission control for a household: memory is not the limit, foreground latency is |
| Speculative decoding (DSpark, five draft tokens) | 75% of draft tokens accepted; about 67 tok/s single-stream code decoding, about 200 tok/s aggregate at six | Draft layers need memory: context fell from 1M to 393k tokens, and a boot takes about 17 minutes |
| Prefix caching, with the prompt laid out for it | 87.9% of prompt tokens served from cache; first token in 5,909 ms cold and about 512 ms warm at 11.7k tokens | Volatile material must come after the append-only history |
| Chunked prefill, long prompts split at 1,024 tokens | A 100k-token agent prompt no longer stalls every other stream's decoding | A long prefill finishes later |
| 4-bit KV cache (`nvfp4_ds_mla`) | A 2.29M-token pool at 0.81 utilisation | A documented accuracy caveat; an FP8 KV cache halves the pool and is the first setting to change |
| `--generation-config vllm` | Sampling comes only from the caller | Without it, the checkpoint's recommended sampling would silently apply to grammar-constrained decisions |

**Every flag records its provenance.** Each serving flag is labelled *measured here*, *inherited* (from a reference command, or from someone else's documented failure), or *engine default*. An inherited flag is one nobody here can yet defend with a number, and its row names the measurement that would. After each change, the effective arguments in the boot log are diffed against that table in both directions. The table once said chunked prefill was off while the engine ran with it on.

**The prompt layout mattered more than the cache.** Per-turn material placed before the history invalidated every cached token after it. Reordered, the second turn of a 34k-token conversation went from 33.1 s to 2.0 s. Placement inside the chat template matters too: the volatile block sent as a user message gave an 8.26× speed-up, while as a system message the template hoisted it to the front and gave 1.05×. A synthetic test had shown 16× while the shipped code showed nothing, so caching claims are measured on the code that ships.

### Foreground priority needs a bound

Chat takes priority over background work through a Redis gate. A deck once spent 7 minutes 9 seconds on a single outline call while chat ran at 17 to 27 calls a minute and the engine had nothing queued: the deck was waiting for a moment with no interactive request in flight, which never came on a busy machine. Background work now yields for at most 20 seconds and then joins the batch, which is what the six sequence slots exist to share. With a deck building, the median short chat request rose from 0.17 s to 0.26 s. Widening the deck from two parallel slides to four made it 17% faster for about 10 ms of chat median.

## Memory arithmetic

- **The KV cache is small in bytes.** Weights and overhead took about 89.9 GiB per node, and each point of GPU utilisation was about 1.2 GiB of KV cache. Multi-head latent attention with a single KV head, stored at 4 bits, costs about 6.8 KiB per token per rank. The pool held 2.29M tokens, and a full 1M-token context cost about 6.6 GiB.
- **The boot log beats the estimate.** Hand arithmetic predicted 8.7 GiB of KV where the engine reported 14.85 GiB. The difference is margin that kept 0.81 utilisation safe, and it is not spent.
- **The smaller node sets the ceiling.** Utilisation is a fraction of the whole 121.69 GiB pool, and both ranks must satisfy it. spark2 also hosted the vision model, so 0.90 was refused there and the head node hung, waiting for a rank that had already died.
- **Context sized to capacity, not demand.** Over 61 real turns, prompts had a median of 4.4k tokens, a p90 of 11.7k, and a maximum of 16.1k. The window went from 1M to 393k tokens when speculative decoding needed memory, and is 262k on the final runtime.
- **Over-allocation hangs the node.** A GB10 does not fail cleanly when memory is over-committed: it hangs, and recovery needs a physical power cycle. A second GPU tenant is sized against measured free memory, never against the total.

## Decoding and structured output

- **Temperature 0 for every decision.** At the runtime's default temperature, one unchanged request alternated among search, delegation, and no tool, and a freshness question answered both yes and no. Only prose is sampled.
- **A grammar on every parsed reply.** The JSON Schema is derived from the Pydantic type that validates the reply, and the engine decodes it as a grammar, so the two cannot drift. The grammar constrains structure only: it cannot make Mermaid valid or a slide well argued.
- **Structured output decided the engine.** Three outages traced to its absence on ds4-server: a presentation feature reverted, image recall returned nothing, and the place suggester returned an empty result. On vLLM, six roles that had been pinned to a 4B model only for its grammar support moved to the main model, and 287 lines of fallback code were deleted.
- **Token budgets are sized for thinking.** A reasoning model spends part of any budget before it answers, and a small budget returns an empty reply rather than a short one.

| Budget | Was, then is | Evidence |
| --- | --- | --- |
| Reply | 1,024 → 4,096 | One reply in six came back empty on open-ended questions; none at 4,096 |
| Memory classification | 256 → 1,024 | Real turns were truncated mid-JSON |
| Deck plan | 2,048 → 4,096 | A real plan needed about 2,000 tokens and truncated on 2 of 3 attempts |
| Image intent | 16 → 1,024 | The model's reasoning surfaced as content: "unparseable content on every upload" |

- **Truncation fails differently per engine.** ds4-server put truncated reasoning into `content`, where it parsed and read like text. vLLM leaves `content` empty. A loud failure is better than plausible garbage.

## Retrieval

- **One aligned space for text and images.** Text and image embeddings share 768 dimensions, so a sentence can find a picture. Every stored vector carries a model-and-scheme signature, retrieval filters on it, and an idempotent backfill rebuilds a space. Replacing one embedder therefore degrades to "not yet rebuilt", never to wrong answers ([ADR 0014](../adr/0014-embedding-upgrade-brief-detail.md)).
- **pgvector over FAISS.** Nine HNSW indexes live in the same database as the rows, their owners, and their encryption, so nearest-neighbour search is a query the planner filters and transacts like any other. At 439 vectors, top-10 search took 0.49 to 0.65 ms and the planner chose a sequential scan. A synthetic 20,000-vector table built its index in 1.95 s and answered in 0.13 to 0.21 ms. FAISS would add a second store with no ownership filter and no transaction. It becomes the right answer at millions of vectors or for GPU-batched retrieval.
- **A small reranker that was right.** An in-process MiniLM cross-encoder ranked 5 of 5 correctly in 39.6 ms; a served Qwen3 reranker managed 2 of 5 in 67.6 ms while holding 3.6 GB. Scores are kept as raw log-odds, because sigmoid scores separated candidates by 0.000 against 0.001.

**Every threshold comes from a measured distribution**, not a default, and each is re-measured after an embedding change.

| Gate | Value | How it was set |
| --- | --- | --- |
| Passive recall of past turns | 0.45, top 3 | At 0.35 it answered 1 of 5 test questions, at 0.40 four, at 0.45 all five; 0.50 added nothing and returned twice the turns |
| Image recall, cross-modal | 0.96 ceiling, 0.006 cluster delta | The modality gap: correct matches landed at 0.91 to 0.954, irrelevant queries at 0.961 and above |
| Tool descriptors | 0.45, top 5 | Correct tools landed at 0.295 to 0.437, unrelated questions at 0.477 and above; offering 100+ tools drops selection accuracy to about 13%, against about 43% with retrieval |
| Web results | 0.4 floor | Bimodal over 40 real results: usable hits at 0.561 to 0.923, noise at 0.046 to 0.346 |
| Document passages | 0.5, top 6 | A real question sat at 0.460 from the right passage and found nothing at 0.35 |

## Evaluation: holding model behaviour

- **A prompt change ships with a functional test.** The test runs against the real model and asserts on what came back; 523 of the 7,797 automated tests do this. Structural tests prove a call happened; they cannot show that the answer got worse.
- **Rates, not examples.** Temperature 0 does not make judgements deterministic. Two passes over the 108 labelled routing cases on 3 September 2026 disagreed in eight categories, with the same code and the same cases. Every gate is a rate over several passes, with its floor set below the measured minimum.
- **Labelled routing cases with per-tool floors.** A tool does not ship until the router is measured choosing it, and the matrix runs against the real router before every deploy.
- **Greedy decoding turns flakiness into a defect.** The diagram agent's "intermittent" failures reproduced every time once decoded greedily, which exposed the real cause ([The agents](03-agents.md#diagram-editable-drawings)).
- **Do not ask the model whether it is finished.** Asked whether search results sufficed, the model said yes 8 times in 8 on results that named two options and gave a figure for neither. Four rewordings moved it between 0 of 8 and 3 of 5 with no trend, so the number of search rounds is decided in code.

## Replacing a model: the V4.1 cutover

The move to DeepSeek-V4.1-Flash-1017 on 27 October 2026 was a script that could roll itself back:

1. **Baseline the old server**, so that "faster" is measured, not assumed.
2. **Stop and disable the old units**, so a reboot cannot start them beside the new ones. The new units also declare a conflict with them.
3. **With GPU memory empty**, copy the image and the model to the second node over the fabric, and build the JIT kernels on both. Building kernels beside loaded weights is known to exhaust a node's memory.
4. **Start the worker, then the head.**
5. **Probe.** Check both served names, two decode probes, the speculative-decoding counters, a vision request, and a tool call. Then run a 200k-token prefill while sampling free memory on both nodes, because spark1 also carries the application stack.
6. **Roll back automatically** if any step fails.

The application change, pointing the vision role at the new model, went through the normal gated deploy afterwards. Compatibility aliases kept the old model names resolving, so no caller had to change on the day. The separate vision model and its memory reservation were retired. Re-measuring serving on V4.1 is the first open item.

## Image generation: the desktop, not the Sparks

Image generation runs FLUX.2 Klein 9B (Q6_K GGUF) for generation and FLUX.1 Kontext for edits, in ComfyUI on the desktop's RTX 5080, and the assistant says so when that machine is off. Diffusion is bandwidth-bound too: the 5080 has roughly 3.5 times a Spark's memory bandwidth, and a 4-bit FLUX.2-dev took 397 s per image on a Spark. Warm generation takes 6.0 s at 1024 × 1024 and four steps. The binding limit was the container's RAM, not the card's VRAM. Docker's VM gave ComfyUI 15.6 GB of RAM, which is where an evicted model goes, so a generation queued back to back with an edit at 2 MP made ComfyUI exit mid-job.

## Tried and rejected

| Approach | Result | Retained instead |
| --- | --- | --- |
| Speculative decoding, first attempt | The engine crashed, or booted and then died on the first real request | Off until load-tested; enabled later with 75% of draft tokens accepted |
| LMCache | KV divergence at temperature 0; an IPC deadlock | vLLM prefix caching with a cache-friendly prompt layout |
| A hard KV-cache byte cap on the reply model | Ignores utilisation; four failed restarts | Banned on the reply model |
| Explaining performance from `nvidia-smi` | 95% "utilisation" at 35 W | The bandwidth roofline |
| Replacing the embedding models | No measurable gain at about 500 vectors; text and image spaces must move together | The existing models, with a named target for the next hardware step |
| Enforcing a context budget | No section priority yet argued against real turn sizes | Measure and record every turn first |
| Embedding distance to merge duplicate facts | Two paraphrases sat further apart than an unrelated fact | A deterministic predicate key |

![ML serving design](../diagrams/ml-serving-design.svg "Historical FP8 configuration: which model ran where, at what precision, with every measured serving setting.")
