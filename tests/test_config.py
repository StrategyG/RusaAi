import hashlib
import json
import os

import pytest

from rusa_agents.config import RuntimeConfig


def set_api_environment(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "RUSA_API_DATABASE_URL",
        "postgresql://rusa_api_login:secret@db/rusa?sslmode=verify-full",
    )
    monkeypatch.setenv(
        "RUSA_API_KEYS_JSON",
        '{"e33cdf9c7f7120b98e8c78408953e07f2ecd183006b5606df349b4c212acf43e":'
        '{"subject":"api-test","tenant_id":"tenant-a","roles":["tenant_admin"]}}',
    )
    monkeypatch.delenv("RUSA_API_KEYS", raising=False)
    monkeypatch.delenv("RUSA_API_KEY", raising=False)
    monkeypatch.setenv("RUSA_METRICS_API_KEY", "m" * 40)
    monkeypatch.setenv("RUSA_TENANT_REPOSITORIES", '{"tenant-a":["StrategyG/RusaAi"]}')
    monkeypatch.setenv("RUSA_MODEL_BASE_URL", "https://model.internal/openai/v1")
    monkeypatch.setenv("RUSA_MODEL_NAME", "rusa-general-4b")
    monkeypatch.setenv("RUSA_MODEL_API_KEY", "r" * 48)
    monkeypatch.delenv("RUSA_LOCAL_MODEL_PATH", raising=False)
    monkeypatch.delenv("RUSA_MODEL_PATH", raising=False)


