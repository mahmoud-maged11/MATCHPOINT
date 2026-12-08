import pytest
from datetime import datetime, timezone
from uuid import UUID

from scrapers.storage import bronze
from scrapers.checkpoint_intent import CheckpointIntent

RUN_ID = "00000000-0000-0000-0000-000000000099"

def make_intent():
    return CheckpointIntent.build(
        run_id=UUID(RUN_ID),
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=None,
        bootstrap=True,
        now=datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc),
    )


def make_connection(checkpoint_rowcount=1):
    intent = make_intent()
    calls = []

    class Cursor:
        rowcount = 1

        def __init__(self):
            self.fetch_index = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params=None):
            calls.append((query, params))
            if "source_checkpoints" in query:
                self.rowcount = checkpoint_rowcount

        def fetchone(self):
            self.fetch_index += 1

            if self.fetch_index == 1:
                return (
                    "running",
                    "egyincs",
                    "jobs",
                    "api",
                    {"load_strategy": "incremental", "checkpoint_intent": intent.to_metadata()},
                )

            if self.fetch_index == 2:
                return (0, 0, 0)

            if self.fetch_index == 3:
                return (0,)

            if self.fetch_index == 4:
                return None

            raise AssertionError("Unexpected database fetch")

    class Connection:
        def __init__(self):
            self.commits = 0
            self.rollbacks = 0
            self.closed = False

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            if exc_type is None:
                self.commits += 1
            else:
                self.rollbacks += 1
            return False

        def cursor(self):
            return Cursor()

        def rollback(self):
            self.rollbacks += 1

        def close(self):
            self.closed = True

    conn = Connection()
    conn.intent = intent
    return conn, calls


def persist(monkeypatch, conn, **kwargs):
    monkeypatch.setattr(bronze, "connect", lambda: conn)

    return bronze.persist_collection(
        [],
        source="egyincs",
        scope="jobs",
        mode="api",
        strategy="incremental",
        status="completed",
        run_id=RUN_ID,
        checkpoint_intent=conn.intent,
        **kwargs,
    )


def test_checkpoint_and_run_finalize_in_same_transaction(monkeypatch):
    conn, calls = make_connection()

    result = persist(monkeypatch, conn)

    queries = [query for query, params in calls]

    finalize_index = next(
        i for i, query in enumerate(queries)
        if "UPDATE bronze.collection_runs" in query
    )

    checkpoint_index = next(
        i for i, query in enumerate(queries)
        if "source_checkpoints" in query
    )

    assert finalize_index < checkpoint_index
    assert conn.commits == 1
    assert conn.rollbacks == 0
    assert conn.closed
    assert result["status"] == "completed"


def test_checkpoint_conflict_rolls_back_run(monkeypatch):
    conn, calls = make_connection(checkpoint_rowcount=0)

    with pytest.raises(ValueError, match="checkpoint update rejected"):
        persist(monkeypatch, conn)

    assert conn.commits == 0
    assert conn.rollbacks >= 1
    assert conn.closed


def test_partial_run_cannot_advance_checkpoint(monkeypatch):
    conn, calls = make_connection()
    connect_calls = []

    def tracked_connect():
        connect_calls.append(True)
        return conn

    monkeypatch.setattr(bronze, "connect", tracked_connect)

    result = bronze.persist_collection(
            [],
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="incremental",
            status="partial",
            run_id=RUN_ID,
            checkpoint_intent=conn.intent,
        )

    assert result["status"] == "partial"
    assert connect_calls == [True]
    assert not any("source_checkpoints" in q for q, _ in calls)
    assert conn.commits == 1
    assert conn.rollbacks == 0
    assert conn.closed


def test_checkpoint_update_is_monotonic(monkeypatch):
    conn, calls = make_connection()
    persist(monkeypatch, conn)

    checkpoint_queries = [
        query for query, params in calls
        if "INSERT INTO bronze.source_checkpoints" in query
    ]

    read_queries = [
        query for query, params in calls
        if "SELECT checkpoint_type" in query
    ]

    assert len(read_queries) == 1
    assert "FOR UPDATE" in read_queries[0]

    assert len(checkpoint_queries) == 1

    query = checkpoint_queries[0].lower()

    assert "on conflict" in query
    assert "where" in query
    assert "last_successful_run_id" in query
    assert "modified_gmt" in query
    assert "timestamp" in query
    assert "coalesce(" in query


def test_failed_checkpoint_never_commits(monkeypatch):
    conn, calls = make_connection(checkpoint_rowcount=0)

    with pytest.raises(ValueError):
        persist(monkeypatch, conn)

    assert conn.commits == 0
    assert conn.closed
