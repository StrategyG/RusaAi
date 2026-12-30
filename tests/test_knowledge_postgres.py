import os  # noqa: I001
import secrets
import uuid

import pytest


DSN = os.getenv("RUSA_TEST_DATABASE_URL")
if not DSN:
    pytest.skip("RUSA_TEST_DATABASE_URL is not configured", allow_module_level=True)


@pytest.fixture(scope="module")
def knowledge_store():
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    migration = open("migrations/007_rag_knowledge_pgvector.sql", encoding="utf-8").read()
    embedding_migration = open("migrations/009_knowledge_embedding_384.sql", encoding="utf-8").read()
    scope_migration = open("migrations/011_rag_agent_project_scope.sql", encoding="utf-8").read()
    version_migration = open("migrations/012_rag_knowledge_version_history.sql", encoding="utf-8").read()
    hardening_migration = open("migrations/014_rag_knowledge_tenant_fail_closed.sql", encoding="utf-8").read()
    role_name = "rusa_knowledge_test_" + uuid.uuid4().hex[:12]
    role_password = secrets.token_urlsafe(32)

    with psycopg.connect(DSN, autocommit=True) as admin:
        # The test database is dedicated to CI. The migration is idempotent and must
        # never drop existing application tables or data.
        admin.execute(migration)
        admin.execute(embedding_migration)
        admin.execute(scope_migration)
        admin.execute(version_migration)
        admin.execute(hardening_migration)
        admin.execute(hardening_migration)  # Reapplication is safe on a disposable database.
        admin.execute(
            sql.SQL("CREATE ROLE {} LOGIN NOBYPASSRLS PASSWORD {}").format(
                sql.Identifier(role_name),
                sql.Literal(role_password),
            )
        )
        admin.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role_name))
        )
        admin.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE ON "
                "public.rusa_knowledge_documents TO {}"
            ).format(sql.Identifier(role_name))
        )
        admin.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON "
                "public.rusa_knowledge_chunks TO {}"
            ).format(sql.Identifier(role_name))
        )
        admin.execute(
            sql.SQL(
                "GRANT SELECT, INSERT ON "
                "public.rusa_knowledge_document_versions, "
                "public.rusa_knowledge_version_chunks TO {}"
            ).format(sql.Identifier(role_name))
        )

    connection_options = conninfo_to_dict(DSN)
    connection_options["user"] = role_name
    connection_options["password"] = role_password
    restricted_dsn = make_conninfo(**connection_options)

    from rusa_knowledge.store import PostgresKnowledgeStore

    store = PostgresKnowledgeStore(
        restricted_dsn,
        min_pool_size=1,
        max_pool_size=2,
        db_role=role_name,
    )
    try:
        assert store.check_ready() is True
        yield store, restricted_dsn
    finally:
        store.close()
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(
                sql.SQL("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM {}").format(
                    sql.Identifier(role_name)
                )
            )
            admin.execute(
                sql.SQL("REVOKE ALL PRIVILEGES ON SCHEMA public FROM {}").format(
                    sql.Identifier(role_name)
                )
            )
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role_name)))


def _unit_vector(index: int) -> list[float]:
    vector = [0.0] * 1536
    vector[index] = 1.0
    return vector


