from contextlib import contextmanager

from scrapers.storage.concurrency import (
    ConcurrencyManager,
    WAREHOUSE_KEY,
    verify_advisory_lock_ownership,
)
from scrapers.storage.connection_context import (
    get_protected_connection,
    ProtectedConnectionError,
    ProtectedConnectionLostError,
)
from scrapers.storage.recovery_lock import RecoveryLockManager


@contextmanager
def persistence_guard(storage, run_id):
    protected = get_protected_connection()

    if protected is None:
        raise ProtectedConnectionError(
            "Protected connection required"
        )

    if protected.storage is not storage or protected.run_id != run_id:
        raise ProtectedConnectionError(
            "Protected connection identity mismatch"
        )

    connection = protected.connection

    if connection.closed or getattr(connection, "broken", False):
        raise ProtectedConnectionLostError(
            "Protected connection unavailable"
        )

    if not connection.autocommit:
        raise ProtectedConnectionError(
            "Autocommit required before persistence"
        )

    run_key = RecoveryLockManager.lock_key(run_id)

    verify_advisory_lock_ownership(connection, run_key)

    manager = ConcurrencyManager(
        lambda: connection,
        timeout=30.0,
    )

    with manager._lock(
        connection,
        WAREHOUSE_KEY,
        shared=True,
        label="warehouse:persistence",
    ):
        verify_advisory_lock_ownership(connection, run_key)

        yield connection

        if not connection.autocommit:
            raise ProtectedConnectionError(
                "Persistence transaction not finalized"
            )

        verify_advisory_lock_ownership(connection, run_key)
