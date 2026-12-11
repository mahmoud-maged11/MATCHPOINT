import json
from types import SimpleNamespace

import pytest

from scrapers import main
from scrapers.storage import bronze


def test_airflow_invocation_arguments_are_accepted(monkeypatch, capsys):
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", "00000000-0000-0000-0000-000000000099")
    monkeypatch.setattr(main, "WuzzufAPIScraper", lambda **kw: SimpleNamespace(run=lambda **kwargs: []))
    monkeypatch.setattr(bronze, "persist_collection", lambda *a, **kw: {
        "run_id": kw["run_id"], "source_name": kw["source"], "collection_scope": kw["scope"],
        "status": kw["status"], "contract_version": "3.0.0", "hash_version": 1,
        "load_strategy": kw["strategy"], "accepted": 0, "rejected": 0, "persistence_status": "finalized",
    })
    main.main(["--source", "wuzzuf", "--mode", "api", "--storage", "postgres",
               "--load-strategy", "full"])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "partial"
    assert result["stop_reason"] == "requested_limit"
    assert result["persistence_status"] == "finalized"
    assert result["source_name"] == "wuzzuf"


def test_proven_exhaustion_is_completed(monkeypatch, capsys):
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", "00000000-0000-0000-0000-000000000099")
    scraper = SimpleNamespace(run=lambda **kwargs: [], stop_reason="source_exhausted", invalid_records=[])
    monkeypatch.setattr(main, "WuzzufAPIScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", lambda *a, **kw: {
        "run_id": kw["run_id"], "status": kw["status"], "accepted": 0,
        "persistence_status": "finalized",
    })
    main.main(["--source", "wuzzuf", "--storage", "postgres", "--load-strategy", "full"])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "completed"
    assert result["stop_reason"] == "source_exhausted"


@pytest.mark.parametrize("source", ["bayt", "un_volunteers", "amideast"])
def test_retired_sources_rejected(source):
    with pytest.raises(SystemExit):
        main.main(["--source", source, "--storage", "postgres"])




@pytest.mark.parametrize("status", ["completed", "partial"])
def test_bronze_writer_rolls_back_and_returns_contract_evidence(monkeypatch, status):
    calls = []

    class Cursor:
        def __init__(self): self.cursor_number = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params): calls.append(query)
        def fetchone(self):
            self.cursor_number += 1
            if self.cursor_number == 1: return ("running", "wuzzuf", "default", "api", {"load_strategy": "full"})
            if self.cursor_number == 2: return (0, 0, 0)
            if self.cursor_number == 3: return (0,)
            return None

    class Connection:
        def __init__(self): self.commits = 0; self.rollbacks = 0
        def __enter__(self): return self
        def __exit__(self, *args): self.commits += 1
        def cursor(self): return Cursor()
        def rollback(self): self.rollbacks += 1
        def close(self): pass

    conn = Connection()
    monkeypatch.setattr(bronze, "connect", lambda: conn)
    result = bronze.persist_collection([], source="wuzzuf", scope="default", mode="api", strategy="full",
                                       status=status, run_id="00000000-0000-0000-0000-000000000001")
    assert result["status"] == status
    assert result["contract_version"] == "3.0.0"
    assert result["hash_version"] == 1
    assert result["persistence_status"] == "finalized"
    assert len(calls) == 4


def test_bronze_writer_rejects_retired_source_before_connect(monkeypatch):
    monkeypatch.setattr(bronze, "connect", lambda: pytest.fail("database connection should not be opened"))
    with pytest.raises(ValueError):
        bronze.persist_collection([], source="bayt", scope="default", mode="html", strategy="full")