def test_pgvector_hybrid_retrieval_and_tenant_rls(knowledge_store):
    import psycopg

    store, restricted_dsn = knowledge_store
    tenant_a_document = store.ingest_document(
        tenant_id="tenant-a",
        collection="agent",
        source_uri="kb://tenant-a/guide",
        title="Tenant A Guide",
        content_hash="a" * 64,
        metadata={"owner": "tenant-a"},
        chunks=["alpha needle is present in the RUSA knowledge corpus"],
        embeddings=[_unit_vector(0)],
    )
    tenant_b_document = store.ingest_document(
        tenant_id="tenant-b",
        collection="agent",
        source_uri="kb://tenant-b/guide",
        title="Tenant B Guide",
        content_hash="b" * 64,
        metadata={"owner": "tenant-b"},
        chunks=["beta private material is not visible to tenant A"],
        embeddings=[_unit_vector(1)],
    )

    results = store.search(
        tenant_id="tenant-a",
        collection="agent",
        query="needle",
        query_embedding=_unit_vector(0),
        limit=5,
    )
    assert results
    assert results[0]["document_id"] == tenant_a_document
    assert tenant_b_document not in {item["document_id"] for item in results}
    assert results[0]["source_uri"] == "kb://tenant-a/guide"

    document = store.get_document(
        tenant_id="tenant-a",
        collection="agent",
        document_id=tenant_a_document,
    )
    assert document is not None
    assert "alpha needle" in document["content"]
    assert store.list_collections(tenant_id="tenant-a") == [
        {"collection": "agent", "document_count": 1}
    ]

    # Query without a tenant filter: FORCE ROW LEVEL SECURITY must still hide
    # tenant B from the restricted non-superuser application role.
    with psycopg.connect(restricted_dsn) as connection:
        connection.execute("SELECT set_config('rusa.tenant_id', %s, true)", ("tenant-a",))
        visible = connection.execute(
            "SELECT tenant_id FROM public.rusa_knowledge_documents ORDER BY tenant_id"
        ).fetchall()
    assert visible == [("tenant-a",)]



def test_knowledge_store_readiness_rejects_bypassrls_database_identity():
    from rusa_knowledge.store import PostgresKnowledgeStore

    store = PostgresKnowledgeStore(DSN, min_pool_size=1, max_pool_size=1)
    try:
        # CI's database owner is a superuser. It must not be accepted as an
        # application identity for tenant-isolated knowledge operations.
        assert store.check_ready() is False
    finally:
        store.close()



def _unit_vector_384(index: int) -> list[float]:
    vector = [0.0] * 384
    vector[index] = 1.0
    return vector


def test_pgvector_384d_backfill_preserves_legacy_vectors(knowledge_store):
    from rusa_knowledge.store import PostgresKnowledgeStore

    legacy_store, restricted_dsn = knowledge_store
    tenant_id = "tenant-reembed"
    document_id = legacy_store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://tenant-reembed/legacy",
        title="Legacy guide",
        content_hash="c" * 64,
        metadata={"owner": tenant_id},
        chunks=["RUSA legacy knowledge needs new E5 embeddings"],
        embeddings=[_unit_vector(0)],
    )

    e5_store = PostgresKnowledgeStore(
        restricted_dsn,
        dimensions=384,
        min_pool_size=1,
        max_pool_size=2,
        db_role=legacy_store.db_role,
    )
    try:
        assert e5_store.check_ready() is True
        batch = e5_store.fetch_chunks_for_reembedding(
            tenant_id=tenant_id,
            collection="agent",
            limit=16,
        )
        assert len(batch) == 1
        assert batch[0]["content"] == "RUSA legacy knowledge needs new E5 embeddings"
        lexical_results = e5_store.search(
            tenant_id=tenant_id,
            collection="agent",
            query="legacy knowledge",
            query_embedding=_unit_vector_384(7),
            limit=5,
        )
        assert lexical_results
        assert lexical_results[0]["document_id"] == document_id
        assert lexical_results[0]["vector_similarity"] == 0.0
        updated = e5_store.update_reembedded_embeddings(
            tenant_id=tenant_id,
            vectors=[(batch[0]["chunk_id"], _unit_vector_384(7))],
        )
        assert updated == 1
        assert e5_store.fetch_chunks_for_reembedding(
            tenant_id=tenant_id,
            collection="agent",
            limit=16,
        ) == []
        results = e5_store.search(
            tenant_id=tenant_id,
            collection="agent",
            query="RUSA legacy knowledge",
            query_embedding=_unit_vector_384(7),
            limit=5,
        )
        assert results
        assert results[0]["document_id"] == document_id
    finally:
        e5_store.close()


