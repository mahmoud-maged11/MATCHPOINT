import hashlib
import json
from pathlib import Path

import pytest
import downstream_orchestration as module


@pytest.fixture
def packaged_runtime(tmp_path):
    roots = (
        "scrapers", "database", "dbt",
        "clickhouse_loader", "clickhouse/contracts",
    )

    for root in roots:
        (tmp_path / root).mkdir(parents=True)

    source = tmp_path / "matchpoint_process_tree.py"
    source.write_text("# runtime source", encoding="utf-8")

    manifest = {
        "git_sha": "a" * 40,
        "files": {
            str(source.resolve()): hashlib.sha256(
                source.read_bytes()
            ).hexdigest()
        },
    }

    path = tmp_path / "runtime-provenance.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    return tmp_path, source, path


def test_valid_packaged_provenance(packaged_runtime):
    root, _, _ = packaged_runtime
    assert module.verify_packaged_provenance(root, "a" * 40) == "a" * 40


@pytest.mark.parametrize("change", [
    "modified", "missing", "additional", "wrong_revision",
    "invalid_digest", "empty_inventory", "invalid_json",
])
def test_invalid_packaged_provenance(packaged_runtime, change):
    root, source, path = packaged_runtime
    revision = "a" * 40

    if change == "modified":
        source.write_text("# changed", encoding="utf-8")
    elif change == "missing":
        source.unlink()
    elif change == "additional":
        (root / "scrapers" / "extra.py").write_text("pass")
    elif change == "wrong_revision":
        revision = "b" * 40
    elif change == "invalid_json":
        path.write_text("{invalid")
    else:
        manifest = json.loads(path.read_text())
        if change == "invalid_digest":
            manifest["files"][str(source.resolve())] = "invalid"
        elif change == "empty_inventory":
            manifest["files"] = {}
        path.write_text(json.dumps(manifest))

    with pytest.raises(module.ConfigurationError):
        module.verify_packaged_provenance(root, revision)


def test_downstream_credential_isolation(monkeypatch):
    credentials = {
        "POSTGRES_PASSWORD": "dbt-test",
        "PG_PASSWORD": "loader-test",
        "CH_PASSWORD": "publisher-test",
        "INGEST_PASSWORD": "ingest-test",
        "AIRFLOW__CORE__FERNET_KEY": "fernet-test",
        "UNKNOWN_SECRET": "unknown-test",
    }

    for key, value in credentials.items():
        monkeypatch.setenv(key, value)

    dbt = module.build_downstream_child_environment(
        ["python", "run_dbt.py"]
    )
    loader = module.build_downstream_child_environment(
        ["python", "gold_loader.py"]
    )
    generic = module.build_downstream_child_environment(
        ["python", "-c", "pass"]
    )

    assert dbt["POSTGRES_PASSWORD"] == "dbt-test"
    assert loader["PG_PASSWORD"] == "loader-test"
    assert loader["CH_PASSWORD"] == "publisher-test"

    assert "PG_PASSWORD" not in dbt
    assert "CH_PASSWORD" not in dbt
    assert "POSTGRES_PASSWORD" not in loader

    for env in (dbt, loader, generic):
        assert "INGEST_PASSWORD" not in env
        assert "AIRFLOW__CORE__FERNET_KEY" not in env
        assert "UNKNOWN_SECRET" not in env
        assert env["MATCHPOINT_PROCESS_TREE_ROOT"] == "1"

    assert not set(credentials).intersection(generic)


@pytest.fixture
def production_loader_environment(monkeypatch):
    values = {
        "MATCHPOINT_ENVIRONMENT": "production",
        "PG_HOST": "postgres",
        "PG_PORT": "5432",
        "PG_DATABASE": "matchpoint",
        "PG_USER": "loader-test",
        "PG_PASSWORD": "loader-password-test",
        "CH_HOST": "clickhouse",
        "CH_PORT": "8123",
        "CH_DATABASE": "matchpoint_analytics",
        "CH_USER": "publisher-test",
        "CH_PASSWORD": "publisher-password-test",
        "POSTGRES_USER": "dbt-test",
        "POSTGRES_PASSWORD": "dbt-password-test",
        "MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY": "1",
    }

    for key, value in values.items():
        monkeypatch.setenv(key, value)

    return values