def test_bronze_writer_finalizes_one_isolated_rejection_with_durable_policy_evidence(monkeypatch):
    from scrapers.utils.invalid_records import InvalidRecord
    calls = []
    class Cursor:
        def __init__(self): self.read_number = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params=None): calls.append((query, params))
        def fetchone(self):
            self.read_number += 1
            if self.read_number == 1:
                return ("running", "egyincs", "jobs", "api", {"load_strategy": "full"})
            if self.read_number == 2: return (0, 0, 0)
            if self.read_number == 3: return (1,)
            return None
    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
        def rollback(self): pytest.fail("valid isolated evidence should commit")
        def close(self): pass
    monkeypatch.setattr(bronze, "connect", Connection)
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    run_id = "00000000-0000-0000-0000-000000000099"
    rejection = InvalidRecord(run_id=run_id, source_name="egyincs",
        raw_payload={"id": 7, "endpoint": "jobs", "rejection_reason": "opportunity_type"},
        error_type="ValueError", error_message="Invalid Egyincs record")
    evidence = {"policy": "egyincs-isolated-opportunity-type-v1", "stop_reason": "source_exhausted",
        "source_fetched": 1000, "source_accepted": 0, "source_invalid": 1,
        "duplicates": 0, "unpublished": 999}
    result = bronze.persist_collection([], source="egyincs", scope="jobs", mode="api", strategy="full",
        status="completed", run_id=run_id, invalid_records=[rejection], completion_evidence=evidence)
    assert result["status"] == "completed"
    assert result["accepted"] == 0 and result["rejected"] == 1
    assert result["counters"] == {"received": 1, "accepted": 0, "rejected": 1}
    update = next(params for query, params in calls if "metadata=COALESCE" in query)
    assert update[-2].adapted["rejection_acceptance"] == evidence


def test_bronze_writer_rejection_counter_mismatch_rolls_back(monkeypatch):
    from scrapers.utils.invalid_records import InvalidRecord
    class Cursor:
        def __init__(self): self.read_number = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params=None): pass
        def fetchone(self):
            self.read_number += 1
            if self.read_number == 1: return ("running", "egyincs", "jobs", "api", {"load_strategy": "full"})
            if self.read_number == 2: return (0, 0, 0)
            if self.read_number == 3: return (0,)
            return None
    class Connection:
        rolled_back = False
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
        def rollback(self): self.rolled_back = True
        def close(self): pass
    conn = Connection()
    monkeypatch.setattr(bronze, "connect", lambda: conn)
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    run_id = "00000000-0000-0000-0000-000000000099"
    rejection = InvalidRecord(run_id=run_id, source_name="egyincs",
        raw_payload={"id": 7, "endpoint": "jobs", "rejection_reason": "opportunity_type"},
        error_type="ValueError", error_message="Invalid Egyincs record")
    evidence = {"policy": "egyincs-isolated-opportunity-type-v1", "stop_reason": "source_exhausted",
        "source_fetched": 1000, "source_accepted": 0, "source_invalid": 1,
        "duplicates": 0, "unpublished": 999}
    with pytest.raises(ValueError, match="counters do not reconcile"):
        bronze.persist_collection([], source="egyincs", scope="jobs", mode="api", strategy="full",
            status="completed", run_id=run_id, invalid_records=[rejection], completion_evidence=evidence)
    assert conn.rolled_back


def test_cli_forwards_rejections_with_authoritative_run_id(monkeypatch, capsys):
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    from scrapers.utils.invalid_records import InvalidRecord

    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)

    record = InvalidRecord(
        run_id=run_id,
        source_name="wuzzuf",
        raw_payload={"api_id": "123"},
        error_type="ValidationError",
        error_message="Synthetic invalid record",
    )

    def run(**kwargs):
        assert kwargs["run_id"] == run_id
        return []

    scraper = SimpleNamespace(
        run=run,
        stop_reason="source_exhausted",
        invalid_records=[record],
    )

    def persist(opportunities, **kwargs):
        assert kwargs["run_id"] == run_id
        assert kwargs["invalid_records"] == [record]
        assert kwargs["status"] == "partial"
        return {
            "run_id": run_id,
            "status": "partial",
            "accepted": 0,
            "rejected": 1,
            "persistence_status": "finalized",
        }

    monkeypatch.setattr(main, "WuzzufAPIScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", persist)

    assert main.main([
        "--source", "wuzzuf", "--storage", "postgres"
    ]) == []

    result = json.loads(capsys.readouterr().out)
    assert result["rejected"] == 1
    assert result["stop_reason"] == "parsing_error"