def test_agent_scoped_retrieval_includes_shared_and_own_knowledge_only(knowledge_store):
    store, _ = knowledge_store
    tenant_id = "tenant-agent-scope"
    shared_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-scope/shared",
        title="Shared knowledge",
        content_hash="c" * 64,
        metadata={"knowledge_scope": "shared", "agent_ids": []},
        chunks=["scope needle shared architecture evidence"],
        embeddings=[_unit_vector(0)],
    )
    analyst_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-scope/analyst",
        title="Analyst private knowledge",
        content_hash="d" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-analyst"],
        },
        chunks=["scope needle analyst-only task analysis evidence"],
        embeddings=[_unit_vector(0)],
    )
    security_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-scope/security",
        title="Security private knowledge",
        content_hash="e" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-security"],
        },
        chunks=["scope needle security-only threat analysis evidence"],
        embeddings=[_unit_vector(0)],
    )

    analyst_results = store.search(
        tenant_id=tenant_id,
        collection="agent",
        query="scope needle",
        query_embedding=_unit_vector(0),
        limit=10,
        agent_id="aicode-analyst",
    )
    analyst_ids = {item["document_id"] for item in analyst_results}
    assert shared_id in analyst_ids
    assert analyst_id in analyst_ids
    assert security_id not in analyst_ids

    shared_results = store.search(
        tenant_id=tenant_id,
        collection="agent",
        query="scope needle",
        query_embedding=_unit_vector(0),
        limit=10,
    )
    shared_result_ids = {item["document_id"] for item in shared_results}
    assert shared_id in shared_result_ids
    assert analyst_id not in shared_result_ids
    assert security_id not in shared_result_ids

    assert store.get_document(
        tenant_id=tenant_id,
        collection="agent",
        document_id=analyst_id,
        agent_id="aicode-analyst",
    ) is not None
    assert store.get_document(
        tenant_id=tenant_id,
        collection="agent",
        document_id=analyst_id,
        agent_id="aicode-security",
    ) is None
    assert store.get_document(
        tenant_id=tenant_id,
        collection="agent",
        document_id=security_id,
    ) is None


def test_project_scoped_agent_retrieval_and_collection_counts(knowledge_store):
    store, _ = knowledge_store
    tenant_id = "tenant-agent-project"
    shared_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-project/shared",
        title="Shared platform guidance",
        content_hash="1" * 64,
        metadata={"knowledge_scope": "shared", "agent_ids": []},
        chunks=["project boundary shared platform knowledge"],
        embeddings=[_unit_vector(0)],
    )
    analyst_global_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-project/analyst-global",
        title="Analyst general guidance",
        content_hash="2" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-analyst"],
        },
        chunks=["project boundary analyst general knowledge"],
        embeddings=[_unit_vector(0)],
    )
    analyst_alpha_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-project/analyst-alpha",
        title="Analyst project alpha guidance",
        content_hash="3" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-analyst"],
            "project_id": "project-alpha",
        },
        chunks=["project boundary analyst alpha only knowledge"],
        embeddings=[_unit_vector(0)],
    )
    analyst_beta_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-project/analyst-beta",
        title="Analyst project beta guidance",
        content_hash="4" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-analyst"],
            "project_id": "project-beta",
        },
        chunks=["project boundary analyst beta only knowledge"],
        embeddings=[_unit_vector(0)],
    )
    security_alpha_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://agent-project/security-alpha",
        title="Security project alpha guidance",
        content_hash="5" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-security"],
            "project_id": "project-alpha",
        },
        chunks=["project boundary security alpha only knowledge"],
        embeddings=[_unit_vector(0)],
    )

    alpha_results = store.search(
        tenant_id=tenant_id,
        collection="agent",
        query="project boundary",
        query_embedding=_unit_vector(0),
        limit=10,
        agent_id="aicode-analyst",
        project_id="project-alpha",
    )
    alpha_ids = {item["document_id"] for item in alpha_results}
    assert {shared_id, analyst_global_id, analyst_alpha_id} <= alpha_ids
    assert analyst_beta_id not in alpha_ids
    assert security_alpha_id not in alpha_ids

    beta_results = store.search(
        tenant_id=tenant_id,
        collection="agent",
        query="project boundary",
        query_embedding=_unit_vector(0),
        limit=10,
        agent_id="aicode-analyst",
        project_id="project-beta",
    )
    beta_ids = {item["document_id"] for item in beta_results}
    assert {shared_id, analyst_global_id, analyst_beta_id} <= beta_ids
    assert analyst_alpha_id not in beta_ids
    assert security_alpha_id not in beta_ids

    assert store.get_document(
        tenant_id=tenant_id,
        collection="agent",
        document_id=analyst_alpha_id,
        agent_id="aicode-analyst",
        project_id="project-alpha",
    ) is not None
    assert store.get_document(
        tenant_id=tenant_id,
        collection="agent",
        document_id=analyst_alpha_id,
        agent_id="aicode-analyst",
        project_id="project-beta",
    ) is None

    alpha_collections = store.list_collections(
        tenant_id=tenant_id,
        agent_id="aicode-analyst",
        project_id="project-alpha",
    )
    assert alpha_collections == [{"collection": "agent", "document_count": 3}]

    tenant_shared_collections = store.list_collections(tenant_id=tenant_id)
    assert tenant_shared_collections == [{"collection": "agent", "document_count": 1}]


