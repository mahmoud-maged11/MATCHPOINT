"""Explicit validation policy for the accepted Bayt historical snapshot."""

from datetime import datetime, timezone
from uuid import UUID


class HistoricalRecoveryError(ValueError):
    """Historical recovery evidence is invalid."""


HISTORICAL_SOURCE = "bayt"

EXPECTED_RUNS = {
    "cfa6466c-cb12-4b62-bbcd-3a59b38bcb1f": {
        "status": "partial",
        "listings": 5099,
        "finished_at": datetime(
            2026, 11, 28, 10, 7, 49, tzinfo=timezone.utc
        ),
    },
    "646e51ed-2d9f-4881-be39-ca43e3f3df19": {
        "status": "completed",
        "listings": 34,
        "finished_at": datetime(
            2026, 11, 28, 10, 23, 18, tzinfo=timezone.utc
        ),
    },
}

EXPECTED_LISTINGS = 5133
COVERAGE_STATUS = "historical_partial"
POLICY_ID = "bayt-20261128-recovery-v1"


def validate_historical_snapshot(
    *,
    source_name,
    runs,
    listing_counts,
    total_listings,
):
    if source_name != HISTORICAL_SOURCE:
        raise HistoricalRecoveryError("Source is not authorized")

    if type(total_listings) is not int:
        raise HistoricalRecoveryError("Invalid listing count")

    if total_listings != EXPECTED_LISTINGS:
        raise HistoricalRecoveryError("Snapshot listing count mismatch")

    if not isinstance(runs, (list, tuple)) or len(runs) != 2:
        raise HistoricalRecoveryError("Historical run set mismatch")

    if not isinstance(listing_counts, dict):
        raise HistoricalRecoveryError("Invalid listing distribution")

    if any(type(value) is not int for value in listing_counts.values()):
        raise HistoricalRecoveryError("Invalid listing distribution")

    expected_counts = {
        run_id: evidence["listings"]
        for run_id, evidence in EXPECTED_RUNS.items()
    }

    if listing_counts != expected_counts:
        raise HistoricalRecoveryError("Historical lineage mismatch")

    seen = set()

    for run in runs:
        if not isinstance(run, dict):
            raise HistoricalRecoveryError("Invalid run evidence")

        try:
            run_id = str(UUID(str(run.get("run_id"))))
        except (ValueError, TypeError, AttributeError):
            raise HistoricalRecoveryError("Invalid run identity") from None

        if run_id not in EXPECTED_RUNS or run_id in seen:
            raise HistoricalRecoveryError("Unauthorized historical run")

        expected = EXPECTED_RUNS[run_id]

        if (
            run.get("source_name") != HISTORICAL_SOURCE
            or run.get("collection_scope") != "default"
            or run.get("status") != expected["status"]
            or run.get("contract_version") != "3.0.0"
            or type(run.get("hash_version")) is not int
            or run.get("hash_version") != 1
        ):
            raise HistoricalRecoveryError("Historical run metadata mismatch")

        finished = run.get("finished_at")

        if not isinstance(finished, datetime) or finished.tzinfo is None:
            raise HistoricalRecoveryError("Invalid completion timestamp")

        if finished.astimezone(timezone.utc).replace(
            microsecond=0
        ) != expected["finished_at"]:
            raise HistoricalRecoveryError("Historical timestamp mismatch")

        seen.add(run_id)

    if seen != set(EXPECTED_RUNS):
        raise HistoricalRecoveryError("Historical run set incomplete")

    return {
        "policy_id": POLICY_ID,
        "source_name": HISTORICAL_SOURCE,
        "coverage_status": COVERAGE_STATUS,
        "fresh_collection_complete": False,
        "historical_listing_count": EXPECTED_LISTINGS,
        "historical_run_ids": sorted(seen),
        "automatic_trigger_allowed": False,
    }


def _historical_query(connection, fetch_method, sql, params=None):
    if fetch_method not in {"fetchone", "fetchall"}:
        raise ValueError("Unsupported fetch method")

    with connection.cursor() as cursor:
        if params is None:
            cursor.execute(sql)
        else:
            cursor.execute(sql, params)

        return getattr(cursor, fetch_method)()


def _configure_historical_uuid_adapter(connection):
    if type(connection).__module__.split(".")[0] == "psycopg2":
        from psycopg2.extras import register_uuid

        register_uuid(conn_or_curs=connection)


