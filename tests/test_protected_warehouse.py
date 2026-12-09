import importlib.util

from pathlib import Path
from contextlib import contextmanager

import pytest

from scrapers.storage.concurrency import (
    LockUnavailableError,
    LockConnectionLostError,
    WAREHOUSE_KEY,
)


ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location(
    "protected_warehouse",
    ROOT / "dbt" / "run_protected.py",
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeConnection:

    closed = False
    broken = False

    def __init__(
        self,
        *,
        backend_pid=1001,
        lock_owned=True,
        lock_key=WAREHOUSE_KEY,
        lock_pid=None,
        lock_mode="ExclusiveLock",
        lock_granted=True,
        lock_database=4242,
        lock_type="advisory",
    ):
        self.backend_pid = backend_pid
        self.lock_owned = lock_owned
        self.lock_key = lock_key
        self.lock_pid = backend_pid if lock_pid is None else lock_pid
        self.lock_mode = lock_mode
        self.lock_granted = lock_granted
        self.lock_database = lock_database
        self.lock_type = lock_type
        self.last_sql = ""
        self.last_params = None
        self.calls = []

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):

        if self.closed:
            raise RuntimeError("Connection closed")

        self.last_sql = sql
        self.last_params = params
        self.calls.append((sql, params))
        return self

    def fetchone(self):

        if "FROM pg_locks" in self.last_sql:

            requested_key = self.last_params[1] if self.last_params else None

            if not self.lock_owned or requested_key != self.lock_key:
                return None

            unsigned_key = requested_key & ((1 << 64) - 1)
            return (
                self.backend_pid,
                "matchpoint",
                self.lock_pid,
                self.lock_database,
                self.lock_type,
                self.lock_mode,
                self.lock_granted,
                (unsigned_key >> 32) & 0xFFFFFFFF,
                unsigned_key & 0xFFFFFFFF,
                1,
            )

        return (1,)


class FakeManager:

    def __init__(self):

        self.active = False
        self.connection = FakeConnection()
        self.acquisitions = 0
        self.releases = 0

    @contextmanager
    def warehouse(self):

        if self.connection.closed or self.connection.broken:
            raise LockConnectionLostError("Lock connection is unavailable")

        self.acquisitions += 1
        self.connection.lock_owned = True
        self.active = True

        try:

            yield self.connection

        finally:

            self.connection.lock_owned = False
            self.releases += 1
            self.active = False


def test_stage_order_and_lock_lifetime():

    manager = FakeManager()
    stages = []

    def runner(stage, connection):

        assert manager.active

        stages.append(stage)

        return 0

    assert module.execute_protected(
        manager, runner
    ) == 0

    assert stages == ["seed", "run", "test"]
    assert not manager.active
    assert manager.acquisitions == 1
    assert manager.releases == 1
    assert not manager.connection.lock_owned


def test_after_stages_runs_under_the_same_lock():

    manager = FakeManager()
    events = []

    def runner(stage, connection):

        assert manager.active
        events.append(stage)

        return 0

    def after_stages(connection):

        assert manager.active
        assert connection is manager.connection
        events.append("after")

    assert module.execute_protected(
        manager,
        runner,
        after_stages=after_stages,
    ) == 0

    assert events == ["seed", "run", "test", "after"]
    assert not manager.active


def test_after_stages_is_skipped_after_stage_failure():

    manager = FakeManager()
    called = []

    def runner(stage, connection):

        return 2 if stage == "run" else 0

    def after_stages(connection):

        called.append(True)

    assert module.execute_protected(
        manager,
        runner,
        after_stages=after_stages,
    ) == 2

    assert called == []


@pytest.mark.parametrize(
    "failed_stage,expected",
    [
        ("seed", ["seed"]),
        ("run", ["seed", "run"]),
        ("test", ["seed", "run", "test"]),
    ],
)
def test_failure_stops_pipeline(
    failed_stage,
    expected,
):

    manager = FakeManager()
    stages = []

    def runner(stage, connection):

        stages.append(stage)

        return 2 if stage == failed_stage else 0

    assert module.execute_protected(
        manager, runner
    ) == 2

    assert stages == expected
    assert not manager.active