def test_production_loader_isolation(production_loader_environment):
    env = module.build_downstream_child_environment(
        ["python", "gold_loader.py"]
    )

    assert env["MATCHPOINT_ENVIRONMENT"] == "production"
    assert env["PG_USER"] == "loader-test"
    assert env["PG_PASSWORD"] == "loader-password-test"
    assert env["CH_USER"] == "publisher-test"
    assert "POSTGRES_PASSWORD" not in env
    assert "MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY" not in env
    assert env["MATCHPOINT_PROCESS_TREE_ROOT"] == "1"


@pytest.mark.parametrize("key", [
    "PG_HOST", "PG_PORT", "PG_DATABASE",
    "PG_USER", "PG_PASSWORD",
    "CH_HOST", "CH_PORT", "CH_DATABASE",
    "CH_USER", "CH_PASSWORD",
])
def test_production_loader_rejects_missing_configuration(
    production_loader_environment, monkeypatch, key
):
    monkeypatch.delenv(key)

    with pytest.raises(module.ConfigurationError):
        module.build_downstream_child_environment(
            ["python", "gold_loader.py"]
        )


@pytest.mark.parametrize("key,value", [
    ("PG_USER", "dbt-test"),
    ("PG_PASSWORD", "dbt-password-test"),
])
def test_production_loader_rejects_shared_credentials(
    production_loader_environment, monkeypatch, key, value
):
    monkeypatch.setenv(key, value)

    with pytest.raises(module.ConfigurationError):
        module.build_downstream_child_environment(
            ["python", "gold_loader.py"]
        )


def test_legacy_loader_fallback(monkeypatch):
    monkeypatch.delenv("MATCHPOINT_ENVIRONMENT", raising=False)
    monkeypatch.delenv("PG_USER", raising=False)
    monkeypatch.delenv("PG_PASSWORD", raising=False)
    monkeypatch.setenv("POSTGRES_USER", "legacy-test")
    monkeypatch.setenv("POSTGRES_PASSWORD", "legacy-password-test")

    env = module.build_downstream_child_environment(
        ["python", "gold_loader.py"]
    )

    assert env["PG_USER"] == "legacy-test"
    assert env["PG_PASSWORD"] == "legacy-password-test"


def test_dbt_jit_environment(monkeypatch):
    monkeypatch.setenv("MATCHPOINT_DBT_JIT", "on")

    dbt = module.build_downstream_child_environment(
        ["python", "run_dbt.py"]
    )
    generic = module.build_downstream_child_environment(
        ["python", "-c", "pass"]
    )

    assert dbt["MATCHPOINT_DBT_JIT"] == "on"
    assert "MATCHPOINT_DBT_JIT" not in generic


def test_packaged_runtime_requires_manifest(
    packaged_runtime, monkeypatch
):
    root, _, manifest = packaged_runtime
    manifest.unlink()

    monkeypatch.setenv("MATCHPOINT_PACKAGED_RUNTIME", "1")

    def forbidden_git(*args, **kwargs):
        pytest.fail("Packaged runtime must not fall back to Git")

    monkeypatch.setattr(module.subprocess, "run", forbidden_git)

    with pytest.raises(module.ConfigurationError):
        module.verify_runtime_git_provenance(root, "a" * 40)


def test_packaged_runtime_verified_revision(
    packaged_runtime, monkeypatch
):
    root, _, _ = packaged_runtime
    monkeypatch.setenv("MATCHPOINT_PACKAGED_RUNTIME", "1")

    assert module.verify_runtime_git_provenance(
        root, "a" * 40
    ) == "a" * 40


def test_dbt_timeout_environment(monkeypatch):
    monkeypatch.setenv(
        "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS", "3600"
    )

    env = module.build_downstream_child_environment(
        ["python", "run_dbt.py"]
    )

    assert env["MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS"] == "3600"
