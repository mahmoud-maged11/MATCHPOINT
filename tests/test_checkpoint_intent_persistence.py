import sys
import types
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from scrapers.storage import bronze
from scrapers.checkpoint_intent import CheckpointIntent


class FakeCursor:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params):
        self.calls.append((sql, params))


class FakeConnection:
    def __init__(self):
        self.cur = FakeCursor()
        self.closed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.cur

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


@pytest.fixture
def db(monkeypatch):
    conn = FakeConnection()
    monkeypatch.setattr(bronze, "connect", lambda: conn)
    monkeypatch.setattr(bronze, "ACTIVE_SOURCES", {"egyincs"})

    psycopg2 = types.ModuleType("psycopg2")
    psycopg2.__path__ = []
    extras = types.ModuleType("psycopg2.extras")
    extras.Json = lambda value: value

    monkeypatch.setitem(sys.modules, "psycopg2", psycopg2)
    monkeypatch.setitem(sys.modules, "psycopg2.extras", extras)

    return conn


def make_intent(run_id):
    return CheckpointIntent.build(
        run_id=run_id,
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=None,
        bootstrap=True,
        now=datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc),
    )


def test_legacy_registration_remains_compatible(db):
    run_id = uuid4()

    result = bronze.persist_running_run(
        run_id=run_id,
        source="egyincs",
        scope="jobs",
        mode="api",
        strategy="bounded",
    )

    assert result == str(run_id)
    metadata = db.cur.calls[0][1][-1]
    assert metadata == {"load_strategy": "bounded"}
    assert db.closed


def test_incremental_registration_persists_intent(db):
    run_id = uuid4()
    intent = make_intent(run_id)

    result = bronze.persist_running_run(
        run_id=run_id,
        source="egyincs",
        scope="jobs",
        mode="api",
        strategy="incremental",
        checkpoint_intent=intent,
    )

    metadata = db.cur.calls[0][1][-1]
    assert result == str(run_id)
    assert metadata["load_strategy"] == "incremental"
    assert metadata["checkpoint_intent"] == intent.to_metadata()
    assert db.closed


def test_mismatched_run_intent_is_rejected(db):
    intent = make_intent(uuid4())

    with pytest.raises(ValueError, match="binding mismatch"):
        bronze.persist_running_run(
            run_id=uuid4(),
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="incremental",
            checkpoint_intent=intent,
        )

    assert not db.cur.calls
    assert db.closed is False


def test_incremental_without_intent_is_rejected(db):
    with pytest.raises(ValueError, match="requires checkpoint intent"):
        bronze.persist_running_run(
            run_id=uuid4(),
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="incremental",
        )

    assert not db.cur.calls


def test_non_incremental_cannot_receive_intent(db):
    intent = make_intent(uuid4())

    with pytest.raises(ValueError, match="requires incremental strategy"):
        bronze.persist_running_run(
            run_id=intent.run_id,
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="bounded",
            checkpoint_intent=intent,
        )

    assert not db.cur.calls
