"""Cooperative PostgreSQL concurrency protection."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import time

from contextlib import contextmanager, ExitStack


SUPPORTED_SOURCES = frozenset({
    "egyincs",
    "wuzzuf",
    "forasna",
    "devpost",
    "itida",
    "nti",
})


class ConcurrencyError(RuntimeError):
    """Base concurrency protection error."""


class LockUnavailableError(ConcurrencyError):
    """Requested lock could not be acquired."""


class LockConnectionLostError(ConcurrencyError):
    """The connection protecting a lock was lost."""


logger = logging.getLogger(__name__)


def lock_key(namespace, *parts):

    payload = json.dumps(
        [namespace, *parts],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return int.from_bytes(
        hashlib.sha256(payload).digest()[:8],
        byteorder="big",
        signed=True,
    )


NAMESPACE = "matchpoint.concurrency.v1"

WAREHOUSE_KEY = lock_key(
    NAMESPACE,
    "warehouse",
)


def _fetchone(connection, query, parameters):
    with connection.cursor() as cursor:
        cursor.execute(query, parameters)
        return cursor.fetchone()


class ConcurrencyManager:

    def __init__(
        self,
        connection_factory,
        *,
        timeout=0,
        poll_interval=0.1,
    ):

        for name, value in (
            ("timeout", timeout),
            ("poll_interval", poll_interval),
        ):

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"Invalid {name}"
                )

        if timeout < 0:
            raise ValueError(
                "timeout must be nonnegative"
            )

        if poll_interval <= 0:
            raise ValueError(
                "poll_interval must be positive"
            )

        self.connection_factory = connection_factory
        self.timeout = timeout
        self.poll_interval = poll_interval

    @staticmethod
    def ensure_connection(connection):

        if getattr(connection, "closed", 0) or getattr(connection, "broken", False):

            raise LockConnectionLostError(
                "Lock connection is unavailable"
            )

    @contextmanager
    def _session(self):

        connection = self.connection_factory()

        try:

            self.ensure_connection(connection)

            if not connection.autocommit:

                raise ConcurrencyError(
                    "Lock connection must use autocommit"
                )

            yield connection

        finally:

            connection.close()

    @contextmanager
    def _lock(
        self,
        connection,
        key,
        *,
        shared=False,
        label="lock",
    ):

        acquire_sql = (
            "SELECT pg_try_advisory_lock_shared(%s)"
            if shared else
            "SELECT pg_try_advisory_lock(%s)"
        )

        release_sql = (
            "SELECT pg_advisory_unlock_shared(%s)"
            if shared else
            "SELECT pg_advisory_unlock(%s)"
        )

        deadline = time.monotonic() + self.timeout

        while True:

            self.ensure_connection(connection)

            acquired = _fetchone(connection,
                acquire_sql,
                (key,),
            )[0]

            if acquired:
                break

            remaining = deadline - time.monotonic()

            if remaining <= 0:

                raise LockUnavailableError(
                    f"Lock unavailable: {label}"
                )

            time.sleep(
                min(
                    self.poll_interval,
                    remaining,
                )
            )

        verify_advisory_lock_ownership(
            connection,
            key,
            shared=shared,
        )

        body_error = None
        try:

            yield connection

        except BaseException as error:

            body_error = error
            raise

        finally:
            try:

                self.ensure_connection(connection)
                verify_advisory_lock_ownership(
                    connection,
                    key,
                    shared=shared,
                )
                released = _fetchone(connection,
                    release_sql,
                    (key,),
                )[0]

                if not released:

                    raise ConcurrencyError(
                        f"Lock ownership lost: {label}"
                    )

            except BaseException:

                if body_error is None:
                    raise

                logger.warning(
                    "Failed to release %s after the protected operation failed",
                    label,
                )

    @staticmethod
    def validate_scope(source, scope):

        if source not in SUPPORTED_SOURCES:

            raise ValueError(
                f"Unsupported source: {source}"
            )

        if source == "egyincs":

            if scope not in {
                "all",
                "jobs",
                "lp_course",
            }:

                raise ValueError(
                    f"Invalid Egyincs scope: {scope}"
                )

        elif scope != "default":

            raise ValueError(
                f"Invalid scope for {source}: {scope}"
            )

    @contextmanager
    def source(self, source, scope="default"):

        self.validate_scope(source, scope)

        source_gate = lock_key(
            NAMESPACE,
            "source_gate",
            source,
        )

        with self._session() as connection:

            with ExitStack() as stack:

                if source == "egyincs":

                    stack.enter_context(
                        self._lock(
                            connection,
                            source_gate,
                            shared=scope != "all",
                            label=f"{source}:gate",
                        )
                    )

                    if scope != "all":

                        endpoint_key = lock_key(
                            NAMESPACE,
                            "source",
                            source,
                            scope,
                        )

                        stack.enter_context(
                            self._lock(
                                connection,
                                endpoint_key,
                                label=f"{source}:{scope}",
                            )
                        )

                else:

                    stack.enter_context(
                        self._lock(
                            connection,
                            lock_key(
                                NAMESPACE,
                                "source",
                                source,
                                scope,
                            ),
                            label=f"{source}:{scope}",
                        )
                    )

                yield connection

    @contextmanager
    def ingestion(self):

        with self._session() as connection:

            with self._lock(
                connection,
                WAREHOUSE_KEY,
                shared=True,
                label="warehouse:ingestion",
            ):

                yield connection

    @contextmanager
    def warehouse(self):

        with self._session() as connection:

            with self._lock(
                connection,
                WAREHOUSE_KEY,
                shared=False,
                label="warehouse:exclusive",
            ):

                yield connection


def verify_advisory_lock_ownership(connection, key, *, shared=False):
    """Verify an existing advisory lock without reacquiring it."""

    ConcurrencyManager.ensure_connection(connection)
    mode = "ShareLock" if shared else "ExclusiveLock"
    unsigned_key = key & ((1 << 64) - 1)
    expected_classid = (unsigned_key >> 32) & 0xFFFFFFFF
    expected_objid = unsigned_key & 0xFFFFFFFF
    try:
        row = _fetchone(connection,
            """
            SELECT pg_backend_pid(), current_database(), locks.pid,
                   locks.database, locks.locktype, locks.mode,
                   locks.granted, locks.classid, locks.objid, locks.objsubid
            FROM pg_locks AS locks
            WHERE locks.pid = pg_backend_pid()
              AND locks.database = (
                    SELECT oid FROM pg_database
                    WHERE datname = current_database()
              )
              AND locks.locktype = 'advisory'
              AND locks.mode = %s
              AND locks.granted
              AND locks.classid = ((%s::bigint >> 32) & 4294967295)
              AND locks.objid = (%s::bigint & 4294967295)
              AND locks.objsubid = 1
            """,
            (mode, key, key),
        )
    except Exception as error:
        raise LockConnectionLostError(
            "Unable to verify PostgreSQL advisory-lock ownership"
        ) from error

    if (
        not row
        or len(row) < 10
        or row[0] != row[2]
        or not isinstance(row[1], str)
        or not row[1]
        or row[3] in (None, 0)
        or row[4] != "advisory"
        or row[5] != mode
        or row[6] is not True
        or row[7] != expected_classid
        or row[8] != expected_objid
        or row[9] != 1
    ):
        raise LockConnectionLostError(
            "PostgreSQL advisory-lock ownership was lost"
        )

    return row[0]
