# RusaAi 3.59 Core Deterministic-First — scope & release gates

Baseline 3.58 Core Premium remains available, this development branch has a separate versionCode 73. Qwen2.5-0.5B stays local (not 1.5B). RAG remains absent from runtime/assets. MCP remains optional/off by default, outside local dependency chain; Notion auth/real connection is not claimed. No paid API, no arbitrary browser/site account actions.

## One workflow: marketplace asset preparation
- Chat shortcut `@aset` / Aktivitas → Lainnya → Aset marketplace. Dedicated ephemeral CSV field, no raw input stored into chat/history/ingatan by the panel. Do not paste customer CSV into ordinary chat. File input must be prepared as **aggregate anonymous data** by the operator. The strict schema excludes any customer field or arbitrary text, requires synthetic SKU-xxx IDs, integer price/cost and explicit seller-assumption basis points. Reject any wrong header, duplicate ID, formula, malformed input, unknown field, maximum 50 rows/16k chars. It does not claim to anonymize a real order export or satisfy UU PDP by itself.
- Deterministic simulation per unit: price - discount (rounded HALF_UP rupiah) = net revenue; fee and assumed tax burden are rounded on net; contribution = net - modal - fee - tax burden - shipping subsidy. Zero net, negative or zero contribution, zero stock → blocked. No auto-discount or tax advice. Explicit 3 photos / title QC / detail QC are pilot heuristics, not marketplace policy.
- Prioritize eligible incomplete assets by aggregate units 30d descending (not unique order count), then contribution, then SKU. Output draft action brief, **no actual creative image or publication**. No predicted revenue. Max ten anonymized candidate entries, no amounts/units/stock or customer data. Changing the CSV invalidates old preview; clipboard copy requires exact payload+target+method SHA-256, one-use TTL 2m, context and kill switch. Manual paste only.
- OutboundGuard359 adds fail-closed checks for common email/phone/labeled identity and normalized basic JSON escaping at existing Action Broker boundary, plus pre-existing secret/Private gates. It is a heuristic not comprehensive PII detection. Review every outbound transfer and no automatic client account writes. Known confidential data should never enter outbound payload at all.
- A2A gateway authenticated readiness `/readyz` probes actual loopback planner/worker/verifier (deadline 750ms per role) before task reservation. Failed/paused role => 503 with zero new row/no retry; existing result remains readable; race after probe still fails closed via existing stage validation. Caddy peer gate and token auth remain. Not a permanent VPS, no live host provisioned.

## Evidence gates and honest decision
Use `python scripts/production_evidence359.py manifest.json --evidence-dir /path/to/private/logs --apk /path/to/exact.apk` with an exact APK digest and all keys defined in script. Evidence inventory only validates path/hash coverage, never certifies content or returns production GO. Use blocked states until owner verifies actual records. Local/CI/emulator passes are not physical evidence.

| Gate | Required evidence before public production | Current status at implementation |
| --- | --- | --- |
| Physical ARM64 | install/upgrade without loss on supported low-end & typical phone; verify actual APK digest | blocked, no physical device |
| Owner signing | owner-controlled release signing and update verification | blocked |
| Device cold start | repeated launch on OEM, background kill/resume, battery/RAM/disk measurements; failed runs counted | blocked |
| PC 8 GB | 2h soak on target i5 gen6, no GPU, actual network interruption/restart; metrics and log hashes | blocked |
| Privacy & tenant isolation | two synthetic accounts on real selected connector, negative cross-account access, prove anonymized dataset + export consent & revocation | blocked; Core is local single-account, optional connector must be independently gated |
| Semantic QA | independently labeled fact/abstention set, measured errors/limits, no claims of zero hallucination by sample alone | blocked |
| First paying workflow | 1 pilot seller with validated scope, 15+ anonymized SKU and operational time/quality measurement, no publication unless approved; no fabrication of payments or revenue | blocked |

Cloud integrations (Colab interactive, actual Drive restore, Notion OAuth, remote A2A) are explicitly optional and require separate authorized live integration verification before advertising those services as production-ready. Free Colab is not 24/7 hosting. Verify a single revenue-producing workflow first, before expanding to more business engines.

For statistics, 0 errors in 50 independent identically distributed trials corresponds to one-sided 95% upper binomial bound 1−0.05^(1/50) ≈ 5.82%; does not guarantee model reliability or apply if tests unrepresentative. Claimed historical 54.25/100 audit or 0/50 model result is not attributed to this APK without source and methodology.
