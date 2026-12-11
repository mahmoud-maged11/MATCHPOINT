import importlib.util
import csv
import ast
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "downstream_orchestration",
    ROOT / "airflow" / "dags" / "downstream_orchestration.py",
)
module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = module
SPEC.loader.exec_module(module)

ADAPTER_SPEC = importlib.util.spec_from_file_location(
    "matchpoint_downstream",
    ROOT / "airflow" / "dags" / "matchpoint_downstream.py",
)
adapter = importlib.util.module_from_spec(ADAPTER_SPEC)
sys.modules[ADAPTER_SPEC.name] = adapter
ADAPTER_SPEC.loader.exec_module(adapter)

@pytest.fixture(autouse=True)
def isolate_runtime_security_gate(monkeypatch):
    import downstream_security

    monkeypatch.setattr(
        downstream_security,
        "verify_runtime_identity",
        lambda *args, **kwargs: {},
    )



def make_identity(*, allow_partial=False):
    return module.validate_run_identity(
        module.RunIdentity(
            workflow_run_id="manual__2026-12-01T10:00:00+00:00",
            git_sha="a" * 40,
            bronze_run_ids=tuple(
                str(uuid4()) for _ in module.REQUIRED_COLLECTION_UNITS
            ),
            allow_partial=allow_partial,
        )
    )


class ReadinessConnection:
    def __init__(self, identity, *, status="completed", running=()):
        self.identity = identity
        self.status = status
        self.running = list(running)

    def execute(self, sql, params=None):
        self.sql = sql
        return self

    def fetchone(self):
        return ("matchpoint",)

    def fetchall(self):
        if "status = 'running'" in self.sql:
            return self.running
        return [
            {
                "run_id": run_id,
                "source_name": source_name,
                "collection_scope": collection_scope,
                "status": self.status,
                "finished_at": datetime(2026, 12, 1, 10, tzinfo=timezone.utc),
                "contract_version": self.identity.contract_version,
                "hash_version": self.identity.hash_version,
            }
            for run_id, (source_name, collection_scope) in zip(
                self.identity.bronze_run_ids,
                sorted(module.REQUIRED_COLLECTION_UNITS),
            )
        ]


def test_bronze_readiness_accepts_completed_run():
    identity = make_identity()

    result = module.verify_bronze_readiness(
        ReadinessConnection(identity),
        identity,
        "matchpoint",
    )

    assert result.statuses == ("completed",) * len(module.REQUIRED_COLLECTION_UNITS)
    assert set(result.source_names) == module.REQUIRED_SOURCE_NAMES
    assert result.degraded is False


def test_bronze_readiness_rejects_unfinished_collection():
    identity = make_identity()

    with pytest.raises(module.BronzeReadinessError, match="unfinished"):
        module.verify_bronze_readiness(
            ReadinessConnection(identity, running=[("run", "fixture")]),
            identity,
            "matchpoint",
        )


def test_partial_bronze_requires_explicit_authorization():
    identity = make_identity()

    with pytest.raises(module.BronzeReadinessError, match="Partial"):
        module.verify_bronze_readiness(
            ReadinessConnection(identity, status="partial"),
            identity,
            "matchpoint",
        )

    authorized = make_identity(allow_partial=True)
    result = module.verify_bronze_readiness(
        ReadinessConnection(authorized, status="partial"),
        authorized,
        "matchpoint",
    )
    assert result.degraded is True


def test_bronze_readiness_rejects_missing_required_source():
    identity = make_identity()
    connection = ReadinessConnection(identity)
    original = connection.identity
    connection.identity = module.RunIdentity(
        workflow_run_id=original.workflow_run_id,
        git_sha=original.git_sha,
        bronze_run_ids=original.bronze_run_ids[:-1],
        contract_version=original.contract_version,
        hash_version=original.hash_version,
    )

    with pytest.raises(module.BronzeReadinessError, match="every required source"):
        module.verify_bronze_readiness(connection, connection.identity, "matchpoint")


def test_bronze_readiness_requires_both_egyincs_scopes():
    identity = make_identity()
    connection = ReadinessConnection(identity)
    original_fetchall = connection.fetchall

    def missing_scope():
        rows = original_fetchall()
        for row in rows:
            if row["source_name"] == "egyincs" and row["collection_scope"] == "lp_course":
                row["collection_scope"] = "jobs"
                break
        return rows

    connection.fetchall = missing_scope
    with pytest.raises(module.BronzeReadinessError, match="collection unit"):
        module.verify_bronze_readiness(connection, identity, "matchpoint")


@pytest.mark.parametrize("status", ["failed", "aborted"])
def test_bronze_readiness_rejects_terminal_failure_states(status):
    identity = make_identity()

    with pytest.raises(module.BronzeReadinessError, match="not complete"):
        module.verify_bronze_readiness(
            ReadinessConnection(identity, status=status),
            identity,
            "matchpoint",
        )


def test_duplicate_bronze_run_ids_are_rejected():
    duplicate = str(uuid4())
    with pytest.raises(module.ConfigurationError, match="Duplicate Bronze"):
        module.validate_run_identity(
            module.RunIdentity(
                workflow_run_id="workflow",
                git_sha="a" * 40,
                bronze_run_ids=(
                    duplicate,
                    duplicate,
                    *(str(uuid4()) for _ in range(6)),
                ),
            )
        )