def test_agent_and_project_scope_validation_rejects_untrusted_identifiers(knowledge_store):
    store, _ = knowledge_store
    with pytest.raises(ValueError, match="agent_id is invalid"):
        store.search(
            tenant_id="tenant-a",
            collection="agent",
            query="needle",
            query_embedding=_unit_vector(0),
            agent_id="analyst/../../security",
        )
    with pytest.raises(ValueError, match="project_id is invalid"):
        store.search(
            tenant_id="tenant-a",
            collection="agent",
            query="needle",
            query_embedding=_unit_vector(0),
            agent_id="aicode-analyst",
            project_id="../other-project",
        )


def test_document_versions_are_immutable_and_idempotent(knowledge_store):
    import psycopg

    store, restricted_dsn = knowledge_store
    tenant_id = "tenant-document-versions"
    document_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://versions/guide",
        title="Versioned guide",
        content_hash="a" * 64,
        metadata={"knowledge_scope": "shared"},
        chunks=["original immutable content"],
        embeddings=[_unit_vector(0)],
    )
    first_versions = store.list_document_versions(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
    )
    assert len(first_versions) == 1
    first_version = first_versions[0]
    assert first_version["version_number"] == 1
    assert first_version["is_current"] is True

    same_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://versions/guide",
        title="Versioned guide",
        content_hash="b" * 64,
        metadata={"knowledge_scope": "shared"},
        chunks=["updated immutable content"],
        embeddings=[_unit_vector(1)],
    )
    assert same_id == document_id
    versions = store.list_document_versions(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
    )
    assert [item["version_number"] for item in versions] == [2, 1]
    assert versions[0]["is_current"] is True
    assert versions[1]["is_current"] is False

    original = store.get_document_version(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
        version_id=first_version["version_id"],
    )
    current = store.get_document_version(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
        version_id=versions[0]["version_id"],
    )
    assert original["content"] == "original immutable content"
    assert current["content"] == "updated immutable content"
    assert original["is_current"] is False
    assert current["is_current"] is True

    # Re-ingesting the exact same fingerprint does not create a duplicate version.
    store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://versions/guide",
        title="Versioned guide",
        content_hash="b" * 64,
        metadata={"knowledge_scope": "shared"},
        chunks=["updated immutable content"],
        embeddings=[_unit_vector(1)],
    )
    assert len(
        store.list_document_versions(
            tenant_id=tenant_id,
            collection="agent",
            document_id=document_id,
        )
    ) == 2

    with psycopg.connect(restricted_dsn, autocommit=True) as connection:
        connection.execute("SELECT set_config('rusa.tenant_id', %s, false)", (tenant_id,))
        privileges = connection.execute(
            """
            SELECT
                has_table_privilege(current_user, 'public.rusa_knowledge_document_versions', 'UPDATE'),
                has_table_privilege(current_user, 'public.rusa_knowledge_document_versions', 'DELETE'),
                has_table_privilege(current_user, 'public.rusa_knowledge_version_chunks', 'UPDATE'),
                has_table_privilege(current_user, 'public.rusa_knowledge_version_chunks', 'DELETE')
            """
        ).fetchone()
    assert privileges == (False, False, False, False)


