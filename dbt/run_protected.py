from __future__ import annotations

import os
import sys
import threading
import time
import subprocess
import math

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scrapers.storage.concurrency import (
    ConcurrencyManager,
    LockUnavailableError,
    LockConnectionLostError,
    WAREHOUSE_KEY,
    verify_advisory_lock_ownership,
)
from matchpoint_process_tree import (
    spawn_owned_process,
    terminate_owned_process_tree,
)


STAGES = ("seed", "run", "test")
DEFAULT_SUBPROCESS_TIMEOUT_SECONDS = 1800.0
MAX_CAPTURED_OUTPUT_CHARS = 64 * 1024


def verify_session(connection):

    ConcurrencyManager.ensure_connection(connection)

    try:

        connection.execute("SELECT 1").fetchone()
        verify_advisory_lock_ownership(
            connection,
            WAREHOUSE_KEY,
            shared=False,
        )

    except Exception as error:

        raise LockConnectionLostError(
            "Warehouse protection session lost"
        ) from error



class PublicationBlockedError(RuntimeError):
    pass


def verify_publication_ready(connection):


    rows = connection.execute("""
        SELECT r.run_id, r.source_name
        FROM bronze.collection_runs AS r
        WHERE r.status = 'running'
          AND (
              EXISTS (
                  SELECT 1
                  FROM bronze.ingestion_observations AS o
                  WHERE o.collection_run_id = r.run_id
              )
              OR EXISTS (
                  SELECT 1
                  FROM bronze.source_listing_history AS h
                  WHERE h.collection_run_id = r.run_id
              )
              OR EXISTS (
                  SELECT 1
                  FROM bronze.source_listings AS s
                  WHERE s.last_collection_run_id = r.run_id
              )
              OR EXISTS (
                  SELECT 1
                  FROM bronze.invalid_records AS i
                  WHERE i.collection_run_id = r.run_id
              )
          )
        ORDER BY r.run_id
    """).fetchall()

    if rows:
        identities = ", ".join(
            f"{row[1]}:{row[0]}" for row in rows
        )

        raise PublicationBlockedError(
            "Unfinalized persisted runs: " + identities
        )

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM bronze.collection_runs "
            "WHERE status = 'running' LIMIT 1"
        )
        if cursor.fetchone() is not None:
            raise PublicationBlockedError(
                "publication blocked by running collection"
            )


def execute_protected(
    manager,
    runner,
    *,
    publication_gate=None,
    after_stages=None,
):


    with manager.warehouse() as connection:

        verify_session(connection)

        if publication_gate is not None:
            publication_gate(connection)

        for stage in STAGES:

            verify_session(connection)

            exit_code = runner(stage, connection)

            verify_session(connection)

            if exit_code != 0:
                return exit_code

        if after_stages is not None:
            verify_session(connection)
            after_stages(connection)
            verify_session(connection)

        return 0


def _drain_stream(stream, captured):
    length = 0
    truncated = False
    try:
        while True:
            chunk = stream.read(4096)
            if not chunk:
                return
            remaining = MAX_CAPTURED_OUTPUT_CHARS - length
            if remaining > 0:
                captured.append(chunk[:remaining])
                length += min(len(chunk), remaining)
            if len(chunk) > remaining:
                truncated = True
    except (OSError, ValueError):
        return
    finally:
        if truncated:
            captured.append("[subprocess output truncated]")


def _terminate_owned_process(process):
    terminate_owned_process_tree(process)


def run_stage(stage, connection):
    target = os.environ.get(
        "MATCHPOINT_DBT_TARGET",
        "test",
    )

    command = [
        sys.executable,
        str(ROOT / "dbt" / "run_dbt.py"),
        stage,
        "--target", target,
        "--profiles-dir", ".",
        "--no-use-colors",
        "--warn-error",
    ]
    timeout_seconds = float(
        os.environ.get(
            "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS",
            str(DEFAULT_SUBPROCESS_TIMEOUT_SECONDS),
        )
    )
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("Subprocess timeout must be positive")

    print(
        f"Starting protected dbt {stage}",
        flush=True,
    )

    process = spawn_owned_process(
        command,
        root_boundary=os.environ.get("MATCHPOINT_PROCESS_TREE_ROOT") != "1",
        cwd=ROOT / "dbt",
        env={
            **os.environ,
            "MATCHPOINT_PROCESS_TREE_ROOT": "1",
        },
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    stdout = []
    stderr = []
    drainers = [
        threading.Thread(
            target=_drain_stream,
            args=(process.stdout, stdout),
            daemon=True,
        ),
        threading.Thread(
            target=_drain_stream,
            args=(process.stderr, stderr),
            daemon=True,
        ),
    ]
    for drainer in drainers:
        drainer.start()
    started = time.monotonic()

    try:

        while process.poll() is None:

            verify_session(connection)

            if time.monotonic() - started >= timeout_seconds:
                raise TimeoutError("Protected dbt stage exceeded its timeout")

            time.sleep(0.5)

        return process.returncode

    finally:
        _terminate_owned_process(process)
        for drainer in drainers:
            drainer.join(timeout=1)
        for stream in (process.stdout, process.stderr):
            try:
                stream.close()
            except (OSError, ValueError, AttributeError):
                pass


def main():

    import psycopg

    target = os.environ.get(
        "MATCHPOINT_DBT_TARGET",
        "test",
    )

    if target not in ("test", "dev"):
        raise ValueError("Unsupported dbt target")

    database_variable = (
        "POSTGRES_TEST_DB"
        if target == "test"
        else "POSTGRES_DB"
    )

    database = os.environ[database_variable]

    def connect():

        connection = psycopg.connect(
            host=os.environ.get(
                "POSTGRES_HOST", "127.0.0.1"
            ),
            port=int(os.environ.get(
                "POSTGRES_PORT", "5432"
            )),
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            dbname=database,
            autocommit=True,
            connect_timeout=5,
            options="-c statement_timeout=5000",
        )

        try:

            actual = connection.execute(
                "SELECT current_database()"
            ).fetchone()[0]

            if actual != database:
                raise RuntimeError(
                    "Database identity mismatch"
                )

            return connection

        except BaseException:

            connection.close()
            raise

    manager = ConcurrencyManager(
        connect,
        timeout=30,
        poll_interval=0.2,
    )

    try:

        result = execute_protected(
            manager,
            run_stage,
            publication_gate=verify_publication_ready,
        )

    except PublicationBlockedError as error:

        print(str(error), file=sys.stderr)

        return 5

    except LockUnavailableError as error:

        print(str(error), file=sys.stderr)

        return 4

    if result == 0:

        print(
            "PASS: Protected warehouse stages completed"
        )

    return result


if __name__ == "__main__":

    raise SystemExit(main())
