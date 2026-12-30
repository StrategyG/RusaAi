-- RCG-QAF QC-02: fail closed for unset/empty tenant context on all four
-- current mainline RAG tables. 013 is reserved by unmerged governance PR #115.
-- Apply after 012 on the dedicated pgvector database, with the migration owner.
-- Existing invalid data causes the entire transaction to fail; no rows are modified.
BEGIN;
SET LOCAL lock_timeout = '10s';

ALTER TABLE public.rusa_knowledge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rusa_knowledge_documents FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rusa_knowledge_documents_tenant_isolation ON public.rusa_knowledge_documents;
CREATE POLICY rusa_knowledge_documents_tenant_isolation
    ON public.rusa_knowledge_documents
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));
ALTER TABLE public.rusa_knowledge_documents
    DROP CONSTRAINT IF EXISTS rusa_knowledge_documents_tenant_nonempty,
    ADD CONSTRAINT rusa_knowledge_documents_tenant_nonempty CHECK (tenant_id <> '');

ALTER TABLE public.rusa_knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rusa_knowledge_chunks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rusa_knowledge_chunks_tenant_isolation ON public.rusa_knowledge_chunks;
CREATE POLICY rusa_knowledge_chunks_tenant_isolation
    ON public.rusa_knowledge_chunks
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));
ALTER TABLE public.rusa_knowledge_chunks
    DROP CONSTRAINT IF EXISTS rusa_knowledge_chunks_tenant_nonempty,
    ADD CONSTRAINT rusa_knowledge_chunks_tenant_nonempty CHECK (tenant_id <> '');

ALTER TABLE public.rusa_knowledge_document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rusa_knowledge_document_versions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rusa_knowledge_document_versions_tenant_isolation ON public.rusa_knowledge_document_versions;
CREATE POLICY rusa_knowledge_document_versions_tenant_isolation
    ON public.rusa_knowledge_document_versions
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));
ALTER TABLE public.rusa_knowledge_document_versions
    DROP CONSTRAINT IF EXISTS rusa_knowledge_document_versions_tenant_nonempty,
    ADD CONSTRAINT rusa_knowledge_document_versions_tenant_nonempty CHECK (tenant_id <> '');

ALTER TABLE public.rusa_knowledge_version_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rusa_knowledge_version_chunks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rusa_knowledge_version_chunks_tenant_isolation ON public.rusa_knowledge_version_chunks;
CREATE POLICY rusa_knowledge_version_chunks_tenant_isolation
    ON public.rusa_knowledge_version_chunks
    USING (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''))
    WITH CHECK (tenant_id = NULLIF(current_setting('rusa.tenant_id', true), ''));
ALTER TABLE public.rusa_knowledge_version_chunks
    DROP CONSTRAINT IF EXISTS rusa_knowledge_version_chunks_tenant_nonempty,
    ADD CONSTRAINT rusa_knowledge_version_chunks_tenant_nonempty CHECK (tenant_id <> '');

-- Do not silently preserve an unexpected permissive policy that could OR-bypass isolation.
DO $rusa$
BEGIN
    IF EXISTS (
        SELECT tablename FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename IN (
              'rusa_knowledge_documents', 'rusa_knowledge_chunks',
              'rusa_knowledge_document_versions', 'rusa_knowledge_version_chunks'
          )
        GROUP BY tablename HAVING count(*) <> 1
    ) THEN
        RAISE EXCEPTION 'Unexpected RAG RLS policy; review before applying tenant hardening';
    END IF;
END;
$rusa$;

COMMIT;
