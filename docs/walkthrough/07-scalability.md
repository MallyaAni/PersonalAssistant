---
title: Scalability
nav: Scalability
eyebrow: Scalability
summary: What the system handles today, what breaks first, what is already shaped to scale, and the target architecture beyond one household.
---

<div class="keypoints" markdown="1">

- AniOS is sized for a household: six concurrent sequences on one model replica. The first limits are decode bandwidth and that single replica, not the application.
- A turn's latency grows with the number of model calls it makes, so the design bounds calls per turn and keeps background work off the foreground path.
- The application tier is already shaped to scale out: stateless API processes, leased work queues, role-level model endpoints, per-person fairness, and a `tenant_id` on new tables.
- The target architecture puts replicated serving pools behind an application-owned placement policy. The serving control plane never gains authority over data or actions.

</div>

## Today's envelope

| Dimension | Measured or configured |
| --- | --- |
| People | One household plus approved friends, including group chats |
| Concurrency | 6 sequences admitted by the model server |
| Throughput | 85.7 tok/s for one stream, 383.5 tok/s aggregate for six (FP8 configuration) |
| Prompt size | Median 4.4k tokens, p90 11.7k, maximum 16.1k |
| KV capacity | 2.29M tokens, about 190 p90-sized conversations; nothing preempted in 1,511 requests (FP8 configuration) |
| Routing decision | 1.78 s median (FP8 configuration) |
| Model calls per turn | 4 for a plain message, plus 1 for a follow-up and 1 per extra step |
| Vector search | Top 10 in 0.5 ms over about 439 vectors with no index; 0.2 ms at 20k vectors with HNSW |

## What breaks first

1. **Decode bandwidth and a single replica.** One tensor-parallel pair bounds aggregate throughput. No second replica exists to absorb load or to survive the loss of a node.
2. **Serial model calls.** The text roles share one deployment, so a turn's latency is the sum of its calls. A deploy's own test sweep, competing with live traffic, once pushed a routing call to 37 s.
3. **GPU memory.** There is no room for a second resident model. Folding vision into the main model freed the memory that a separate vision model had held.
4. **Single-machine services.** PostgreSQL, the gateway, and the workers share spark1, and the iMessage bridge depends on one Mac staying on its network.
5. **Operator time.** One person runs deploys, recovery, and evaluation. Gates and runbooks exist to keep that load bounded.

## What already scales

- **Role-level endpoints.** Reply, routing, vision, embeddings, and reranking resolve independently, so any role can move to its own pool without a code change.
- **A stateless API.** Identity is a session lookup and all state lives in PostgreSQL and Redis, so API processes can be replicated behind the gateway.
- **Leased work.** More workers mean more throughput. Leases, exactly-once slots, and fair claiming hold for any number of workers; three ran concurrently in the capacity test.
- **Bounded cost per turn.** Step ceilings, wall clocks, token budgets, and creation allowances cap the work any one request can cause.
- **A growing tool set.** The tool catalogue keeps prompt size flat as tools and MCP servers are added.
- **Tenancy as a data migration.** New agent tables carry a `tenant_id` from their first migration, so multi-tenancy becomes a data migration rather than a rewrite.

## Target architecture

![Inference scaling target](../diagrams/inference-scaling-target.svg "Blue: implemented application boundaries. Yellow, dashed: planned serving infrastructure.")

- **Replicate before you split.** When a model fits on one device, data-parallel replicas raise independent request throughput. Tensor or pipeline parallelism is reserved for a model that does not fit, because splitting one request adds communication.
- **The application places work.** A capacity and placement policy resolves each role to a stable serving endpoint. Authorisation, memory writes, tool risk, and artifact promotion stay in the application.
- **A control plane for capacity only.** Ray Serve or Kubernetes provides load balancing, back-pressure, autoscaling, and failure replacement, but never an agent's authority.
- **Promotion on evidence.** A pool is promoted only on measured role correctness, warm and cold latency, queueing, saturation, cancellation, and recovery, backed by model-labelled Prometheus metrics and SLOs.

## Beyond one household

<p class="tag-line"><span class="tag planned">Design sketch</span> Not built. This is how the design would change for thousands of users.</p>

| Concern | Today | At thousands of users |
| --- | --- | --- |
| Inference | One tensor-parallel replica, 6 sequences | Replicated pools per role; admission by queue depth; per-tenant token quotas; smaller models for routing and classification |
| Turn latency | Serial calls on one deployment | Routing and classification on a small, fast pool; independent calls in parallel; stream the answer first |
| API | One process behind the gateway | Stateless replicas behind a load balancer; each SSE stream is one request, so no session affinity |
| Work queues | Leased rows in PostgreSQL | The same contract on a broker (SQS or Kafka) once claim contention dominates; idempotency keys unchanged |
| Data | One PostgreSQL | A primary with read replicas; conversation and memory tables partitioned by owner; point-in-time recovery |
| Vectors | One pgvector HNSW index | Partitioned indexes per tenant; a dedicated ANN store beyond tens of millions of vectors |
| Channels | iMessage through one Mac | Provider APIs (SMS, messaging platforms) behind the existing channel contract |
| Tenancy | A single owner per record | `tenant_id` enforced at the repository layer; per-tenant encryption keys |
| Operations | One operator, gates, and runbooks | SLOs per role, on-call rotation, canary deploys |