def test_unknown_git_sha_is_not_verified_provenance():
    with pytest.raises(module.ConfigurationError, match="Git commit identity"):
        module.validate_run_identity(
            module.RunIdentity(
                workflow_run_id="workflow",
                git_sha="unknown",
                bronze_run_ids=tuple(
                    str(uuid4()) for _ in module.REQUIRED_COLLECTION_UNITS
                ),
            )
        )


def test_git_sha_metadata_requires_independent_runtime_provenance(monkeypatch, tmp_path):
    monkeypatch.delenv('MATCHPOINT_PACKAGED_RUNTIME', raising=False)
    class GitResult:
        returncode = 0
        stdout = "b" * 40 + "\n"

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: GitResult())

    assert module.verify_runtime_git_provenance(tmp_path, "b" * 40) == "b" * 40
    with pytest.raises(module.ConfigurationError, match="does not match"):
        module.verify_runtime_git_provenance(tmp_path, "a" * 40)


@pytest.mark.parametrize("ready_for_dbt", [True, False, "true", None])
def test_adapter_requires_ready_handoff_and_rejects_coercion(ready_for_dbt):
    bronze_run_ids = [
        str(uuid4()) for _ in module.REQUIRED_COLLECTION_UNITS
    ]
    sources = {
        key: {
            "run_id": run_id,
            "source_name": source,
            "collection_scope": scope,
            "operation": "collection",
            "status": "completed",
            "persistence_status": "finalized",
            "contract_version": "3.0.0",
            "hash_version": 1,
        }
        for run_id, (source, scope), key in zip(
            bronze_run_ids,
            sorted(module.REQUIRED_COLLECTION_UNITS),
            sorted(module.REQUIRED_COLLECTION_UNIT_KEYS),
        )
    }
    conf = {
        "workflow_run_id": "upstream-logical-run",
        "handoff_schema_version": 2,
        "operational_contract_version": "matchpoint-operational-v4",
        "ready_for_dbt": ready_for_dbt,
        "load_strategy": "full",
        "all_sources_complete": True,
        "bronze_run_ids": bronze_run_ids,
        "sources": sources,
        "git_sha": "a" * 40,
        "contract_version": "3.0.0",
        "hash_version": 1,
        "allow_partial": False,
    }
    if ready_for_dbt is not True:
        with pytest.raises(module.ConfigurationError, match="must be ready for dbt"):
            adapter._identity_from_context(
                {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=conf)}
            )
        return

    identity = adapter._identity_from_context(
        {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=conf)}
    )

    assert identity.workflow_run_id == "upstream-logical-run"

    missing_contract = dict(conf)
    missing_contract.pop("operational_contract_version")
    with pytest.raises(module.ConfigurationError, match="Operational collection contract"):
        adapter._identity_from_context(
            {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=missing_contract)}
        )

    missing_schema = dict(conf)
    missing_schema.pop("handoff_schema_version")
    with pytest.raises(module.ConfigurationError, match="schema version"):
        adapter._identity_from_context(
            {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=missing_schema)}
        )

    incompatible_contract = dict(conf)
    incompatible_contract["operational_contract_version"] = "bayt-recovery-v1"
    with pytest.raises(module.ConfigurationError, match="Operational collection contract"):
        adapter._identity_from_context(
            {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=incompatible_contract)}
        )

    conf["allow_partial"] = "false"
    with pytest.raises(module.ConfigurationError, match="JSON boolean"):
        adapter._identity_from_context(
            {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=conf)}
        )


def test_adapter_rejects_non_finalized_handoff_unit():
    bronze_run_ids = [
        str(uuid4()) for _ in module.REQUIRED_COLLECTION_UNITS
    ]
    sources = {
        key: {
            "run_id": run_id,
            "source_name": source,
            "collection_scope": scope,
            "operation": "collection",
            "status": "completed",
            "persistence_status": "pending" if key == "egyincs.jobs" else "finalized",
            "contract_version": "3.0.0",
            "hash_version": 1,
        }
        for run_id, (source, scope), key in zip(
            bronze_run_ids,
            sorted(module.REQUIRED_COLLECTION_UNITS),
            sorted(module.REQUIRED_COLLECTION_UNIT_KEYS),
        )
    }
    conf = {
        "workflow_run_id": "upstream-logical-run",
        "handoff_schema_version": 2,
        "operational_contract_version": "matchpoint-operational-v4",
        "ready_for_dbt": True,
        "load_strategy": "full",
        "all_sources_complete": True,
        "bronze_run_ids": bronze_run_ids,
        "sources": sources,
        "git_sha": "a" * 40,
        "contract_version": "3.0.0",
        "hash_version": 1,
        "allow_partial": False,
    }
    with pytest.raises(module.ConfigurationError, match="not finalized"):
        adapter._identity_from_context(
            {"dag_run": SimpleNamespace(run_id="airflow-run-id", conf=conf)}
        )


def test_release_id_is_deterministic_and_safe():
    release_id = module.release_id_for("manual/unsafe run")

    assert release_id == module.release_id_for("manual/unsafe run")
    assert all(character.isalnum() or character in "_.-" for character in release_id)


def test_loader_command_does_not_include_runtime_secret():
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )
    command = module.build_loader_command(config, "release_abc")

    assert "release_abc" in command
    assert "password" not in " ".join(command).lower()