def test_only_exhausted_full_jobs_run_can_complete_with_authorized_rejection(monkeypatch, capsys):
    from scrapers.utils.invalid_records import InvalidRecord

    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    record = InvalidRecord(run_id=run_id, source_name="egyincs",
        raw_payload={"id": 7, "endpoint": "jobs", "rejection_reason": "opportunity_type"},
        error_type="ValueError", error_message="Invalid Egyincs record")
    accepted_item = object()
    scraper = SimpleNamespace(
        run=lambda **kw: [accepted_item], stop_reason="source_exhausted", invalid_records=[record],
        stats={"fetched": 8247, "accepted": 8245, "invalid": 1, "duplicates": 1,
               "unpublished": 0, "pages": 20, "company_enrichment_deferred": 0},
        rejection_policy_satisfied=lambda: True,
    )
    def persist(opportunities, **kw):
        assert kw["status"] == "completed"
        assert kw["completion_evidence"]["policy"] == "egyincs-isolated-opportunity-type-v1"
        assert kw["completion_evidence"]["stop_reason"] == "source_exhausted"
        return {"run_id": run_id, "status": "completed", "accepted": 8245, "rejected": 1,
                "persistence_status": "finalized",
                "counters": {"received": 8246, "accepted": 8245, "rejected": 1}}
    monkeypatch.setattr(main, "EgyincsScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", persist)
    assert main.main(["--source", "egyincs", "--endpoint", "jobs", "--storage", "postgres",
                      "--load-strategy", "full"]) == [accepted_item]
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "completed"
    assert result["rejection_policy"] == "egyincs-isolated-opportunity-type-v1"
    assert result["counters"] == {
        "received": 8246, "accepted": 8245, "rejected": 1, "invalid": 1,
        "fetched": 8247, "source_accepted": 8245, "duplicates": 1,
        "unpublished": 0, "pages": 20,
    }


def test_rejection_does_not_complete_bounded_jobs_run(monkeypatch, capsys):
    from scrapers.utils.invalid_records import InvalidRecord

    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    record = InvalidRecord(run_id=run_id, source_name="egyincs",
        raw_payload={"id": 7, "endpoint": "jobs", "rejection_reason": "opportunity_type"},
        error_type="ValueError", error_message="Invalid Egyincs record")
    scraper = SimpleNamespace(run=lambda **kw: [], stop_reason="source_exhausted",
        invalid_records=[record], rejection_policy_satisfied=lambda: True,
        stats={"fetched": 1000, "accepted": 999, "invalid": 1, "duplicates": 0,
               "unpublished": 0, "pages": 1, "company_enrichment_deferred": 0})
    monkeypatch.setattr(main, "EgyincsScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", lambda *a, **kw: {
        "run_id": run_id, "status": kw["status"], "accepted": 0, "rejected": 1,
        "persistence_status": "finalized", "counters": {"received": 1}})
    main.main(["--source", "egyincs", "--endpoint", "jobs", "--storage", "postgres",
               "--load-strategy", "bounded", "--max-jobs", "5", "--max-pages", "1"])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "partial"
    assert result["stop_reason"] == "parsing_error"
    assert result["rejection_policy"] is None


def test_itida_late_traversal_failure_persists_partial_and_blocking_status(monkeypatch, capsys):
    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    record = object()
    scraper = SimpleNamespace(run=lambda **kw: [record], stop_reason="source_error", invalid_records=[], stats={})
    def persist(opportunities, **kw):
        assert opportunities == [record]
        assert kw["status"] == "partial"
        return {"run_id": run_id, "status": "partial", "accepted": 1, "rejected": 0,
                "persistence_status": "finalized", "counters": {"received": 1}}
    monkeypatch.setattr(main, "ITIDAScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", persist)
    assert main.main(["--source", "itida", "--storage", "postgres", "--load-strategy", "full"]) == [record]
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "partial"
    assert result["stop_reason"] == "source_error"


