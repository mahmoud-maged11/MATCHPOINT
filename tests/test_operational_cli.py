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


def test_bootstrap_fails_closed():
    with pytest.raises(SystemExit):
        main.main(["--source", "egyincs", "--mode", "api", "--storage", "postgres",
                   "--load-strategy", "incremental", "--endpoint", "jobs", "--bootstrap"])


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