def test_loader_command_enforces_expected_release_or_first_publication():
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )

    current = module.build_loader_command(
        config,
        "release_new",
        expected_active_release="release_current",
        enforce_active_precondition=True,
    )
    first = module.build_loader_command(
        config,
        "release_first",
        expected_active_release=None,
        enforce_active_precondition=True,
    )

    assert current[-2:] == ["--expected-active-release", "release_current"]
    assert first[-1] == "--expect-no-active-release"


def test_operational_contract_matches_registry_and_builds_exact_evidence_command():
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )
    with (ROOT / "dbt" / "seeds" / "supported_sources.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        source_rows = list(csv.DictReader(stream))
    with (ROOT / "dbt" / "seeds" / "active_collection_units.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        unit_rows = list(csv.DictReader(stream))

    active_sources = {
        row["source_name"] for row in source_rows
        if row["is_active_collection"] == "true"
        and row["is_current_opportunity_eligible"] == "true"
    }
    active_units = {
        (row["source_name"], row["collection_scope"])
        for row in unit_rows
    }
    assert active_sources == module.REQUIRED_SOURCE_NAMES
    assert active_units == module.REQUIRED_COLLECTION_UNITS
    assert len(unit_rows) == 5
    assert {"bayt", "un_volunteers"}.isdisjoint(active_sources)
    assert {"bayt", "un_volunteers"}.issubset(
        {source for source, _ in module.HISTORICAL_RECOVERY_REQUIRED_UNITS}
    )
    from scrapers.storage.concurrency import SUPPORTED_SOURCES
    source_config_ast = ast.parse(
        (ROOT / "scrapers" / "source_config.py").read_text(encoding="utf-8")
    )
    source_config_keys = {
        key.value for node in source_config_ast.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "SOURCE_CONFIGS" for target in node.targets)
        and isinstance(node.value, ast.Dict)
        for key in node.value.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    assert source_config_keys == active_sources | {'forasna', 'itida'}
    from scrapers.source_config import SOURCE_CONFIGS
    assert SOURCE_CONFIGS['forasna'].enabled is False
    assert SOURCE_CONFIGS['itida'].enabled is False
    assert {name for name, config in SOURCE_CONFIGS.items() if config.enabled} == active_sources
    assert SUPPORTED_SOURCES == active_sources | {'itida'}
    scraper_main = ast.parse((ROOT / "scrapers" / "main.py").read_text(encoding="utf-8"))
    source_choices = {
        item.value for node in ast.walk(scraper_main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "add_argument"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "--source"
        for keyword in node.keywords
        if keyword.arg == "choices" and isinstance(keyword.value, ast.List)
        for item in keyword.value.elts
        if isinstance(item, ast.Constant) and isinstance(item.value, str)
    }
    assert source_choices == active_sources | {'itida'}

    run_ids = [str(uuid4()) for _ in range(5)]
    command = module.build_loader_command(
        config,
        "release_operational",
        expected_active_release="release_current",
        enforce_active_precondition=True,
        operational_contract_version=module.ACTIVE_OPERATIONAL_CONTRACT_VERSION,
        operational_run_ids=run_ids,
    )
    assert command.count("--operational-contract-version") == 1
    assert command.count("--operational-run-id") == 5
    assert command[-2:] == ["--operational-run-id", run_ids[-1]]
    assert "--historical-recovery-policy" not in command
    assert "--fresh-run-id" not in command

    with pytest.raises(module.ConfigurationError):
        module.build_loader_command(
            config,
            "release_unversioned",
            operational_run_ids=run_ids,
        )
    with pytest.raises(module.ConfigurationError):
        module.build_loader_command(
            config,
            "release_duplicate",
            operational_contract_version=module.ACTIVE_OPERATIONAL_CONTRACT_VERSION,
            operational_run_ids=[run_ids[0]] * 6,
        )


@pytest.mark.parametrize("reject_second_gate", [False, True])
@pytest.mark.parametrize("resume", [False, True])
def test_protected_lifecycle_keeps_loader_inside_protected_sequence(monkeypatch, reject_second_gate, resume):
    identity = make_identity()
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )
    events = []
    gate_connections = []

    class FakeManager:
        def __init__(self, factory, timeout):
            self.active = False

        def warehouse(self):
            class Context:
                def __enter__(inner):
                    self.active = True
                    events.append("lock_acquired")
                    return object()

                def __exit__(inner, exc_type, exc, traceback):
                    events.append("lock_released")
                    self.active = False

            return Context()

    class Protected:
        @staticmethod
        def verify_session(connection):
            events.append("session_verified")

        def execute_protected(self, manager, runner, *, publication_gate, after_stages):
            with manager.warehouse() as connection:
                publication_gate(connection)
                for stage in ("seed", "run", "test"):
                    runner(stage, connection)
                after_stages(connection)

    def command_runner(command, cwd):
        events.append(Path(command[1]).name if len(command) > 1 else "command")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def protected_command_runner(command, cwd, connection):
        assert events[0] == "lock_acquired"
        events.append(Path(command[1]).name if len(command) > 1 else "command")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    release_checks = []

    def release_checker(current):
        release_checks.append("checked")
        if resume and len(release_checks) == 1:
            return None
        return {
            "release_id": module.release_id_for(identity.workflow_run_id),
            "table_count": 20,
            "status": "published",
        }

    # Lifecycle sequencing tests isolate evidence validation.
    # The real validator is exercised independently below.
    def evidence_gate(config, identity, conf, connection):
        gate_connections.append(connection)
        events.append("evidence_gate")
        if reject_second_gate and len(gate_connections) == 2:
            raise module.BronzeReadinessError("second gate rejected")

    monkeypatch.setattr(
        module, "verify_operational_evidence", evidence_gate
    )

    monkeypatch.setattr(module, "ConcurrencyManager", FakeManager)
    monkeypatch.setattr(module, "_load_protected_executor", lambda repo: Protected())
    monkeypatch.setattr(
        module,
        "verify_bronze_readiness",
        lambda connection, current_identity, expected: None,
    )
    options = {
        "verify_existing_gold": lambda connection: events.append("existing_gold_verified"),
        "provision_recovery_serving": lambda connection, release: events.append("serving_provisioned"),
    } if resume else {}
    if reject_second_gate:
        with pytest.raises(module.BronzeReadinessError, match="second gate rejected"):
            module.execute_protected_lifecycle(
                config,
                identity,
                lambda: object(),
                command_runner=command_runner,
                protected_command_runner=protected_command_runner,
                release_checker=release_checker,
                operational_handoff={"sources": {}},
                **options,
            )
        assert events[0] == "lock_acquired"
        assert events[-1] == "lock_released"
        assert events.count("run_dbt.py") == (0 if resume else 3)
        assert "gold_loader.py" not in events
        assert len(release_checks) == 1
        assert len(gate_connections) == 2
        assert gate_connections[0] is gate_connections[1]
        return

    result = module.execute_protected_lifecycle(
        config,
        identity,
        lambda: object(),
        command_runner=command_runner,
        protected_command_runner=protected_command_runner,
        release_checker=release_checker,
        operational_handoff={"sources": {}},
        **options,
    )

    assert result.dbt_stages == (() if resume else ("seed", "run", "test"))
    if resume:
        assert "run_dbt.py" not in events
        assert events.index("existing_gold_verified") < events.index("gold_loader.py") < events.index("serving_provisioned")
    assert events[0] == "lock_acquired"
    assert events[-1] == "lock_released"
    assert events.index("gold_loader.py") < events.index("lock_released")
    assert len(release_checks) == 2
    assert len(gate_connections) == 2
    assert gate_connections[0] is gate_connections[1]


def test_backend_response_requires_success_and_data(monkeypatch):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())

    assert module.verify_backend_analytical_consumption(
        "http://backend.local",
        routes=("/api/v1/insights/overview",),
    ) == ("/api/v1/insights/overview",)


def test_backend_acceptance_checks_the_intended_active_release(monkeypatch):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())
    states = iter([
        {"release_id": "release_expected"},
        {"release_id": "release_expected"},
    ])

    assert module.verify_backend_analytical_consumption(
        "http://backend.local",
        routes=("/api/v1/insights/overview",),
        expected_release_id="release_expected",
        release_checker=lambda: next(states),
        backend_release_evidence=lambda route: "release_expected",
    ) == ("/api/v1/insights/overview",)


