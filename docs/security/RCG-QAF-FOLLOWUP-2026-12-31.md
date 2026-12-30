# RCG-QAF 2.0 follow-up — candidate, not production acceptance

Scope: RusaAi Control Plane draft PR #159; user audit baseline main a46b339.
Do not deploy or change main without approved release gates.

| Finding | Candidate status and evidence |
|---|---|
| QC-01 model 1.54B | OPEN: design only. A separately approved, pinned smoke model may be used for Core staging; that does not prove Edge 1.54B exists or is trained. |
| QC-02 RAG tenant RLS | Implemented migration 014 (013 is already reserved by open PR #115) for all four existing tables. Each gets forced RLS, NULLIF for missing/empty context, validated nonempty CHECK, no extra permissive policies. Readiness verifies the exact policies and checks. The [pgvector job for 83e83e3](https://github.com/StrategyG/RusaAi/actions/runs/52818381234/job/163497570228) passed 72 tests including this suite. No production DB migration was run. |
| QC-03 shared scheduler | Baseline code already routes production Worker through tenant-bound API gateway with per-request deadline and PostgreSQL FIFO. Old architecture alignment text corrected. CI tests shared admission and worker binding; real multi-host staging still open. |
| QC-04 runtime evidence | [CI 52813765418](https://github.com/StrategyG/RusaAi/actions/runs/52813765418): 380 passed, 6 skipped; RAG/MCP 66 passed; isolated sandbox 346 passed, 40 skipped. CPU 8/16 GB field benchmark, soak test and APK field testing still open. |
| QC-05 ownership/envelope | Boundary documentation corrected. Physical package move and versioned inference envelope wiring remain separate, not implemented by this change. |

## Migration safety

Migration 014 is atomic and bounded by a lock timeout. It must wait for
operator approval and the dedicated database migration-owner account. It
intentionally aborts if existing blank tenants or unexpected policies are
present; it never silently deletes, rewrites, or reassigns records. Before
staging, inspect counts of affected rows and reconcile migration history
with PR #115. If that branch is promoted later, its five governance tables
and security-definer functions must also reject blank/unset tenant claims
and undergo independent integration tests; this candidate does not install
those unmerged tables. Existing production Worker RAG remains disabled.

## Supply chain

All four candidate containers in CI 52813765418 built and verified linked
Expat 2.11.0 / SQLite 3.54.1. Trivy reported zero CRITICAL, but HIGH counts
of 65 API, 81 sandbox, 84 worker (80 OS + 4 Go stdlib), 66 RAG/MCP (65 OS +
1 Python). These are per-image findings, not unique CVEs. Fixable HIGH gate
failed: pypdf before 7.2.0 and Go stdlib used in the Docker CLI. This candidate
raises the pypdf minimum to 7.2.0 and bounds accumulated PDF text during
extraction; local parser tests with 7.4.2 include actual PDF extraction.
Correction: the previous review read the end of a lexically sorted package
index, not the newest semantic release. The official stable Debian trixie
[repository](https://download.docker.com/linux/debian/dists/trixie/stable/binary-amd64/)
already provides [Docker CLI 29.10.2](https://docs.docker.com/engine/release-notes/29/#29102).
The new worker uses this pin and checks the installed package's minimum
version at build time. The amd64 package's SHA-256 matched its index entry
(`30db99b3dd3b948e9c18749307fdcaf55724c26f5b7a6a7a029dc0eb1ec95f67`).
The extracted CLI reported 29.10.2, build 57d3ebd; its embedded compiler
record identified Go 1.27.5. The image scan must confirm remediation.
No scanner exception or waiver has been introduced.

[Core CI for 83e83e3](https://github.com/StrategyG/RusaAi/actions/runs/52818381234/job/163497569762):
381 passed, 6 skipped. The separate pgvector suite covers several optional
dependencies skipped in the Core job; neither result proves model/runtime
field performance. The next image build and scan must use the new commit.

Local 83e83e3 candidate: 362 passed, 37 skipped (including inaccessible PostgreSQL
integration); Ruff passed. New disposable database tests cover all four
tables, no tenant / empty setting / wrong tenant, transaction reset,
constraint rejection, readiness on altered/extra policies or unvalidated
constraints, and migration rejection without deleting a synthetic invalid
row. No updated Q or EC score is claimed before independent re-QC. Technical
and Quality acceptance remain NO-GO; risk and operator approval remain open.