def verify_historical_snapshot(connection):
    """Validate persisted recovery evidence using the caller's connection."""
    _configure_historical_uuid_adapter(connection)
    rows = _historical_query(connection, 'fetchall', '\n        SELECT run_id::text, source_name, collection_scope,\n               status, finished_at, contract_version, hash_version\n        FROM bronze.collection_runs\n        WHERE run_id = ANY(%s)\n        ORDER BY run_id\n        ', ([UUID(run_id) for run_id in EXPECTED_RUNS],))
    fields = ('run_id', 'source_name', 'collection_scope', 'status', 'finished_at', 'contract_version', 'hash_version')
    runs = [dict(zip(fields, row)) for row in rows]
    counts = _historical_query(connection, 'fetchall', "\n        SELECT last_collection_run_id::text, COUNT(*)\n        FROM bronze.source_listings\n        WHERE source_name = 'bayt'\n        GROUP BY last_collection_run_id\n        ")
    listing_counts = dict(counts)
    result = validate_historical_snapshot(source_name='bayt', runs=runs, listing_counts=listing_counts, total_listings=sum(listing_counts.values()))
    for table in ('source_listing_history', 'ingestion_observations'):
        count = _historical_query(connection, 'fetchone', f"\n            SELECT COUNT(*)\n            FROM bronze.{table} h\n            JOIN bronze.source_listings s USING (source_listing_id)\n            WHERE s.source_name = 'bayt'\n            ")[0]
        if count != EXPECTED_LISTINGS:
            raise HistoricalRecoveryError('Historical dependent record count mismatch')
        invalid = _historical_query(connection, 'fetchone', f"\n            SELECT COUNT(*)\n            FROM bronze.{table} h\n            JOIN bronze.source_listings s USING (source_listing_id)\n            WHERE s.source_name = 'bayt'\n              AND h.collection_run_id <> ALL(%s)\n            ", ([UUID(run_id) for run_id in EXPECTED_RUNS],))[0]
        if invalid:
            raise HistoricalRecoveryError('Historical dependent lineage mismatch')
    invalid_count = _historical_query(connection, 'fetchone', '\n        SELECT COUNT(*)\n        FROM bronze.invalid_records\n        WHERE collection_run_id = ANY(%s)\n        ', ([UUID(run_id) for run_id in EXPECTED_RUNS],))[0]
    if invalid_count != 33:
        raise HistoricalRecoveryError('Historical rejected record count mismatch')
    return result


def verify_recovery_publication(
    connection,
    *,
    policy_id,
    fresh_run_ids,
):
    from uuid import UUID

    if policy_id != POLICY_ID:
        raise HistoricalRecoveryError(
            "Unsupported recovery publication policy"
        )

    if not isinstance(fresh_run_ids, (list, tuple)):
        raise HistoricalRecoveryError(
            "Fresh run identities must be a sequence"
        )

    try:
        normalized = [
            UUID(str(value)) for value in fresh_run_ids
        ]
    except (TypeError, ValueError, AttributeError) as exc:
        raise HistoricalRecoveryError(
            "Invalid fresh run identity"
        ) from exc

    if (
        len(normalized) != 8
        or len(set(normalized)) != 8
        or any(value.int == 0 for value in normalized)
    ):
        raise HistoricalRecoveryError(
            "Exactly eight unique fresh runs are required"
        )

    historical_ids = {
        str(value) for value in EXPECTED_RUNS
    }

    if historical_ids.intersection(
        str(value) for value in normalized
    ):
        raise HistoricalRecoveryError(
            "Historical identities cannot be fresh evidence"
        )

    _configure_historical_uuid_adapter(connection)

    running = _historical_query(
        connection,
        "fetchone",
        """
        SELECT COUNT(*)
        FROM bronze.collection_runs
        WHERE status = 'running'
        """,
    )[0]

    if running != 0:
        raise HistoricalRecoveryError(
            "Collection is still running"
        )

    rows = _historical_query(
        connection,
        "fetchall",
        """
        SELECT run_id::text,
               source_name,
               collection_scope,
               status,
               finished_at,
               contract_version,
               hash_version,
               metadata ->> 'load_strategy'
        FROM bronze.collection_runs
        WHERE run_id = ANY(%s)
        """,
        (normalized,),
    )

    expected_units = {
        ("wuzzuf", "default"),
        ("forasna", "default"),
        ("egyincs", "jobs"),
        ("egyincs", "lp_course"),
        ("itida", "default"),
        ("nti", "default"),
        ("devpost", "default"),
        # Legacy recovery contract v1 evidence; excluded from active operation.
        ("un_volunteers", "default"),
    }

    if len(rows) != 8:
        raise HistoricalRecoveryError(
            "Missing persisted fresh run evidence"
        )

    observed_ids = set()
    observed_units = set()

    for row in rows:
        (
            run_id,
            source_name,
            scope,
            status,
            finished_at,
            contract,
            hash_version,
            strategy,
        ) = row

        unit = (source_name, scope)

        if (
            unit not in expected_units
            or unit in observed_units
            or status != "completed"
            or finished_at is None
            or contract != "3.0.0"
            or hash_version != 1
            or strategy != "full"
        ):
            raise HistoricalRecoveryError(
                "Invalid persisted fresh collection evidence"
            )

        observed_units.add(unit)
        observed_ids.add(run_id)

    if (
        observed_units != expected_units
        or observed_ids != {
            str(value) for value in normalized
        }
    ):
        raise HistoricalRecoveryError(
            "Fresh collection identity mismatch"
        )

    historical = verify_historical_snapshot(connection)

    if (
        historical["policy_id"] != POLICY_ID
        or historical["coverage_status"] != "historical_partial"
        or historical["historical_listing_count"] != 5133
        or historical["automatic_trigger_allowed"] is not False
    ):
        raise HistoricalRecoveryError(
            "Historical snapshot validation failed"
        )

    return {
        "coverage_status": "historical_partial",
        "historical_recovery_policy": POLICY_ID,
        "fresh_collection_units": len(observed_units),
        "expected_collection_units": 9,
        "historical_listing_count": (
            historical["historical_listing_count"]
        ),
        "all_sources_complete": False,
    }