def test_backend_default_acceptance_covers_all_eleven_routes_with_response_evidence(monkeypatch):
    class Response:
        status = 200
        headers = {module.BACKEND_RELEASE_EVIDENCE_HEADER: "release_expected"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())
    states = iter(
        {"release_id": "release_expected"}
        for _ in range(len(module.DEFAULT_BACKEND_ROUTES) * 2)
    )

    assert module.verify_backend_analytical_consumption(
        "http://backend.local",
        expected_release_id="release_expected",
        release_checker=lambda: next(states),
    ) == module.DEFAULT_BACKEND_ROUTES
    assert len(module.DEFAULT_BACKEND_ROUTES) == 11


def test_backend_acceptance_rejects_a_newer_release_during_consumption(monkeypatch):
    class Response:
        status = 200
        headers = {module.BACKEND_RELEASE_EVIDENCE_HEADER: "release_expected"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())
    states = iter([
        {"release_id": "release_expected"},
        {"release_id": "release_newer"},
    ])

    with pytest.raises(module.OrchestrationError, match="changed"):
        module.verify_backend_analytical_consumption(
            "http://backend.local",
            routes=("/api/v1/insights/overview",),
            expected_release_id="release_expected",
            release_checker=lambda: next(states),
        )


class HeaderValues:
    def __init__(self, values):
        self._values = values

    def get_all(self, name):
        del name
        return list(self._values)


@pytest.mark.parametrize(
    ("case", "headers"),
    [
        ("missing", HeaderValues([])),
        ("duplicate", HeaderValues(["release_expected", "release_expected"])),
        ("malformed", HeaderValues(["release!expected"])),
        ("mismatched", HeaderValues(["release_other"])),
        ("ambiguous", HeaderValues(["release_expected,release_other"])),
    ],
)
def test_backend_release_acceptance_rejects_invalid_response_evidence(
    monkeypatch, case, headers
):
    class Response:
        status = 200

        def __init__(self):
            self.headers = headers

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())
    with pytest.raises(module.OrchestrationError, match="release"):
        module.verify_backend_analytical_consumption(
            "http://backend.local",
            routes=("/api/v1/insights/overview",),
            expected_release_id="release_expected",
            release_checker=lambda: {"release_id": "release_expected"},
        )


def test_each_default_analytical_route_requires_release_evidence(monkeypatch):
    class Response:
        status = 200
        headers = HeaderValues([])

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"success": True, "data": {"value": 1}}).encode()

    monkeypatch.setattr(module.urllib.request, "urlopen", lambda request, timeout: Response())
    for route in module.DEFAULT_BACKEND_ROUTES:
        with pytest.raises(module.OrchestrationError, match="release"):
            module.verify_backend_analytical_consumption(
                "http://backend.local",
                routes=(route,),
                expected_release_id="release_expected",
                release_checker=lambda: {"release_id": "release_expected"},
            )


