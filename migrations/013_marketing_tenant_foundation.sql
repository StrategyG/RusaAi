-- Migration 013: RusaAi Marketing OS — P1 Multi-Tenant Foundation
-- Compatible with StrategyG/RusaAi (migrations 001-012)
-- Mandatory PostgreSQL RLS using GUC: current_setting('rusa.tenant_id', true)

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rusa_api_runtime') THEN
        CREATE ROLE rusa_api_runtime NOLOGIN NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rusa_worker_runtime') THEN
        CREATE ROLE rusa_worker_runtime NOLOGIN NOBYPASSRLS;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.marketing_tenants (
    tenant_id           TEXT PRIMARY KEY,
    display_name        TEXT NOT NULL,
    plan_tier           TEXT NOT NULL DEFAULT 'starter'
                        CHECK (plan_tier IN ('starter', 'growth', 'agency', 'enterprise')),
    status              TEXT NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'suspended', 'offboarded')),
    kill_switch_active  BOOLEAN NOT NULL DEFAULT FALSE,
    kill_switch_reason  TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.marketing_business_profiles (
    id                  TEXT NOT NULL,
    tenant_id           TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    company_name        TEXT NOT NULL,
    industry            TEXT NOT NULL,
    website_url         TEXT,
    target_audience     TEXT NOT NULL,
    value_proposition   TEXT NOT NULL,
    geography           TEXT NOT NULL DEFAULT 'ID',
    languages_json      JSONB NOT NULL DEFAULT '["id"]'::jsonb,
    goals_json          JSONB NOT NULL DEFAULT '[]'::jsonb,
    constraints_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE IF NOT EXISTS public.marketing_brand_profiles (
    id                      TEXT NOT NULL,
    tenant_id               TEXT NOT NULL,
    business_profile_id     TEXT NOT NULL,
    brand_name              TEXT NOT NULL,
    tone_of_voice           TEXT NOT NULL,
    visual_guidelines_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    forbidden_claims_json   JSONB NOT NULL DEFAULT '[]'::jsonb,
    disclosure_policy       TEXT NOT NULL DEFAULT 'transparent_ai_assisted',
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT fk_brand_business_tenant
        FOREIGN KEY (tenant_id, business_profile_id)
        REFERENCES public.marketing_business_profiles (tenant_id, id)
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS public.marketing_product_catalog (
    id                      TEXT NOT NULL,
    tenant_id               TEXT NOT NULL,
    business_profile_id     TEXT NOT NULL,
    sku_code                TEXT NOT NULL,
    product_name            TEXT NOT NULL,
    description             TEXT NOT NULL,
    category                TEXT NOT NULL DEFAULT 'general',
    pricing_summary         TEXT,
    landing_url             TEXT,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, sku_code),
    CONSTRAINT fk_product_business_tenant
        FOREIGN KEY (tenant_id, business_profile_id)
        REFERENCES public.marketing_business_profiles (tenant_id, id)
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS public.marketing_credential_refs (
    id                  TEXT NOT NULL,
    tenant_id           TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    platform            TEXT NOT NULL,
    account_handle      TEXT NOT NULL,
    auth_mode           TEXT NOT NULL CHECK (auth_mode IN ('official_api', 'browser_permitted')),
    vault_secret_ref    TEXT NOT NULL CHECK (vault_secret_ref LIKE 'vault://%'),
    key_version         INTEGER NOT NULL DEFAULT 1 CHECK (key_version >= 1),
    scopes_json         JSONB NOT NULL DEFAULT '[]'::jsonb,
    status              TEXT NOT NULL DEFAULT 'active'
                        CHECK (status IN ('pending_auth', 'active', 'expired', 'revoked', 'error')),
    expires_at          TIMESTAMPTZ,
    revoked_at          TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, platform, account_handle)
);

CREATE TABLE IF NOT EXISTS public.marketing_approval_requests (
    id                  TEXT NOT NULL,
    tenant_id           TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    workflow_id         TEXT NOT NULL,
    task_id             TEXT NOT NULL,
    action_type         TEXT NOT NULL,
    risk_tier           TEXT NOT NULL CHECK (risk_tier IN ('R0', 'R1', 'R2', 'R3')),
    payload_sha256      TEXT NOT NULL CHECK (char_length(payload_sha256) = 64),
    preview_summary     TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'approved', 'rejected', 'expired', 'revoked', 'consumed')),
    requested_by        TEXT NOT NULL,
    decided_by          TEXT,
    decided_at          TIMESTAMPTZ,
    decision_reason     TEXT,
    expires_at          TIMESTAMPTZ NOT NULL,
    consumed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE IF NOT EXISTS public.marketing_audit_events (
    id                  BIGSERIAL PRIMARY KEY,
    tenant_id           TEXT NOT NULL,
    workflow_id         TEXT,
    task_id             TEXT,
    actor               TEXT NOT NULL,
    action_type         TEXT NOT NULL,
    risk_tier           TEXT NOT NULL CHECK (risk_tier IN ('R0', 'R1', 'R2', 'R3')),
    decision            TEXT NOT NULL CHECK (decision IN ('allow', 'deny', 'require_approval', 'recorded')),
    approval_id         TEXT,
    payload_sha256      TEXT,
    details_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
    previous_hash       TEXT NOT NULL,
    record_hash         TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION public.fn_marketing_audit_immutable()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'marketing_audit_events is append-only; UPDATE and DELETE are prohibited';
END;
$$;

DROP TRIGGER IF EXISTS trg_marketing_audit_immutable ON public.marketing_audit_events;
CREATE TRIGGER trg_marketing_audit_immutable
    BEFORE UPDATE OR DELETE ON public.marketing_audit_events
    FOR EACH ROW EXECUTE FUNCTION public.fn_marketing_audit_immutable();

DROP TRIGGER IF EXISTS trg_marketing_audit_no_truncate ON public.marketing_audit_events;
CREATE TRIGGER trg_marketing_audit_no_truncate
    BEFORE TRUNCATE ON public.marketing_audit_events
    FOR EACH STATEMENT EXECUTE FUNCTION public.fn_marketing_audit_immutable();

ALTER TABLE public.marketing_tenants            ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_tenants            FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_business_profiles  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_business_profiles  FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_brand_profiles     ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_brand_profiles     FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_product_catalog    ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_product_catalog    FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_credential_refs    ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_credential_refs    FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_approval_requests  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_approval_requests  FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_audit_events       ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_audit_events       FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS mkt_tenants_isolation ON public.marketing_tenants;
CREATE POLICY mkt_tenants_isolation ON public.marketing_tenants
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_business_profiles_isolation ON public.marketing_business_profiles;
CREATE POLICY mkt_business_profiles_isolation ON public.marketing_business_profiles
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_brand_profiles_isolation ON public.marketing_brand_profiles;
CREATE POLICY mkt_brand_profiles_isolation ON public.marketing_brand_profiles
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_product_catalog_isolation ON public.marketing_product_catalog;
CREATE POLICY mkt_product_catalog_isolation ON public.marketing_product_catalog
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_credential_refs_isolation ON public.marketing_credential_refs;
CREATE POLICY mkt_credential_refs_isolation ON public.marketing_credential_refs
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_approval_requests_isolation ON public.marketing_approval_requests;
CREATE POLICY mkt_approval_requests_isolation ON public.marketing_approval_requests
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_audit_events_isolation ON public.marketing_audit_events;
CREATE POLICY mkt_audit_events_isolation ON public.marketing_audit_events
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

COMMIT;
