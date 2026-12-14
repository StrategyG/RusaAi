-- Migration 014: RusaAi Marketing OS — P2 Account & Integration Management (Meta Pilot)
BEGIN;

CREATE TABLE IF NOT EXISTS public.marketing_oauth_states (
    tenant_id           TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    state_token         TEXT NOT NULL,
    platform            TEXT NOT NULL CHECK (platform IN ('meta_instagram', 'meta_facebook_page')),
    login_mode          TEXT NOT NULL CHECK (login_mode IN ('unified', 'instagram_login', 'facebook_login')),
    redirect_uri        TEXT NOT NULL,
    requested_scopes    JSONB NOT NULL DEFAULT '[]'::jsonb,
    actor_id            TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'consumed', 'expired')),
    expires_at          TIMESTAMPTZ NOT NULL,
    consumed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, state_token)
);

CREATE TABLE IF NOT EXISTS public.marketing_connected_accounts (
    id                      TEXT NOT NULL,
    tenant_id               TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    platform                TEXT NOT NULL CHECK (platform IN ('meta_instagram', 'meta_facebook_page')),
    external_account_id     TEXT NOT NULL,
    external_page_id        TEXT,
    account_handle          TEXT NOT NULL,
    account_type            TEXT NOT NULL CHECK (account_type IN ('business', 'creator', 'page')),
    login_mode              TEXT NOT NULL CHECK (login_mode IN ('unified', 'instagram_login', 'facebook_login')),
    credential_ref_id       TEXT NOT NULL,
    granted_scopes_json     JSONB NOT NULL DEFAULT '[]'::jsonb,
    token_expires_at        TIMESTAMPTZ,
    status                  TEXT NOT NULL DEFAULT 'active'
                            CHECK (status IN ('active', 'expiring_soon', 'expired', 'revoked', 'degraded')),
    last_health_check_at    TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, platform, external_account_id),
    CONSTRAINT fk_connected_account_cred_ref
        FOREIGN KEY (tenant_id, credential_ref_id)
        REFERENCES public.marketing_credential_refs (tenant_id, id)
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS public.marketing_publish_executions (
    id                      TEXT NOT NULL,
    tenant_id               TEXT NOT NULL REFERENCES public.marketing_tenants(tenant_id) ON DELETE RESTRICT,
    idempotency_key         TEXT NOT NULL,
    approval_id             TEXT NOT NULL,
    connected_account_id    TEXT NOT NULL,
    platform                TEXT NOT NULL CHECK (platform IN ('meta_instagram', 'meta_facebook_page')),
    media_type              TEXT NOT NULL CHECK (media_type IN ('IMAGE', 'REELS', 'CAROUSEL', 'FEED_POST')),
    container_id            TEXT,
    published_external_id   TEXT,
    status                  TEXT NOT NULL
                            CHECK (status IN ('pending_container', 'container_ready', 'published', 'partial_success', 'failed', 'blocked')),
    config_issue            TEXT,
    error_code              TEXT,
    error_message           TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, idempotency_key),
    CONSTRAINT fk_publish_approval_tenant
        FOREIGN KEY (tenant_id, approval_id)
        REFERENCES public.marketing_approval_requests (tenant_id, id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_publish_account_tenant
        FOREIGN KEY (tenant_id, connected_account_id)
        REFERENCES public.marketing_connected_accounts (tenant_id, id)
        ON DELETE RESTRICT
);

ALTER TABLE public.marketing_oauth_states       ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_oauth_states       FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_connected_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_connected_accounts FORCE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_publish_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.marketing_publish_executions FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS mkt_oauth_states_isolation ON public.marketing_oauth_states;
CREATE POLICY mkt_oauth_states_isolation ON public.marketing_oauth_states
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_connected_accounts_isolation ON public.marketing_connected_accounts;
CREATE POLICY mkt_connected_accounts_isolation ON public.marketing_connected_accounts
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

DROP POLICY IF EXISTS mkt_publish_executions_isolation ON public.marketing_publish_executions;
CREATE POLICY mkt_publish_executions_isolation ON public.marketing_publish_executions
    FOR ALL TO rusa_api_runtime, rusa_worker_runtime
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));

COMMIT;