def test_backend_url_rejects_embedded_credentials():
    with pytest.raises(module.ConfigurationError, match="base URL"):
        module.verify_backend_analytical_consumption(('http://' + 'fixture_user' + ":" + 'fixture_password' + "@" + 'example.invalid'))


def test_monitored_loader_terminates_when_lock_session_is_lost(monkeypatch):
    class FakeProcess:
        returncode = None

        def __init__(self):
            self.terminated = False
            self.waited = False

        def poll(self):
            return None if not self.terminated else 143

        def communicate(self):
            return "", ""

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            self.waited = True
            return self.returncode

        def kill(self):
            self.terminated = True

    process = FakeProcess()
    monkeypatch.setattr(module.subprocess, "Popen", lambda *args, **kwargs: process)

    def lost_connection(connection):
        raise module.LockConnectionLostError("Lock connection is unavailable")

    with pytest.raises(module.LockConnectionLostError):
        module.run_monitored_command(
            ["loader", "gold_loader.py"],
            ROOT,
            object(),
            lost_connection,
            poll_interval_seconds=0,
        )

    assert process.terminated is True
    assert process.waited is True


@pytest.mark.parametrize("cancelled", [True, False])
def test_owned_subprocess_is_cleaned_up_on_cancellation_or_timeout(monkeypatch, cancelled):
    class FakeProcess:
        returncode = None

        def __init__(self):
            self.terminated = False
            self.waited = False

        def poll(self):
            return None if not self.terminated else 143

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            self.waited = True
            return self.returncode

        def kill(self):
            self.terminated = True

    process = FakeProcess()
    monkeypatch.setattr(module.subprocess, "Popen", lambda *args, **kwargs: process)
    cancel_event = module.threading.Event()
    if cancelled:
        cancel_event.set()

    error = module.CommandCancelledError if cancelled else module.CommandTimeoutError
    with pytest.raises(error):
        module.run_command(
            ["owned", "command"],
            ROOT,
            timeout_seconds=0.000001 if not cancelled else 1,
            cancel_event=cancel_event,
        )

    assert process.terminated is True
    assert process.waited is True


def test_uncertain_publication_reconciles_expected_release_without_retry():
    config = object()
    checks = []

    result = module.reconcile_uncertain_publication(
        config,
        "release_expected",
        lambda current: checks.append(current) or {
            "release_id": "release_expected",
            "table_count": 20,
            "status": "published",
        },
        RuntimeError("loader termination"),
    )

    assert result["release_id"] == "release_expected"
    assert checks == [config]


def test_uncertain_publication_never_overwrites_newer_active_release():
    with pytest.raises(module.PublicationOutcomeUncertain, match="no retry"):
        module.reconcile_uncertain_publication(
            object(),
            "release_expected",
            lambda current: {
                "release_id": "release_newer",
                "table_count": 20,
                "status": "published",
            },
            RuntimeError("loader termination"),
        )


def test_active_release_requires_matching_serving_marker(monkeypatch):
    config = SimpleNamespace(
        clickhouse_host="isolated-clickhouse",
        clickhouse_port=8123,
        clickhouse_database="acceptance",
    )
    bodies = iter((b"release_a\t20\tpublished", b"release_a"))

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def read(self): return next(bodies)

    monkeypatch.delenv("CH_USER", raising=False)
    monkeypatch.delenv("CH_PASSWORD", raising=False)
    monkeypatch.setattr(module.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())

    result = module.verify_active_release(config, allow_missing=False)

    assert result["release_id"] == "release_a"
    assert result["serving_release_id"] == "release_a"


def test_active_release_rejects_stale_serving_marker(monkeypatch):
    config = SimpleNamespace(
        clickhouse_host="isolated-clickhouse",
        clickhouse_port=8123,
        clickhouse_database="acceptance",
    )
    bodies = iter((b"release_b\t20\tpublished", b"release_a"))

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def read(self): return next(bodies)

    monkeypatch.delenv("CH_USER", raising=False)
    monkeypatch.delenv("CH_PASSWORD", raising=False)
    monkeypatch.setattr(module.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())

    with pytest.raises(
        module.OrchestrationError,
        match="serving release does not match active release",
    ):
        module.verify_active_release(config, allow_missing=False)


def test_serving_release_guard_fails_closed_for_missing_or_stale_marker():
    assert module.verify_serving_release("release_a", "release_a") is None
    for marker in ("", "release_old"):
        with pytest.raises(
            module.OrchestrationError,
            match="serving release does not match active release",
        ):
            module.verify_serving_release("release_a", marker)