def test_exception_releases_lock():

    manager = FakeManager()

    def runner(stage, connection):

        raise RuntimeError("Intentional failure")

    with pytest.raises(RuntimeError):

        module.execute_protected(manager, runner)

    assert not manager.active


def test_lock_conflict_prevents_execution():

    class BlockedManager:

        @contextmanager
        def warehouse(self):

            raise LockUnavailableError("Busy")

            yield

    def runner(stage, connection):

        pytest.fail("Runner must not execute")

    with pytest.raises(LockUnavailableError):

        module.execute_protected(
            BlockedManager(),
            runner,
        )


def test_connection_loss_stops_next_stage():

    manager = FakeManager()
    stages = []

    def runner(stage, connection):

        stages.append(stage)

        connection.closed = True

        return 0

    with pytest.raises(LockConnectionLostError):

        module.execute_protected(
            manager, runner
        )

    assert stages == ["seed"]
    assert not manager.active


def test_failed_session_probe():

    class BrokenProbe(FakeConnection):

        def execute(self, sql):

            raise OSError("Network failure")

    with pytest.raises(LockConnectionLostError):

        module.verify_session(BrokenProbe())


def test_closed_connection_detected():

    connection = FakeConnection()
    connection.closed = True

    with pytest.raises(LockConnectionLostError):

        module.verify_session(connection)


def test_healthy_connection_verifies_existing_lock_without_reacquiring():

    connection = FakeConnection()

    module.verify_session(connection)

    lock_checks = [
        (sql, params)
        for sql, params in connection.calls
        if "FROM pg_locks" in sql
    ]
    assert len(lock_checks) == 1
    assert lock_checks[0][1] == (
        "ExclusiveLock",
        WAREHOUSE_KEY,
        WAREHOUSE_KEY,
    )
    assert not any(
        "pg_try_advisory_lock" in sql
        for sql, _ in connection.calls
    )


def test_shared_lock_verification_uses_shared_mode():

    connection = FakeConnection(lock_mode="ShareLock")

    assert module.verify_advisory_lock_ownership(
        connection,
        WAREHOUSE_KEY,
        shared=True,
    ) == connection.backend_pid
    assert connection.last_params[0] == "ShareLock"


@pytest.mark.parametrize(
    "metadata,case",
    [
        ({"lock_owned": False}, "missing lock"),
        ({"lock_key": WAREHOUSE_KEY + 1}, "incorrect key"),
        ({"lock_mode": "ShareLock"}, "incorrect mode"),
        ({"lock_pid": 2002}, "different owner"),
        ({"lock_granted": False}, "ungranted lock"),
        ({"lock_database": 0}, "wrong database"),
        ({"lock_type": "relation"}, "wrong lock type"),
    ],
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_invalid_lock_metadata_fails_closed(metadata, case):

    connection = FakeConnection(**metadata)

    with pytest.raises(LockConnectionLostError):
        module.verify_session(connection)


def test_lock_loss_before_publication_prevents_later_stages():

    manager = FakeManager()
    runner = []

    def gate(connection):
        connection.lock_owned = False

    def run_stage(stage, connection):
        runner.append(stage)
        return 0

    with pytest.raises(LockConnectionLostError):
        module.execute_protected(
            manager,
            run_stage,
            publication_gate=gate,
        )

    assert runner == []
    assert manager.releases == 1


def test_lock_lost_before_first_stage():

    manager = FakeManager()
    manager.connection.closed = True

    def runner(stage, connection):

        pytest.fail("Runner must not execute")

    with pytest.raises(LockConnectionLostError):

        module.execute_protected(manager, runner)

    assert not manager.active
