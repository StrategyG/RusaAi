# RusaAi Architecture v2.0 — repository implementation alignment

## Source authority and implementation boundary

- Source: supplied RusaAi_Architecture_v2.0.md
- Source version: 2.0.0
- Source date: 2026-11-11
- Source status: Proposed Architecture — Not Yet Implemented
- Source SHA-256: 912c791af03216d2eec4fe3b609f46628aea8063510609d5f8e5533c4af36246

The source document is the design authority for this alignment. Its proposed
components must not be described as implemented merely because a directory,
configuration, schema, or interface exists. This repository change is an
incremental implementation baseline, not a claim that the complete v2.0
architecture has shipped.

## Model identity and neural-core specification

The canonical target identity is rusaai-edge-1.54b (RusaAi-Edge-1.54B).
The model blueprint and YAML configuration now describe the v2.0 dense
decoder-only Transformer rather than the previous unrelated 96-layer MoE
blueprint.

| Property | v2.0 target |
|---|---:|
| Architecture | Dense decoder-only Transformer, Pre-Norm |
| Decoder layers | 32 |
| Hidden size | 2,048 |
| Query heads / KV heads | 16 / 4 |
| Head dimension / GQA ratio | 128 / 4 |
| FFN | SwiGLU, intermediate size 5,632 |
| Vocabulary | 48,000 |
| Embeddings | Tied |
| Position encoding | RoPE |
| RMSNorm epsilon | 1e-5 |
| Linear bias / initial dropout | Disabled / 0.0 |
| MoE | Disabled |
| Reference parameter count | 1,541,277,696 |
| Deployment quantization target | GGUF Q4_K_M |

The parameter reference is calculated as 32 × (10,485,760 attention
parameters + 34,603,008 SwiGLU parameters) + 98,304,000 tied embedding
parameters + 133,120 normalization parameters = 1,541,277,696.

The model target is design-only. A non-Qwen foundation checkpoint and
tokenizer are not selected; weights and GGUF artifacts are not built; training
has not started; and no device benchmark has been run. The 100.1M-parameter
from-scratch path is a separate research path, not the 1.54B product model.

### Source-version reconciliation

The older `RUSA_AI_CPU_Deployment_Configuration_v1.0.md` describes a
Qwen3-4B / 8K profile. It is a legacy deployment specification and is not the
v2.0 neural-core identity; it must not be combined with the v2.0 non-Qwen
checkpoint requirement or labeled as RusaAi-Edge.

The separate `RusaAi_Training_Engine_v1.0.md` keeps the product checkpoint
pending audit and uses `rusaai-edge-derived` until a compatible non-Qwen
checkpoint is selected. Its provisional 556.3M candidate documents a 2K
context and is not an approved production dependency. If that candidate is
evaluated, use its actual architecture and 2K context limit until independent
context validation; do not force the 1.54B reference dimensions or 4K profile
onto it.

Accordingly, `rusaai-edge-1.54b` identifies only the exact v2.0 reference
architecture. The CPU sample deployment uses `rusaai-cpu-smoke-test` for
transport testing. A selected checkpoint that differs from the reference
must use the derived identity and its verified configuration.

The existing Qwen3-4B QLoRA configuration is retained as a separate legacy
AICode worker-contract experiment. It is not the RusaAi-Edge neural core, is
not evidence of a non-Qwen foundation checkpoint, and must not be promoted as
the v2.0 core model.

## Control Plane and Model Plane mapping

The repository now marks the two ownership boundaries without copying or
renaming the existing packages:

| Architecture plane | Current repository implementation | Status |
|---|---|---|
| Rusaai Control Plane | rusa_agents/, rusa_knowledge/, rusa_mcp/, migrations/, llm-project/serve/app.py | Existing baseline; not yet physically consolidated under Rusaai/ |
| RusaModels Model Plane | External StrategyG/RusaModels gateway; RusaAi provider adapter and docker-compose.cpu.yml | Control Plane delegates model artifacts/runtime to Model Plane; no claim of full residency management or verified model |
| Shared contracts | schemas/a2a/, schemas/llm/, shared/contracts/agent_contract/, shared/contracts/inference_contract/, shared/contracts/artifact_contract/, shared/schemas/ | Existing A2A/artifact schemas, new agent/artifact ownership markers, and new versioned inference envelope; inference envelope is not yet wired to the public endpoint |

Rusaai/ and RusaModels/ are ownership-boundary documents. They deliberately
avoid duplicate Python packages. Moving the existing code is deferred until
imports, images, migrations, deployment paths, and CI can be migrated in one
reviewed change.

## CPU-first inference baseline

