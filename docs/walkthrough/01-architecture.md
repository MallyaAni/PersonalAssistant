---
title: Architecture
nav: Architecture
eyebrow: System architecture & design
summary: A modular monolith with background workers on four machines, one public surface, and every model behind a role-level adapter.
---

<div class="keypoints" markdown="1">

- One FastAPI backend and a handful of worker processes, not microservices. Module boundaries are enforced by tests rather than by network hops.
- Four machines and one public surface: the gateway behind a Cloudflare tunnel. The databases listen on loopback and the models stay on the private LAN.
- Each model role (reply, routing, vision, embeddings, reranking) resolves independently through an OpenAI-compatible adapter, so a role can move without touching its callers.
- A turn is several model calls, and latency depends on how many a turn makes more than on any single one.

</div>

## Deployment

![Runtime and deployment](../diagrams/runtime-deployment.svg "What runs in Docker Compose, under systemd, and on each machine.")

| Machine | Runs | Availability |
| --- | --- | --- |
| spark1 (DGX Spark) | Every application container, PostgreSQL, Redis, the tunnel, embeddings, tensor-parallel rank 0 | Always on |
| spark2 (DGX Spark) | Tensor-parallel rank 1; first backup mirror | Always on |
| Mac | The iMessage bridge, the only process that touches Messages; second backup mirror, ciphertext only | Always on |
| Desktop (RTX 5080, 16 GB) | ComfyUI for image generation and editing; Docling for document parsing | Intermittent; requests that need it say so when it is off |

## Components

| Layer | Components | Responsibility |
| --- | --- | --- |
| Channels | React console served by the gateway; iMessage bridge on the Mac | Accept requests; deliver streamed replies, texts, and images |
| API | FastAPI: auth, chat (SSE), memory, artifacts, runs | Resolve the owner, validate, stream; the only entry point |
| Orchestration | Main action selector, turn step loop, conversation service, memory coordinator, specialised agents | Decide what a turn needs, assemble context, run tools, persist |
| Workers | Discovery worker (Scout sweeps, scheduled tasks, iMessage polling, durable runs); presentation worker; maintenance timers | Work that outlives a request |
| Inference | vLLM serving DeepSeek-V4.1-Flash-1017 (tensor-parallel 2); vLLM serving Nomic text embeddings; in-process ONNX reranker and image embedder; ComfyUI (FLUX.2 Klein) on the desktop | Every model call, behind role-level adapters |
| State | PostgreSQL 16 with pgvector (system of record and work queues); Redis (coordination only); artifact files | Durable data, vectors, leases, rate windows |
| External | Web search (Tavily, Brave); MCP servers; Apple iMessage; Cloudflare | The only outbound boundaries |

## The life of a request

1. **Receive.** The browser posts to the chat API through the gateway. A text arrives on the Mac, where the bridge accepts only allowlisted senders, and a worker on spark1 polls for it every 3 s, or every 1.5 s during a conversation.
2. **Identify.** The session resolves to an immutable owner id derived on the server. Every query that follows is scoped to it.
3. **Decide.** The main action selector shows the model the conversation and the available tools. The model replies with a native tool call, or with no call if the turn needs no tool. Up to three steps can follow, each seeing the result of the one before.
4. **Assemble context.** The prompt is built from the recent window, a rolling digest, matching long-term memories, images in view, and any retrieved evidence. Each section has a token budget and a priority, and the order keeps the cached prefix stable.
5. **Answer.** The reply streams over SSE. Retrieved material sits in the prompt as untrusted evidence.
6. **Remember.** The exchange is stored encrypted and embedded, and a classifier decides whether it stated a fact worth keeping.
7. **Deliver.** The reply streams to the browser, or goes back through the Mac as a text threaded to the message it answers.

A plain turn makes four model calls: embedding, routing, reply, and memory classification. A follow-up adds one call to resolve what "it" or "that" refers to, and each extra step adds a routing call. The text roles share one deployment, so calls serialise.

## Boundaries

- **Layers.** Routes delegate to services, services compose domain packages, and repositories own persistence ([ADR 0001](../adr/0001-clean-architecture-and-modular-structure.md)). A boundary test fails the suite when a lower layer imports the API, when a module lands in the wrong package, or when a second outbound-screening policy appears.
- **Inference.** Services depend on neutral text, vision, and embedding contracts, with an adapter chosen per role. Loading models and placing caches are outside the adapter ([ADR 0008](../adr/0008-provider-neutral-inference-boundary.md)). Moving vision from a separate Qwen3-VL-8B onto the main model changed configuration, not code.
- **Orchestration framework.** A nine-node LangGraph composes the reply. The turn itself stays an async generator, and persistence stays at its call sites ([ADR 0012](../adr/0012-the-graph-answers-the-turn-it-does-not-run-it.md)). Executed probes showed that a downstream node does not run once a streaming client disconnects, so the graph composes the answer and never owns a write.
- **Registries.** Tools, agents, and prompts each have one registry. The router, the capability list in the reply prompt, the web status line, and the iMessage "working on it" bubble all read the same tool registry.

## Trust boundaries and data protection

![Authentication and ownership](../diagrams/authentication-subsystem.svg "How a login becomes one server-derived owner across every request.")

- **One public surface.** The gateway serves the compiled app and proxies `/api` on one origin. No inbound port is open on the LAN, and PostgreSQL and Redis bind to loopback.
- **Identity.** Accounts are invite-only. Passwords are stored as Argon2id hashes and session tokens only as digests, and sessions are revoked on logout, password change, or account disable. The owner id is derived on the server and never accepted from the browser ([ADR 0010](../adr/0010-invite-identity-and-revocable-sessions.md)). Scoped tokens (`memory:read`, `runs:act`, and so on) give least privilege.
- **Data at rest.** Conversation turns, memory, and artifact bytes are sealed with AES-256-GCM, and the key is escrowed off both Sparks. Phone numbers and addresses are looked up by a keyed HMAC digest, so a database dump cannot be enumerated offline.
- **Egress.** One screening policy applies to anything that leaves the house, whether a search query or an MCP tool argument. A test fails if a second policy appears.
- **Untrusted input.** Search results, tool output, recalled turns, and memories enter the prompt as literal evidence. They cannot grant a permission or carry an instruction.
- **Group chats.** A room is its own account, and every participant must be an approved user. A fact said in the room is never written into another member's memory, and the room sees only the non-sensitive part of each member's profile ([ADR 0016](../adr/0016-a-group-is-an-account.md)).