def test_agent_scoped_version_history_preserves_version_visibility(knowledge_store):
    store, _ = knowledge_store
    tenant_id = "tenant-version-scope"
    document_id = store.ingest_document(
        tenant_id=tenant_id,
        collection="agent",
        source_uri="kb://version-scope/analyst",
        title="Analyst knowledge",
        content_hash="c" * 64,
        metadata={
            "knowledge_scope": "agent_specific",
            "agent_ids": ["aicode-analyst"],
            "project_id": "project-alpha",
        },
        chunks=["analyst project alpha original"],
        embeddings=[_unit_vector(0)],
    )
    first = store.list_document_versions(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
        agent_id="aicode-analyst",
        project_id="project-alpha",
    )
    assert len(first) == 1
    assert store.list_document_versions(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
        agent_id="aicode-security",
        project_id="project-alpha",
    ) == []
    assert store.get_document_version(
        tenant_id=tenant_id,
        collection="agent",
        document_id=document_id,
        version_id=first[0]["version_id"],
        agent_id="aicode-analyst",
        project_id="project-beta",
    ) is None


def test_384d_ingestion_records_version_in_its_own_vector_space(knowledge_store):
    from rusa_knowledge.store import PostgresKnowledgeStore

    legacy_store, restricted_dsn = knowledge_store
    store = PostgresKnowledgeStore(
        restricted_dsn,
        dimensions=384,
        min_pool_size=1,
        max_pool_size=2,
        db_role=legacy_store.db_role,
    )
    try:
        tenant_id = "tenant-384-version-history"
        document_id = store.ingest_document(
            tenant_id=tenant_id,
            collection="agent",
            source_uri="kb://384-versions/guide",
            title="E5 guide",
            content_hash="d" * 64,
            metadata={"knowledge_scope": "shared"},
            chunks=["384-dimensional original passage"],
            embeddings=[_unit_vector_384(3)],
        )
        store.ingest_document(
            tenant_id=tenant_id,
            collection="agent",
            source_uri="kb://384-versions/guide",
            title="E5 guide",
            content_hash="e" * 64,
            metadata={"knowledge_scope": "shared"},
            chunks=["384-dimensional revised passage"],
            embeddings=[_unit_vector_384(4)],
        )
        versions = store.list_document_versions(
            tenant_id=tenant_id,
            collection="agent",
            document_id=document_id,
        )
        assert len(versions) == 2
        historical = store.get_document_version(
            tenant_id=tenant_id,
            collection="agent",
            document_id=document_id,
            version_id=versions[1]["version_id"],
        )
        assert historical["content"] == "384-dimensional original passage"
    finally:
        store.close()


def test_document_version_history_is_tenant_scoped(knowledge_store):
    store, _ = knowledge_store
    owner_tenant = "tenant-version-history-owner"
    other_tenant = "tenant-version-history-other"
    document_id = store.ingest_document(
        tenant_id=owner_tenant,
        collection="agent",
        source_uri="kb://tenant-version-history/private",
        title="Private version history",
        content_hash="f" * 64,
        metadata={"knowledge_scope": "shared"},
        chunks=["tenant-owned historical evidence"],
        embeddings=[_unit_vector(0)],
    )
    owner_versions = store.list_document_versions(
        tenant_id=owner_tenant,
        collection="agent",
        document_id=document_id,
    )
    assert len(owner_versions) == 1
    version_id = owner_versions[0]["version_id"]

    assert store.list_document_versions(
        tenant_id=other_tenant,
        collection="agent",
        document_id=document_id,
    ) == []
    assert store.get_document_version(
        tenant_id=other_tenant,
        collection="agent",
        document_id=document_id,
        version_id=version_id,
    ) is None
    assert store.get_document(
        tenant_id=other_tenant,
        collection="agent",
        document_id=document_id,
    ) is None
    assert store.search(
        tenant_id=other_tenant,
        collection="agent",
        query="historical evidence",
        query_embedding=_unit_vector(0),
        limit=5,
    ) == []