def test_egyincs_late_request_failure_persists_partial_and_returns_blocking_exit(monkeypatch, capsys):
    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    record = object()
    scraper = SimpleNamespace(
        run=lambda **kw: [record], stop_reason="source_error", invalid_records=[],
        stats={"fetched": 20, "accepted": 19, "invalid": 0},
        rejection_policy_satisfied=lambda **kw: False,
    )
    monkeypatch.setattr(main, "EgyincsScraper", lambda **kw: scraper)
    persisted = {}
    def persist(opportunities, **kw):
        persisted.update(kw)
        assert opportunities == [record]
        return {"run_id": run_id, "status": kw["status"], "accepted": 1,
                "rejected": 0, "persistence_status": "finalized",
                "counters": {"received": 1}}
    monkeypatch.setattr(bronze, "persist_collection", persist)

    code = main.main(
        ["--source", "egyincs", "--endpoint", "lp_course", "--storage", "postgres",
         "--load-strategy", "full"],
        cli_exit_contract=True,
    )

    result = json.loads(capsys.readouterr().out)
    assert code == 2
    assert persisted["status"] == "partial"
    assert result["status"] == "partial"
    assert result["stop_reason"] == "source_error"
    assert result["persistence_status"] == "finalized"


@pytest.mark.parametrize("endpoint", [None, "all"])
def test_persistent_egyincs_requires_explicit_endpoint(monkeypatch, endpoint):
    monkeypatch.setattr(
        main, "EgyincsScraper",
        lambda **kw: pytest.fail("collector must not be initialized")
    )
    args = ["--source", "egyincs", "--storage", "postgres"]
    if endpoint:
        args += ["--endpoint", endpoint]
    with pytest.raises(SystemExit):
        main.main(args)


@pytest.mark.parametrize("key", ["", "short"])
def test_rejection_requires_secure_key_before_database(monkeypatch, key):
    from scrapers.utils.invalid_records import InvalidRecord

    run_id = "00000000-0000-0000-0000-000000000099"
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", key)
    monkeypatch.setattr(
        bronze, "connect",
        lambda: pytest.fail("database must not be opened")
    )

    record = InvalidRecord(
        run_id=run_id,
        source_name="wuzzuf",
        raw_payload={"api_id": "123"},
        error_type="ValidationError",
        error_message="Synthetic fixture",
    )

    with pytest.raises(ValueError):
        bronze.persist_collection(
            [], source="wuzzuf", scope="default",
            mode="api", strategy="full", run_id=run_id,
            invalid_records=[record],
        )


def test_scraper_failure_finalizes_registered_run(monkeypatch, capsys):
    run_id = "00000000-0000-0000-0000-000000000099"
    events = []

    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)

    def fail(**kwargs):
        events.append("scrape")
        raise RuntimeError("sensitive diagnostic must not leak")

    monkeypatch.setattr(
        main, "WuzzufAPIScraper",
        lambda **kw: SimpleNamespace(run=fail),
    )
    monkeypatch.setattr(
        bronze, "persist_running_run",
        lambda **kw: events.append("registered"),
    )
    monkeypatch.setattr(
        bronze, "mark_run_failed",
        lambda **kw: events.append(("failed", kw["error_type"])) or True,
    )

    result = main.main(["--source", "wuzzuf", "--storage", "postgres"])
    captured = capsys.readouterr()

    assert result == 1
    assert events == ["registered", "scrape", ("failed", "RuntimeError")]
    assert "sensitive diagnostic" not in captured.err
    assert "run_failure_recorded" in captured.err