def set_worker_environment(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "RUSA_WORKER_DATABASE_URL",
        "postgresql://rusa_worker_login:secret@db/rusa?sslmode=verify-full",
    )
    monkeypatch.setenv("RUSA_AUDIT_HMAC_KEY", "a" * 48)
    monkeypatch.setenv("RUSA_WORKSPACE_ROOT", "/srv/rusa/workspaces")
    monkeypatch.setenv("RUSA_GIT_MIRROR_ROOT", "/srv/rusa/mirrors")
    monkeypatch.setenv("RUSA_GITHUB_TOKEN", "github_pat_" + "g" * 32)
    monkeypatch.setenv(
        "RUSA_SANDBOX_IMAGE",
        "registry.internal/sandbox@sha256:" + "a" * 64,
    )
    monkeypatch.setenv("RUSA_TENANT_REPOSITORIES", '{"tenant-a":["StrategyG/RusaAi"]}')
    # The Worker reaches inference only through the RusaAi gateway.
    # It must not receive the Model Plane endpoint or its service credential.
    monkeypatch.delenv("RUSA_MODEL_BASE_URL", raising=False)
    monkeypatch.setenv("RUSA_MODEL_NAME", "rusa-general-4b")
    monkeypatch.delenv("RUSA_MODEL_API_KEY", raising=False)
    monkeypatch.setenv("RUSA_RAG_ENABLED", "false")
    monkeypatch.delenv("RUSA_KNOWLEDGE_DATABASE_URL", raising=False)
    monkeypatch.delenv("RUSA_EMBEDDING_BASE_URL", raising=False)
    monkeypatch.delenv("RUSA_EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("RUSA_LOCAL_MODEL_PATH", raising=False)
    monkeypatch.delenv("RUSA_MODEL_PATH", raising=False)
    worker_key = "w" * 48
    worker_key_digest = hashlib.sha256(worker_key.encode("utf-8")).hexdigest()
    monkeypatch.setenv(
        "RUSA_API_KEYS_JSON",
        json.dumps({
            worker_key_digest: {
                "subject": "rusa-worker-tenant-a",
                "tenant_id": "tenant-a",
                "roles": ["inference_worker"],
            }
        }),
    )
    monkeypatch.setenv("RUSA_WORKER_INFERENCE_GATEWAY", "true")
    monkeypatch.setenv(
        "RUSA_WORKER_INFERENCE_BASE_URL", "https://api.internal/v1"
    )
    monkeypatch.setenv(
        "RUSA_WORKER_INFERENCE_API_KEYS", json.dumps({"tenant-a": worker_key})
    )


def test_production_api_accepts_dedicated_tls_database_role(monkeypatch):
    set_api_environment(monkeypatch)
    RuntimeConfig.from_env().validate_api()


def test_production_worker_accepts_dedicated_tls_database_role(monkeypatch):
    set_worker_environment(monkeypatch)
    RuntimeConfig.from_env().validate_worker()


def test_production_api_rejects_database_without_tls(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv(
        "RUSA_API_DATABASE_URL",
        "postgresql://rusa_api_login:secret@db/rusa",
    )
    with pytest.raises(RuntimeError, match="sslmode"):
        RuntimeConfig.from_env().validate_api()


def test_production_api_rejects_legacy_shared_database_dsn(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.delenv("RUSA_API_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "RUSA_DATABASE_URL",
        "postgresql://rusa:secret@db/rusa?sslmode=verify-full",
    )
    with pytest.raises(RuntimeError, match="RUSA_API_DATABASE_URL"):
        RuntimeConfig.from_env().validate_api()


def test_production_worker_rejects_api_database_identity(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv(
        "RUSA_WORKER_DATABASE_URL",
        "postgresql://rusa_api_login:secret@db/rusa?sslmode=verify-full",
    )
    with pytest.raises(RuntimeError, match="rusa_worker_login"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_mutable_sandbox_tag(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_SANDBOX_IMAGE", "sandbox:latest")
    with pytest.raises(RuntimeError, match="sha256"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_public_placeholder_secrets(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_AUDIT_HMAC_KEY", "AT_LEAST_32_RANDOM_UTF8_BYTES")
    with pytest.raises(RuntimeError, match="placeholder|real secret"):
        RuntimeConfig.from_env().validate_worker()


def test_config_rejects_malformed_tenant_mapping(monkeypatch):
    monkeypatch.setenv("RUSA_TENANT_REPOSITORIES", "not-json")
    with pytest.raises(ValueError, match="RUSA_TENANT_REPOSITORIES"):
        RuntimeConfig.from_env()


def test_aicode_kill_switch_defaults_to_disabled_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("RUSA_AICODE_ENABLED", raising=False)
    assert RuntimeConfig.from_env().aicode_enabled is False


def test_aicode_kill_switch_defaults_to_enabled_in_development(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("RUSA_AICODE_ENABLED", raising=False)
    assert RuntimeConfig.from_env().aicode_enabled is True


def test_aicode_kill_switch_rejects_ambiguous_values(monkeypatch):
    monkeypatch.setenv("RUSA_AICODE_ENABLED", "sometimes")
    with pytest.raises(ValueError, match="RUSA_AICODE_ENABLED"):
        RuntimeConfig.from_env()


def test_production_api_rejects_legacy_raw_api_key_registry(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_API_KEYS", '{"' + "a" * 40 + '":"tenant-a"}')
    with pytest.raises(RuntimeError, match="legacy RUSA_API_KEYS"):
        RuntimeConfig.from_env().validate_api()


def test_api_key_registry_rejects_unknown_roles(monkeypatch):
    monkeypatch.setenv(
        "RUSA_API_KEYS_JSON",
        '{"' + "a" * 64 + '":{"subject":"api-test","tenant_id":"tenant-a","roles":["root"]}}',
    )
    with pytest.raises(ValueError, match="roles"):
        RuntimeConfig.from_env()


def test_production_api_rejects_plain_http_model_endpoint(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_BASE_URL", "http://llama-cpp:8080/v1")

    with pytest.raises(RuntimeError, match="credential-free HTTPS"):
        RuntimeConfig.from_env().validate_api()


def test_production_worker_rejects_direct_model_server_url(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_BASE_URL", "https://model.internal/openai/v1")

    with pytest.raises(RuntimeError, match="must not be provided to the Worker"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_model_server_inference_token(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_API_KEY", "r" * 48)

    with pytest.raises(RuntimeError, match="only the API gateway holds"):
        RuntimeConfig.from_env().validate_worker()


@pytest.mark.parametrize("value", ["1", "true", "yes", "on"])
def test_production_worker_rejects_optional_direct_rag_path(monkeypatch, value):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_RAG_ENABLED", value)

    with pytest.raises(RuntimeError, match="tenant-aware RusaAi embedding gateway"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_ambiguous_rag_flag(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_RAG_ENABLED", "sometimes")

    with pytest.raises(RuntimeError, match="RUSA_RAG_ENABLED must be a boolean"):
        RuntimeConfig.from_env().validate_worker()


@pytest.mark.parametrize(
    "variable,value",
    [
        (
            "RUSA_KNOWLEDGE_DATABASE_URL",
            "postgresql://knowledge_worker:secret@db/rusa?sslmode=verify-full",
        ),
        ("RUSA_EMBEDDING_BASE_URL", "https://model.internal/openai/v1"),
        ("RUSA_EMBEDDING_API_KEY", "e" * 48),
    ],
)
def test_production_worker_rejects_direct_knowledge_or_embedding_credentials(
    monkeypatch, variable, value
):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv(variable, value)

    with pytest.raises(RuntimeError, match=variable):
        RuntimeConfig.from_env().validate_worker()


def test_production_api_rejects_missing_model_gateway_token(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.delenv("RUSA_MODEL_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="RUSA_MODEL_API_KEY"):
        RuntimeConfig.from_env().validate_api()


def test_production_worker_does_not_receive_model_gateway_secret(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.delenv("RUSA_MODEL_API_KEY", raising=False)
    RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_missing_tenant_inference_credential(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_WORKER_INFERENCE_API_KEYS", "{}")
    with pytest.raises(RuntimeError, match="missing tenant tenant-a"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_inference_key_not_bound_to_tenant(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_WORKER_INFERENCE_API_KEYS", json.dumps({"tenant-a": "x" * 48}))
    with pytest.raises(RuntimeError, match="tenant-bound inference principal"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_rejects_unknown_inference_key_tenants(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv(
        "RUSA_WORKER_INFERENCE_API_KEYS",
        json.dumps({"tenant-a": "w" * 48, "tenant-b": "x" * 48}),
    )
    with pytest.raises(RuntimeError, match="outside RUSA_TENANT_REPOSITORIES"):
        RuntimeConfig.from_env().validate_worker()


def test_production_worker_requires_tls_api_gateway(monkeypatch):
    set_worker_environment(monkeypatch)
    monkeypatch.setenv("RUSA_WORKER_INFERENCE_BASE_URL", "http://api:8000/v1")
    with pytest.raises(RuntimeError, match="RUSA_WORKER_INFERENCE_BASE_URL"):
        RuntimeConfig.from_env().validate_worker()



def test_default_model_name_uses_safe_smoke_alias_until_checkpoint_is_approved(monkeypatch):
    monkeypatch.delenv("RUSA_MODEL_NAME", raising=False)
    assert RuntimeConfig.from_env().model_name == "rusaai-cpu-smoke-test"

@pytest.mark.parametrize("variable", ["RUSA_LOCAL_MODEL_PATH", "RUSA_MODEL_PATH"])
def test_production_api_rejects_local_model_artifact_paths(monkeypatch, variable):
    set_api_environment(monkeypatch)
    monkeypatch.setenv(variable, "/srv/rusa/models/local-checkpoint")

    with pytest.raises(RuntimeError, match="RusaModels owns model artifact loading"):
        RuntimeConfig.from_env().validate_api()

@pytest.mark.parametrize("validator", ["validate_api", "validate_worker"])
def test_production_requires_explicit_model_server_identity(monkeypatch, validator):
    if validator == "validate_api":
        set_api_environment(monkeypatch)
    else:
        set_worker_environment(monkeypatch)
    monkeypatch.delenv("RUSA_MODEL_NAME", raising=False)

    with pytest.raises(RuntimeError, match="RUSA_MODEL_NAME"):
        getattr(RuntimeConfig.from_env(), validator)()

def test_production_api_rejects_angle_bracket_model_host_placeholder(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv(
        "RUSA_MODEL_BASE_URL", "https://<model-server-host>/openai/v1"
    )

    with pytest.raises(RuntimeError, match="real model host"):
        RuntimeConfig.from_env().validate_api()

def test_production_api_rejects_placeholder_model_id(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_NAME", "replace-with-registered-rusamodels-model-id")

    with pytest.raises(RuntimeError, match="RUSA_MODEL_NAME"):
        RuntimeConfig.from_env().validate_api()

def test_production_api_requires_rusamodels_openai_v1_endpoint(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_BASE_URL", "https://model.internal/v1")

    with pytest.raises(RuntimeError, match="RusaModels /openai/v1 endpoint"):
        RuntimeConfig.from_env().validate_api()


def test_production_api_rejects_custom_readiness_override(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_MODEL_HEALTH_URL", "https://model.internal/health")

    with pytest.raises(RuntimeError, match="RUSA_MODEL_HEALTH_URL override is forbidden"):
        RuntimeConfig.from_env().validate_api()


@pytest.mark.parametrize("role", ["developer", "tenant_admin", "platform_admin", "read_only"])
def test_production_worker_rejects_nonexclusive_worker_credentials(monkeypatch, role):
    set_worker_environment(monkeypatch)
    registry = json.loads(os.environ["RUSA_API_KEYS_JSON"])
    next(iter(registry.values()))["roles"] = [role]
    monkeypatch.setenv("RUSA_API_KEYS_JSON", json.dumps(registry))
    with pytest.raises(RuntimeError, match="only inference_worker role"):
        RuntimeConfig.from_env().validate_worker()


@pytest.mark.parametrize("role", ["developer", "tenant_admin", "platform_admin", "read_only", "inference_worker"])
def test_registry_rejects_combined_worker_roles(monkeypatch, role):
    set_worker_environment(monkeypatch)
    registry = json.loads(os.environ["RUSA_API_KEYS_JSON"])
    next(iter(registry.values()))["roles"] = ["inference_worker", role]
    monkeypatch.setenv("RUSA_API_KEYS_JSON", json.dumps(registry))
    with pytest.raises(ValueError, match="role must be exclusive"):
        RuntimeConfig.from_env()


def test_production_worker_rejects_other_tenant_inference_only_principal(monkeypatch):
    set_worker_environment(monkeypatch)
    registry = json.loads(os.environ["RUSA_API_KEYS_JSON"])
    next(iter(registry.values()))["tenant_id"] = "tenant-b"
    monkeypatch.setenv("RUSA_API_KEYS_JSON", json.dumps(registry))
    with pytest.raises(RuntimeError, match="tenant-bound inference principal"):
        RuntimeConfig.from_env().validate_worker()

@pytest.mark.parametrize("variable", ["RUSA_METRICS_API_KEY", "RUSA_MODEL_API_KEY"])
def test_production_api_rejects_secret_reuse_across_credential_audiences(monkeypatch, variable):
    set_api_environment(monkeypatch)
    key = "synthetic-inference-worker-key-000000000000"
    registry = json.loads(os.environ["RUSA_API_KEYS_JSON"])
    registry[hashlib.sha256(key.encode()).hexdigest()] = {
        "subject": "worker", "tenant_id": "tenant-a", "roles": ["inference_worker"],
    }
    monkeypatch.setenv("RUSA_API_KEYS_JSON", json.dumps(registry))
    monkeypatch.setenv(variable, key)
    with pytest.raises(RuntimeError, match=f"{variable} must not reuse a tenant API credential"):
        RuntimeConfig.from_env().validate_api()


def test_production_api_rejects_shared_metrics_and_model_secret(monkeypatch):
    set_api_environment(monkeypatch)
    monkeypatch.setenv("RUSA_METRICS_API_KEY", os.environ["RUSA_MODEL_API_KEY"])
    with pytest.raises(RuntimeError, match="must be distinct"):
        RuntimeConfig.from_env().validate_api()