RAG_TABLES = (
    "rusa_knowledge_documents",
    "rusa_knowledge_chunks",
    "rusa_knowledge_document_versions",
    "rusa_knowledge_version_chunks",
)


def test_rls_empty_unset_and_wrong_tenant_denied_on_all_rag_tables(knowledge_store):
    import psycopg
    from psycopg import sql

    store, restricted_dsn = knowledge_store
    tenants = [f"rls-t-{uuid.uuid4().hex}" for _ in range(2)]
    documents = {}
    for tenant in tenants:
        documents[tenant] = store.ingest_document(
            tenant_id=tenant, collection="security", source_uri=f"kb://{tenant}/fixture",
            title="Synthetic tenant isolation fixture", content_hash="a" * 64,
            metadata={}, chunks=["synthetic RLS fixture"], embeddings=[_unit_vector(0)],
        )

    with psycopg.connect(restricted_dsn) as conn:
        queries = [
            sql.SQL("SELECT DISTINCT tenant_id FROM public.{}").format(sql.Identifier(table))
            for table in RAG_TABLES
        ]
        # Fresh session without a tenant GUC sees zero rows, including version history.
        for query in queries:
            assert conn.execute(query).fetchall() == []
        for tenant in ["", "not-a-configured-tenant", *tenants]:
            conn.execute("SELECT set_config('rusa.tenant_id', %s, true)", (tenant,))
            for query in queries:
                assert conn.execute(query).fetchall() == ([(tenant,)] if tenant in tenants else [])
        # A transaction-local context must not survive commit / pooled connection reuse.
        conn.commit()
        assert conn.execute("SELECT current_setting('rusa.tenant_id', true)").fetchone()[0] in ("", None)
        for query in queries:
            assert conn.execute(query).fetchall() == []

        # INSERT a valid-shaped foreign tenant document, with missing/empty/foreign context.
        statement = """INSERT INTO public.rusa_knowledge_documents
            (tenant_id, collection, source_uri, title, content_hash)
            VALUES (%s, 'security', %s, 'denied fixture', %s)"""
        for context in ("", tenants[1]):
            conn.execute("SELECT set_config('rusa.tenant_id', %s, true)", (context,))
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with conn.transaction():
                    conn.execute(statement, (tenants[0], "kb://denied/" + uuid.uuid4().hex, "b" * 64))
        # Direct object identifier requested by another tenant remains invisible.
        conn.execute("SELECT set_config('rusa.tenant_id', %s, true)", (tenants[1],))
        assert conn.execute(
            "SELECT document_id FROM public.rusa_knowledge_documents WHERE document_id=%s",
            (documents[tenants[0]],),
        ).fetchall() == []

    # A privileged migration owner bypasses RLS, but the validated CHECK constraints
    # still forbid a blank tenant_id on each of the four tables.
    with psycopg.connect(DSN) as admin:
        for table in RAG_TABLES:
            insert = sql.SQL(
                "INSERT INTO public.{table} ({columns}) SELECT '', {source} "
                "FROM public.{table} WHERE tenant_id=%s LIMIT 1"
            )
            columns = {
                "rusa_knowledge_documents": (
                    "document_id", "collection", "source_uri", "title", "content_hash", "metadata"
                ),
                "rusa_knowledge_chunks": (
                    "chunk_id", "document_id", "collection", "chunk_index", "content", "embedding"
                ),
                "rusa_knowledge_document_versions": (
                    "version_id", "document_id", "version_number", "collection",
                    "source_uri", "title", "content_hash", "version_fingerprint"
                ),
                "rusa_knowledge_version_chunks": (
                    "version_id", "chunk_index", "content", "embedding", "embedding_384"
                ),
            }[table]
            query = insert.format(
                table=sql.Identifier(table),
                columns=sql.SQL(", ").join(map(sql.Identifier, ("tenant_id", *columns))),
                source=sql.SQL(", ").join(map(sql.Identifier, columns)),
            )
            with pytest.raises(psycopg.errors.CheckViolation) as caught:
                with admin.transaction():
                    admin.execute(query, (tenants[0],))
            assert caught.value.diag.constraint_name == table + "_tenant_nonempty"