@pytest.fixture
def incremental_cli(monkeypatch):
    from datetime import datetime, timedelta, timezone

    run_id = "00000000-0000-0000-0000-000000000099"
    events = []
    state = {
        "checkpoint": {
            "type": "timestamp",
            "value": {
                "modified_gmt": (
                    datetime.now(timezone.utc) - timedelta(hours=1)
                ).strftime("%Y-%m-%dT%H:%M:%SZ")
            },
            "last_successful_run_id":
                "00000000-0000-0000-0000-000000000001",
        },
        "coverage": True,
        "stop_reason": "source_exhausted",
        "invalid_records": [],
        "collector_failure": False,
    }

    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", run_id)
    monkeypatch.setenv(
        "REJECTION_FINGERPRINT_KEY",
        "synthetic-test-only-fingerprint-key-32-bytes"
    )

    def get_checkpoint(**kw):
        events.append(("checkpoint", kw))
        return state["checkpoint"]

    def factory(**kw):
        events.append(("collector", kw))

        def run(**kwargs):
            assert kwargs["run_id"] == run_id
            events.append(("collect", kwargs))
            if state["collector_failure"]:
                raise RuntimeError("synthetic failure")
            return []

        return SimpleNamespace(
            run=run,
            stop_reason=state["stop_reason"],
            invalid_records=state["invalid_records"],
            incremental_coverage_verified=lambda: state["coverage"],
        )

    def persist(opportunities, **kw):
        events.append(("persist", kw))
        return {
            "run_id": run_id,
            "status": kw["status"],
            "accepted": 0,
            "rejected": 0,
            "persistence_status": "finalized",
        }

    monkeypatch.setattr(bronze, "get_checkpoint", get_checkpoint)
    monkeypatch.setattr(main, "EgyincsScraper", factory)
    monkeypatch.setattr(
        bronze, "persist_running_run",
        lambda **kw: events.append(("register", kw))
    )
    monkeypatch.setattr(bronze, "persist_collection", persist)
    monkeypatch.setattr(
        bronze, "mark_run_failed",
        lambda **kw: events.append(("failed", kw)) or True
    )

    def invoke(endpoint="jobs", extra=()):
        return main.main([
            "--source", "egyincs",
            "--storage", "postgres",
            "--load-strategy", "incremental",
            "--endpoint", endpoint,
            *extra,
        ])

    return state, events, invoke


@pytest.mark.parametrize("endpoint", ["jobs", "lp_course"])
def test_incremental_cli_intent_binding(incremental_cli, endpoint):
    state, events, invoke = incremental_cli
    assert invoke(endpoint) == []

    calls = dict(events)
    intent = calls["register"]["checkpoint_intent"]

    assert calls["checkpoint"]["scope"] == endpoint
    assert intent.collection_scope == endpoint
    assert calls["collector"]["incremental_window"] == intent.window
    assert calls["persist"]["checkpoint_intent"] is intent
    assert calls["persist"]["status"] == "completed"
    assert str(intent.run_id) == calls["collect"]["run_id"]

    names = [name for name, _ in events]
    assert names.index("register") < names.index("collect")
    assert names.index("collect") < names.index("persist")


@pytest.mark.parametrize("bootstrap", [False, True])
@pytest.mark.parametrize("checkpoint_exists", [False, True])
def test_incremental_cli_bootstrap_guard(
    incremental_cli, bootstrap, checkpoint_exists
):
    state, events, invoke = incremental_cli

    if not checkpoint_exists:
        state["checkpoint"] = None

    result = invoke(extra=["--bootstrap"] if bootstrap else [])
    calls = dict(events)

    if bootstrap == checkpoint_exists:
        assert result == 1
        assert "register" not in calls
        assert "collect" not in calls
        assert "persist" not in calls
    else:
        assert result == []
        assert "persist" in calls
        intent = calls["register"]["checkpoint_intent"]
        assert (intent.previous_run_id is None) == bootstrap


