# Core hardening: worker inference scope

Baseline: main a46b339195e3b2642f5fa4c82001d06f63cc1911.
Scope: RusaAi Control Plane only; does not change Android APK or Model Plane.
Status: development/staging candidate, not production certification.

## Security contract

- A Worker uses one dedicated random secret per tenant, stored only in its secret
  manager. The API registry stores the SHA-256 digest and the exact role array
  `["inference_worker"]`. This role cannot be combined with any other role.
- Worker startup rejects old developer/admin/read-only credentials, missing
  credentials, mismatched tenant claims, and direct Model Plane access.
- Authentication denies this service principal by default. Only
  `GET /v1/models` and `POST /v1/chat/completions` opt in; application task,
  session and validation endpoints deny it. Public health endpoints remain public.
- Task-denial audit remains associated with the authenticated tenant and actor.
  Lack of a mandatory audit sink remains fail-closed.
- Production startup rejects reuse of the upstream model or operator metrics
  secrets as tenant API credentials, and rejects sharing those two secrets.
- Existing ordinary developer/admin/read-only permissions are unchanged.

## Safe rollout (must be executed by authorized operator)

1. Pause AICode, drain active tasks, back up the current database and config.
2. Generate fresh random, distinct per-tenant service secrets, add their digests
   with the exclusive role to the new API registry. Deploy API candidate first
   in staging. Do not expose raw secrets to logs or Git.
3. Configure the candidate Worker with the new mapping and restart it. Test
   discovery/chat and every denied task operation for two separate synthetic
   tenants. Verify persisted denial audits and unchanged task state.
4. Revoke previous privileged Worker credentials. Check old keys receive 401.
   Never repurpose a human credential; if a human key was shared with a worker,
   rotate that human key too.
5. Only promote after the existing production certification gate accepts current
   signed image digests and vulnerability dispositions, and field checks pass.
   Rollback: pause workers and restore the last validated configuration/image;
   do not re-enable privileged worker tokens merely to bypass a failed check.

## Local evidence

Python 3.12, clean development environment; commands:
- `python -m pytest -q tests/test_config.py tests/test_app.py`: 100 passed.
- `python -m pytest -q`: 341 passed, 40 skipped.
- `ruff check rusa_agents rusa_knowledge rusa_mcp tests llm-project/serve`: pass.
- `bandit -q -r rusa_agents rusa_knowledge rusa_mcp --severity-level medium --confidence-level medium`: exit 0.

HTTP tests exercise actual FastAPI routing with synthetic model and audit
adapters. PostgreSQL integration test now additionally exercises two real rows,
API runtime audit sink and denies all task operations with inference-only keys;
database and optional deps were unavailable locally, so this still requires CI.
No current container scan, physical CPU benchmark, live Model Plane, APK field
test, production deployment or certification is implied. Historical CI Trivy
results do not certify current images; use existing production certification
contract (docs/PRODUCTION_CERTIFICATION.md) for fresh exact-digest evidence.