@pytest.mark.parametrize(
    "failure",
    [
        module.LockConnectionLostError,
        module.CommandTimeoutError,
        module.CommandCancelledError,
    ],
)
def test_lifecycle_reconciles_uncertain_loader_failures_without_retry(
    monkeypatch,
    failure,
):
    identity = make_identity()
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )
    calls = []
    release_states = [
        {
            "release_id": "release_current",
            "table_count": 20,
            "status": "published",
        },
        {
            "release_id": "release_newer",
            "table_count": 20,
            "status": "published",
        },
    ]
    release_checks = []
    loader_calls = []
    lock_losses = []

    class FakeManager:
        def __init__(self, factory, timeout):
            pass

        def warehouse(self):
            class Context:
                def __enter__(inner):
                    return object()

                def __exit__(inner, exc_type, exc, traceback):
                    return False

            return Context()

    class Protected:
        @staticmethod
        def verify_session(connection):
            pass

        def execute_protected(self, manager, runner, *, publication_gate, after_stages):
            with manager.warehouse() as connection:
                publication_gate(connection)
                for stage in ("seed", "run", "test"):
                    runner(stage, connection)
                after_stages(connection)

    # Lifecycle sequencing tests isolate evidence validation.
    # The real validator is exercised independently below.
    monkeypatch.setattr(
        module, "verify_operational_evidence", lambda *args: None
    )

    monkeypatch.setattr(module, "ConcurrencyManager", FakeManager)
    monkeypatch.setattr(module, "_load_protected_executor", lambda repo: Protected())
    monkeypatch.setattr(
        module,
        "verify_bronze_readiness",
        lambda connection, current_identity, expected: None,
    )

    def loader_runner(command, cwd, connection):
        calls.append("loader")
        loader_calls.append(command)
        lock_losses.append(connection)
        raise failure("Owned loader terminated")

    def release_checker(config):
        calls.append("release_check")
        release_checks.append(release_states[len(release_checks)])
        return release_checks[-1]

    with pytest.raises(module.PublicationOutcomeUncertain):
        module.execute_protected_lifecycle(
            config,
            identity,
            lambda: object(),
            command_runner=lambda command, cwd: SimpleNamespace(
                returncode=0,
                stdout="",
                stderr="",
            ),
            protected_command_runner=loader_runner,
            release_checker=release_checker,
            operational_handoff={"sources": {}},
        )

    assert calls == ["release_check", "loader", "release_check"]
    assert [state["release_id"] for state in release_checks] == [
        "release_current",
        "release_newer",
    ]
    assert len(loader_calls) == 1
    assert len(lock_losses) == 1
    assert all("rollback" not in part for part in loader_calls[0])
    assert release_checks[-1]["release_id"] == "release_newer"

@pytest.mark.parametrize(
    "scenario",
    [
        "historical_success",
        "missing_readiness",
        "non_degraded_readiness",
        "pre_loader_revalidation_failure",
        "pre_loader_lock_loss",
        "missing_pre_loader_readiness",
        "normal_success",
    ],
)
def test_historical_lifecycle_coverage_contract(monkeypatch, scenario):
    from dataclasses import replace

    identity = make_identity()
    historical = scenario != "normal_success"
    policy = "bayt-20261128-recovery-v1" if historical else None


    from uuid import UUID

    historical_partial_id = UUID(
        "cfa6466c-cb12-4b62-bbcd-3a59b38bcb1f"
    )

    fresh_ids = tuple(
        UUID(int=index)
        for index in range(1, 9)
    )

    if historical:
        identity = replace(
            identity,
            historical_recovery_policy=policy,
            bronze_run_ids=(
                *fresh_ids,
                historical_partial_id,
            ),
        )
    else:
        identity = replace(
            identity,
            historical_recovery_policy=policy,
        )

    events = []
    connection = object()
    lock_state = {"active": False}
    readiness_calls = []
    loader_calls = []

    readiness = module.BronzeReadiness(
        workflow_run_id=identity.workflow_run_id,
        bronze_run_ids=identity.bronze_run_ids,
        source_names=("bayt",),
        statuses=("partial" if historical else "completed",),
        degraded=historical,
    )

    class FakeManager:
        def __init__(self, factory, timeout):
            pass

    class Protected:
        @staticmethod
        def verify_session(current):
            assert current is connection
            assert lock_state["active"]
            events.append("verify_session")

            if scenario == "pre_loader_lock_loss":
                raise module.LockConnectionLostError(
                    "Synthetic lock loss"
                )

        def execute_protected(
            self, manager, runner, *,
            publication_gate, after_stages
        ):
            lock_state["active"] = True
            events.append("lock_acquired")

            try:
                publication_gate(connection)

                for stage in ("seed", "run", "test"):
                    runner(stage, connection)

                after_stages(connection)
            finally:
                lock_state["active"] = False
                events.append("lock_released")

    def verify_readiness(current, current_identity, database):
        assert current is connection
        assert lock_state["active"]
        assert current_identity == identity

        readiness_calls.append(current)
        events.append("readiness")

        if scenario == "missing_readiness":
            return None

        if scenario == "non_degraded_readiness":
            return replace(readiness, degraded=False)

        if len(readiness_calls) == 2:
            if scenario == "pre_loader_revalidation_failure":
                raise module.BronzeReadinessError(
                    "Synthetic readiness failure"
                )

            if scenario == "missing_pre_loader_readiness":
                return None

        return readiness

    def command_runner(command, cwd):
        assert lock_state["active"]
        events.append("dbt")

        return SimpleNamespace(
            returncode=0, stdout="", stderr=""
        )

    def loader_runner(command, cwd, current):
        assert current is connection
        assert lock_state["active"]

        loader_calls.append(command)
        events.append("loader")

        return SimpleNamespace(
            returncode=0, stdout="", stderr=""
        )

    def release_checker(config):
        return {
            "release_id": (
                module.release_id_for(identity.workflow_run_id)
                if loader_calls else "previous_release"
            )
        }

    config = SimpleNamespace(
        repo_root=ROOT,
        expected_database="synthetic_test_database",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        loader_batch_size=5000,
        lock_timeout_seconds=10,
        subprocess_timeout_seconds=10,
    )

    monkeypatch.setattr(
        module, "validate_environment", lambda current: current
    )
    monkeypatch.setattr(
        module, "validate_run_identity", lambda current: current
    )
    monkeypatch.setattr(
        module, "ConcurrencyManager", FakeManager
    )
    monkeypatch.setattr(
        module, "_load_protected_executor",
        lambda repo: Protected()
    )
    monkeypatch.setattr(
        module, "verify_bronze_readiness", verify_readiness
    )
    monkeypatch.setattr(
        module, "build_dbt_command",
        lambda config, stage: ["synthetic-dbt", stage]
    )
    # Lifecycle sequencing tests isolate evidence validation.
    # The real validator is exercised independently below.
    monkeypatch.setattr(
        module, "verify_operational_evidence", lambda *args: None
    )

    def execute():
        return module.execute_protected_lifecycle(
            config,
            identity,
            lambda: connection,
            command_runner=command_runner,
            protected_command_runner=loader_runner,
            release_checker=release_checker,
            operational_handoff={"sources": {}},
        )

    if scenario in ("historical_success", "normal_success"):
        result = execute()

        assert result.bronze_readiness == readiness
        assert result.historical_recovery_policy == policy
        assert result.dbt_stages == ("seed", "run", "test")
        assert len(loader_calls) == 1

        command = loader_calls[0]

        forwarded_ids = [
            command[index + 1]
            for index, value in enumerate(command)
            if value == "--fresh-run-id"
        ]

        if historical:
            assert len(forwarded_ids) == 8
            assert len(set(forwarded_ids)) == 8

            assert set(forwarded_ids) == {
                str(value) for value in fresh_ids
            }

            assert str(historical_partial_id) not in forwarded_ids

            assert command.count(
                "--historical-recovery-policy"
            ) == 1

            policy_index = command.index(
                "--historical-recovery-policy"
            )

            assert command[policy_index + 1] == policy

        else:
            assert not forwarded_ids
            assert "--historical-recovery-policy" not in command
        assert len(readiness_calls) == 2
        assert events.index("loader") < events.index("lock_released")

        if historical:
            assert events == [
                "lock_acquired",
                "readiness",
                "dbt",
                "dbt",
                "dbt",
                "verify_session",
                "readiness",
                "loader",
                "verify_session",
                "lock_released",
            ]

    else:
        expected_error = (
            module.LockConnectionLostError
            if scenario == "pre_loader_lock_loss"
            else module.BronzeReadinessError
        )

        with pytest.raises(expected_error):
            execute()

        assert not loader_calls

        if scenario in (
            "missing_readiness",
            "non_degraded_readiness",
        ):
            assert events.count("dbt") == 0
            assert len(readiness_calls) == 1
        else:
            assert events.count("dbt") == 3
            assert len(readiness_calls) == (
                1 if scenario == "pre_loader_lock_loss" else 2
            )

    assert events[-1] == "lock_released"
    assert not lock_state["active"]