def test_readiness_rejects_legacy_or_additional_policy_and_unvalidated_constraint(knowledge_store):
    import psycopg

    store, _ = knowledge_store
    migration = open("migrations/014_rag_knowledge_tenant_fail_closed.sql", encoding="utf-8").read()
    with psycopg.connect(DSN, autocommit=True) as admin:
        try:
            admin.execute(
                """ALTER POLICY rusa_knowledge_documents_tenant_isolation
                   ON public.rusa_knowledge_documents
                   USING (tenant_id = current_setting('rusa.tenant_id', true))
                   WITH CHECK (tenant_id = current_setting('rusa.tenant_id', true))"""
            )
            assert store.check_ready() is False
            admin.execute(migration)
            assert store.check_ready() is True
            admin.execute(
                "CREATE POLICY qc_unexpected_policy ON public.rusa_knowledge_chunks USING (true)"
            )
            assert store.check_ready() is False
        finally:
            admin.execute("DROP POLICY IF EXISTS qc_unexpected_policy ON public.rusa_knowledge_chunks")
            admin.execute(migration)
        try:
            admin.execute(
                """ALTER TABLE public.rusa_knowledge_version_chunks
                   DROP CONSTRAINT rusa_knowledge_version_chunks_tenant_nonempty,
                   ADD CONSTRAINT rusa_knowledge_version_chunks_tenant_nonempty
                   CHECK (tenant_id <> '') NOT VALID"""
            )
            assert store.check_ready() is False
        finally:
            admin.execute(migration)
    assert store.check_ready() is True


def test_migration_rejects_existing_blank_tenant_without_deleting_data(knowledge_store):
    import psycopg

    store, _ = knowledge_store
    migration = open("migrations/014_rag_knowledge_tenant_fail_closed.sql", encoding="utf-8").read()
    fixture_id = uuid.uuid4()
    with psycopg.connect(DSN, autocommit=True) as admin:
        try:
            # Recreate a legacy-invalid row only in the disposable test database.
            admin.execute(
                """ALTER TABLE public.rusa_knowledge_documents
                   DROP CONSTRAINT rusa_knowledge_documents_tenant_nonempty"""
            )
            admin.execute(
                """INSERT INTO public.rusa_knowledge_documents
                   (tenant_id, document_id, collection, source_uri, title, content_hash)
                   VALUES ('', %s, 'security', %s, 'Legacy fixture', %s)""",
                (fixture_id, f"kb://legacy-invalid/{fixture_id}", "a" * 64),
            )
            assert store.check_ready() is False
            with pytest.raises(psycopg.errors.CheckViolation):
                admin.execute(migration)
            admin.execute("ROLLBACK")
            assert admin.execute(
                "SELECT tenant_id FROM public.rusa_knowledge_documents WHERE document_id=%s",
                (fixture_id,),
            ).fetchone() == ("",)
            assert store.check_ready() is False
        finally:
            # Remove only the synthetic fixture, never real or unrelated data.
            admin.execute("ROLLBACK")
            admin.execute(
                "DELETE FROM public.rusa_knowledge_documents WHERE document_id=%s AND tenant_id=''",
                (fixture_id,),
            )
            admin.execute(migration)
    assert store.check_ready() is True
