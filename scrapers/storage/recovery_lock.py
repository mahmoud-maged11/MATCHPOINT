import hashlib

from scrapers.storage.connection_context import (
    bind_protected_connection,
)
from contextlib import contextmanager
from uuid import UUID

from scrapers.storage.concurrency import (
    ConcurrencyManager,
    LockUnavailableError,
)


class RecoveryLockError(RuntimeError):
    pass


class RecoveryAlreadyRunningError(RecoveryLockError):
    pass


class RecoveryLockManager:

    def __init__(self, storage):
        self.storage = storage

    def _connect(self):
        connection = self.storage.connect()
        try:
            connection.autocommit = True
            return connection
        except BaseException:
            connection.close()
            raise

    @staticmethod
    def lock_key(run_id: UUID) -> int:

        if not isinstance(run_id, UUID):
            raise TypeError("run_id must be a UUID")

        digest = hashlib.sha256(
            b"matchpoint:recovery-lock:v1|"
            + run_id.bytes
        ).digest()

        return int.from_bytes(
            digest[:8],
            byteorder="big",
            signed=True,
        )

    @contextmanager
    def acquire(self, run_id, *, bind_connection=False):
        key = self.lock_key(run_id)
        manager = ConcurrencyManager(self._connect)

        with manager._session() as connection:
            from contextlib import ExitStack

            with ExitStack() as stack:
                try:
                    stack.enter_context(
                        manager._lock(
                            connection,
                            key,
                            label="run_recovery",
                        )
                    )
                except LockUnavailableError:
                    raise RecoveryAlreadyRunningError(
                        "Recovery lock unavailable"
                    ) from None

                if bind_connection:
                    with bind_protected_connection(
                        storage=self.storage,
                        connection=connection,
                        run_id=run_id,
                    ):
                        yield connection
                else:
                    yield connection