@pytest.mark.parametrize("blocked", ["transformation", "loader", None])
def test_security_gate_blocks_protected_execution(monkeypatch, blocked):
    identity = make_identity()
    config = module.EnvironmentConfig(
        repo_root=ROOT,
        dbt_python=Path(sys.executable),
        dbt_runner=ROOT / "dbt" / "run_dbt.py",
        dbt_profiles=ROOT / "dbt",
        dbt_target="dev",
        expected_database="matchpoint",
        loader_python=Path(sys.executable),
        loader_script=ROOT / "clickhouse_loader" / "gold_loader.py",
        clickhouse_host="localhost",
        clickhouse_port=8123,
        clickhouse_database="analytics",
        require_runtime_secrets=False,
    )
    events = []

    class FakeManager:
        def __init__(self, factory, timeout):
            self.active = False

        def warehouse(self):
            class Context:
                def __enter__(inner):
                    self.active = True
                    events.append("lock_acquired")
                    return object()

                def __exit__(inner, exc_type, exc, traceback):
                    events.append("lock_released")
                    self.active = False

            return Context()

    class Protected:
        @staticmethod
        def verify_session(connection):
            events.append("session_verified")

        def execute_protected(self, manager, runner, *, publication_gate, after_stages):
            with manager.warehouse() as connection:
                publication_gate(connection)
                for stage in ("seed", "run", "test"):
                    runner(stage, connection)
                after_stages(connection)

    def command_runner(command, cwd):
        events.append(Path(command[1]).name if len(command) > 1 else "command")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def protected_command_runner(command, cwd, connection):
        assert events[0] == "lock_acquired"
        events.append(Path(command[1]).name if len(command) > 1 else "command")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    release_checks = []

    def release_checker(current):
        release_checks.append("checked")
        return {
            "release_id": module.release_id_for(identity.workflow_run_id),
            "table_count": 20,
            "status": "published",
        }

    # Lifecycle sequencing tests isolate evidence validation.
    # The real validator is exercised independently below.
    monkeypatch.setattr(
        module, "verify_operational_evidence", lambda *args: None
    )

    monkeypatch.setattr(module, "ConcurrencyManager", FakeManager)
    monkeypatch.setattr(module, "_load_protected_executor", lambda repo: Protected())
    monkeypatch.setattr(
        module,
        "verify_bronze_readiness",
        lambda connection, current_identity, expected: None,
    )
    import downstream_security

    monkeypatch.setenv("MATCHPOINT_ENVIRONMENT", "production")

    # Isolated test-only credentials. The security verifier is mocked
    # below, so no database connection uses these values.
    from dataclasses import replace

    config = replace(config, require_runtime_secrets=True)
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only-not-a-secret")
    monkeypatch.setenv("CH_PASSWORD", "test-only-not-a-secret")

    monkeypatch.setattr(
        module,
        "build_downstream_child_environment",
        lambda command: {},
    )

    def security_gate(environment, database, purpose, **kwargs):
        events.append("security_" + purpose)
        if purpose == blocked:
            raise downstream_security.DownstreamSecurityError(
                "TEST_SECURITY_DENIAL"
            )

    monkeypatch.setattr(
        downstream_security,
        "verify_runtime_identity",
        security_gate,
    )

    def execute():
        return module.execute_protected_lifecycle(
            config,
            identity,
            lambda: object(),
            command_runner=command_runner,
            protected_command_runner=protected_command_runner,
            release_checker=release_checker,
            operational_handoff={"sources": {}},
        )

    if blocked is not None:
        with pytest.raises(
            downstream_security.DownstreamSecurityError,
            match="TEST_SECURITY_DENIAL",
        ):
            execute()

        assert "gold_loader.py" not in events
        assert len(release_checks) == 1

        if blocked == "transformation":
            assert "run_dbt.py" not in events
        else:
            assert events.count("run_dbt.py") == 3
    else:
        result = execute()
        assert result.dbt_stages == ("seed", "run", "test")
        assert events.count("security_transformation") == 3
        assert events.index("security_loader") < events.index("gold_loader.py")

    assert events[-1] == "lock_released"