The CPU profile delegates to the separate RusaModels Model Plane, which owns
llama.cpp, read-only GGUF artifacts and model residency. RusaAi owns gateway
authentication and PostgreSQL-backed FIFO admission (migration 010) with an
exact waiting limit, timeout cleanup, lease fencing and cancellation. The
16-GB profile defaults to one active and three waiting requests; the 8-GB
overlay defaults to one active and one waiting request. These are configuration
defaults, not demonstrated device capacity.

Production workers must reach the RusaAi gateway over credential-free HTTPS
with a tenant-bound service credential and no direct Model Plane token.
The CPU development overlay likewise routes through /v1 on the API.
The worker provider includes deadline_ms; gateway admission and generation
share that budget, returning 504 on expiry (or ending an already-started
stream). Ordinary overload returns 429. All gateway replicas with the same
PostgreSQL admission configuration share the durable FIFO state. The
Model Plane runtime's parallel-slot limit remains a separate final cap.
Global FIFO here does not prove per-tenant fairness or deployed end-to-end
performance. Verify all replicas and the live Model Plane in staging.

Context starts at 4K for a checkpoint that supports the v2.0 target; an
audited checkpoint with a lower native limit must use that lower limit.
An 8K context is allowed only after memory validation on the target device.
Q8_0 KV-cache quantization remains optional and must be checked against the
selected llama.cpp build and model. CPU threads should be chosen from
physical-core availability and benchmarked; the checked-in value of four is
an initial profile, not a performance claim.

The 8-GB overlay `docker-compose.cpu-8gb.yml` limits only the Control Plane:
worker 768 MiB, API 512 MiB, web 384 MiB and PostgreSQL 384 MiB (2 GiB total).
The external Model Plane needs its own separately measured memory and CPU
budget. The combined host must retain at least 2 GiB of free physical RAM
during model loading and representative inference. Neither this overlay nor
CI proves physical device capacity or Android deployment.

## Agent, memory, verification, and deployment status

- The current AICode workflow has six specialist worker roles. These are not
  the ten core agents specified by v2.0. See
  docs/AUTONOMOUS_IMPLEMENTATION_ROADMAP.md for the role-by-role mapping.
- The eight DevOps lifecycle specialists and their separate approval-gated
  runtime are not implemented.
- SQLite task memory, PostgreSQL task memory, tenant-scoped RAG, and audit
  facilities exist. The complete five-category memory architecture and its
  lifecycle/retention policies are not yet implemented as one unified store.
- Tool allowlists, deterministic policy checks, isolated validation, tenant
  controls, and audit evidence exist. The complete v2.0 PRM-Lite/ORM pipeline
  and its calibration/evaluation gates are not yet implemented end-to-end.
- Knowledge ingestion and retrieval exist. A complete Carbon OCR/ASR pipeline
  and native image/audio model path are not established by this repository.
- Linux Docker CPU deployment is represented. Windows 11 and Android ARM64
  deployment targets have not been validated here.
- Prometheus metrics cover API requests and AICode workers. API inference
  admission now exports active generations, waiting requests, queue latency,
  and queue rejections; API generation exports completion/stream duration,
  time-to-first-token for streams, and provider errors. Metrics are exported by API processes; admission state is shared in PostgreSQL.
  Model RAM, minimum host free
  RAM, CPU utilization, token throughput, and device benchmarks remain open.

## Change-control rules

1. Keep the architecture source status and model-artifact status explicit.
2. Do not commit model weights, tokenizer payloads, calibration corpora, or
   private GGUF files.
3. Pin model, tokenizer, GGUF, and runtime image revisions and checksums before
   a production release.
4. Keep authorization in the deterministic Policy Engine and tool gateway;
   model output is never an authorization decision.
5. Preserve the existing tenant, queue, lease, audit, sandbox, and CI controls
   while migrating architecture boundaries.
6. Add a versioned contract rather than changing a published v1 contract
   incompatibly.
7. Treat Windows and Android as unverified targets until build, smoke,
   resource, and security evidence is recorded.

## Verification boundary for this change

The repository changes add fail-closed readiness handling when the inference
provider explicitly reports not-ready, low-cardinality Prometheus metrics for API admission/generation and request
deadline expiry, and regression tests for these behaviors. Optional API
request deadlines now bound queue admission and non-streaming/streaming
generation while preserving 429 for ordinary queue overload and 504 for
request-deadline expiry. They also
add exact reference-dimension validation (including
tests for parameter-equivalent head drift), preserve safe `.env.*.example`
templates in isolated sandbox snapshots without copying real dotenv files,
add a bounded 8-GB Compose overlay, and use a smoke-test model alias until
checkpoint approval. They do not select or build a model checkpoint, run
training, produce an approved GGUF artifact, certify a deployment, implement
all agents, or demonstrate the live multi-process deployment. Those items remain
blocked on their stated evidence and implementation work. The scheduler code
and PostgreSQL integration tests now exist, but deployment evidence is separate.