@pytest.mark.parametrize("failure", [
    "coverage",
    "requested_limit",
    "invalid_records",
    "collector_failure",
])
def test_incremental_cli_incomplete_never_advances(
    incremental_cli, failure
):
    state, events, invoke = incremental_cli

    if failure == "coverage":
        state["coverage"] = False
    elif failure == "requested_limit":
        state["stop_reason"] = "requested_limit"
    elif failure == "invalid_records":
        state["invalid_records"] = [object()]
    else:
        state["collector_failure"] = True

    result = invoke()
    calls = dict(events)
    assert "register" in calls

    if failure == "collector_failure":
        assert result == 1
        assert "persist" not in calls
        assert "failed" in calls
    else:
        assert result == []
        assert calls["persist"]["status"] == "partial"
        assert "failed" not in calls


@pytest.mark.parametrize("args", [
    ["--source", "wuzzuf", "--storage", "postgres"],
    ["--source", "egyincs", "--storage", "json",
     "--endpoint", "jobs"],
    ["--source", "egyincs", "--storage", "postgres",
     "--endpoint", "all"],
])
def test_incremental_cli_rejects_unsupported_execution(
    incremental_cli, args
):
    _, events, _ = incremental_cli

    with pytest.raises(SystemExit):
        main.main([*args, "--load-strategy", "incremental"])

    assert not events


@pytest.mark.parametrize("strategy,extra,expected", [
    ("bounded", [], (20, 10)),
    ("bounded", ["--max-jobs", "7", "--max-pages", "3"], (7, 3)),
    ("full", [], (None, None)),
    ("full", ["--max-jobs", "7"], (7, None)),
])
def test_ws04_cli_limits(monkeypatch, strategy, extra, expected):
    captured = {}

    def factory(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            run=lambda **kw: [],
            stop_reason="requested_limit",
            invalid_records=[],
        )

    monkeypatch.setattr(main, "WuzzufAPIScraper", factory)

    main.main([
        "--source", "wuzzuf", "--mode", "api",
        "--storage", "json", "--load-strategy", strategy,
        *extra,
    ])

    assert (captured["max_jobs"], captured["max_pages"]) == expected


@pytest.mark.parametrize("endpoint", ["jobs", "lp_course"])
def test_ws04_incremental_unlimited(incremental_cli, endpoint):
    state, events, invoke = incremental_cli

    assert invoke(endpoint) == []

    calls = dict(events)
    assert calls["collector"]["max_jobs"] is None
    assert calls["collector"]["max_pages"] is None
    assert calls["persist"]["status"] == "completed"


def test_ws04_source_error_remains_partial(incremental_cli):
    state, events, invoke = incremental_cli
    state["stop_reason"] = "source_error"

    assert invoke() == []

    calls = dict(events)
    assert calls["persist"]["status"] == "partial"


@pytest.mark.parametrize("flag", ["--max-jobs", "--max-pages"])
@pytest.mark.parametrize("value", ["0", "-1"])
def test_ws04_invalid_limits_rejected(flag, value):
    with pytest.raises(SystemExit):
        main.main(["--source", "wuzzuf", flag, value])


@pytest.mark.parametrize("cli,expected", [(False, []), (True, 2)])
def test_partial_cli_exit_preserves_programmatic_result(monkeypatch, capsys, cli, expected):
    monkeypatch.setenv("MATCHPOINT_COLLECTION_RUN_ID", "00000000-0000-0000-0000-000000000099")
    monkeypatch.setenv("REJECTION_FINGERPRINT_KEY", "test-only-rejection-fingerprint-key-32-bytes-minimum")
    monkeypatch.setattr(bronze, "persist_running_run", lambda **kw: kw["run_id"])
    from types import SimpleNamespace
    scraper = SimpleNamespace(run=lambda **kwargs: [], stop_reason="source_error", invalid_records=[])
    monkeypatch.setattr(main, "WuzzufAPIScraper", lambda **kw: scraper)
    monkeypatch.setattr(bronze, "persist_collection", lambda *a, **kw: {
        "run_id": kw["run_id"], "status": "partial", "accepted": 0, "persistence_status": "finalized"})
    assert main.main(["--source", "wuzzuf", "--storage", "postgres", "--load-strategy", "full"], cli_exit_contract=cli) == expected
    assert json.loads(capsys.readouterr().out)["status"] == "partial"