@pytest.mark.parametrize("schema", [None, "gold", "public", ""])
def test_production_loader_receives_only_approved_gold_schema(monkeypatch, schema):
    monkeypatch.setenv("MATCHPOINT_ENVIRONMENT", "production")
    for prefix in ("PG", "CH"):
        for field in ("HOST", "PORT", "DATABASE", "USER", "PASSWORD"):
            monkeypatch.setenv(f"{prefix}_{field}", f"synthetic-{prefix}-{field}")
    monkeypatch.delenv("PG_GOLD_SCHEMA", raising=False)
    if schema is not None:
        monkeypatch.setenv("PG_GOLD_SCHEMA", schema)
    command = ["python", "clickhouse_loader/gold_loader.py"]
    if schema not in (None, "gold"):
        with pytest.raises(module.ConfigurationError, match="requires the Gold schema"):
            module.build_downstream_child_environment(command)
    else:
        assert module.build_downstream_child_environment(command)["PG_GOLD_SCHEMA"] == "gold"


def test_dbt_child_production_environment_propagation():
    import os
    from unittest.mock import patch
    from downstream_orchestration import build_downstream_child_environment

    with patch.dict(os.environ, {
        "MATCHPOINT_ENVIRONMENT": " Production ",
        "PG_PASSWORD": "loader-test-placeholder",
        "CH_PASSWORD": "clickhouse-test-placeholder",
        "POSTGRES_PASSWORD": "dbt-test-placeholder",
    }, clear=True):
        result = build_downstream_child_environment(
            ["python", "dbt/run_dbt.py", "run"]
        )

        assert result["MATCHPOINT_ENVIRONMENT"] == "production"
        assert result["POSTGRES_PASSWORD"] == "dbt-test-placeholder"
        assert "PG_PASSWORD" not in result
        assert "CH_PASSWORD" not in result


@pytest.mark.parametrize("scenario", [
    "valid", "expired", "future", "partial", "incremental",
    "swapped_units", "missing_run", "wrong_contract", "wrong_hash",
])
def test_real_operational_evidence_validator(scenario):
    from datetime import datetime, timedelta, timezone

    identity = make_identity()
    now = datetime.now(timezone.utc)
    units = sorted(module.REQUIRED_COLLECTION_UNITS)
    sources = {}
    rows = []

    for rid, (source, scope) in zip(identity.bronze_run_ids, units):
        sources[source + "." + scope] = {
            "run_id": rid,
            "source_name": source,
            "collection_scope": scope,
        }
        rows.append([
            rid, source, scope, "completed",
            now - timedelta(minutes=5), now,
            identity.contract_version, identity.hash_version, "full",
        ])

    if scenario == "expired":
        rows[0][4] = now - timedelta(hours=73)
    elif scenario == "future":
        rows[0][5] = now + timedelta(hours=1)
    elif scenario == "partial":
        rows[0][3] = "partial"
    elif scenario == "incremental":
        rows[0][8] = "incremental"
    elif scenario == "swapped_units":
        rows[0][1:3], rows[1][1:3] = rows[1][1:3], rows[0][1:3]
    elif scenario == "missing_run":
        rows.pop()
    elif scenario == "wrong_contract":
        rows[0][6] = "invalid"
    elif scenario == "wrong_hash":
        rows[0][7] = 999

    class Connection:
        def execute(self, sql, params=None):
            return self

        def fetchone(self):
            return ("matchpoint",)

        def fetchall(self):
            return rows

    config = SimpleNamespace(expected_database="matchpoint")
    conf = {"sources": sources}

    if scenario == "valid":
        module.verify_operational_evidence(
            config, identity, conf, Connection()
        )
    else:
        with pytest.raises(module.ConfigurationError):
            module.verify_operational_evidence(
                config, identity, conf, Connection()
            )
