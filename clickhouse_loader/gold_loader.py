#!/usr/bin/env python3
"""Load PostgreSQL Gold into ClickHouse with validated shadow tables.

The loader deliberately keeps publication separate from extraction. It reads
all Gold tables from one repeatable-read PostgreSQL snapshot, loads uniquely
named immutable release tables, validates counts, keys, foreign keys,
fingerprints and null/JSON semantics, then atomically swaps one active-release
pointer. Consumers resolve and pin the resulting release id per request or
refresh.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterable

GOLD_TABLES = (
    "dim_sources", "dim_organizations", "dim_locations", "dim_skills",
    "dim_categories", "dim_dates", "fct_collection_runs",
    "fct_opportunities", "fct_opportunity_sources",
    "bridge_opportunity_categories", "bridge_opportunity_employment_types",
    "bridge_opportunity_skills", "bridge_opportunity_work_modes",
    "mart_opportunities_by_category", "mart_opportunities_by_employment_type",
    "mart_opportunities_by_location", "mart_opportunities_by_source",
    "mart_opportunities_by_work_mode", "mart_opportunity_lifecycle_trends",
    "mart_skill_demand",
)
PUBLICATION_LOCK_NAME = "matchpoint.clickhouse.gold.publication"
_CAPTURE_ACTIVE_RELEASE = object()


class PublicationSessionLostError(RuntimeError):
    """The PostgreSQL session that owns publication serialization is gone."""
SORT_KEYS = {
    "dim_sources": ["source_name"], "dim_organizations": ["organization_key"],
    "dim_locations": ["location_key"], "dim_skills": ["skill_key"],
    "dim_categories": ["category_key"], "dim_dates": ["date_key"],
    "fct_collection_runs": ["run_id"], "fct_opportunities": ["opportunity_id"],
    "fct_opportunity_sources": ["source_listing_id"],
    "bridge_opportunity_categories": ["opportunity_category_id"],
    "bridge_opportunity_employment_types": ["opportunity_employment_type_id"],
    "bridge_opportunity_skills": ["opportunity_skill_id"],
    "bridge_opportunity_work_modes": ["opportunity_work_mode_id"],
    "mart_opportunities_by_category": ["category_key"],
    "mart_opportunities_by_employment_type": ["employment_type_bucket_key"],
    "mart_opportunities_by_location": ["location_key"],
    "mart_opportunities_by_source": ["source_name"],
    "mart_opportunities_by_work_mode": ["work_mode_bucket_key"],
    "mart_opportunity_lifecycle_trends": ["trend_bucket_key"],
    "mart_skill_demand": ["skill_key"],
}
ORDER_BY = {
    "fct_opportunities": ["effective_status", "opportunity_type", "primary_source_name", "coalesce(published_date_key, 0)", "opportunity_id"],
    "fct_opportunity_sources": ["source_name", "match_method", "opportunity_id", "source_listing_id"],
    "fct_collection_runs": ["source_name", "started_date_key", "run_id"],
    "bridge_opportunity_categories": ["category_key", "opportunity_id"],
    "bridge_opportunity_employment_types": ["employment_type", "opportunity_id"],
    "bridge_opportunity_skills": ["skill_key", "opportunity_id"],
    "bridge_opportunity_work_modes": ["work_mode", "opportunity_id"],
    "mart_opportunities_by_source": ["source_authority_rank", "source_name"],
    "mart_skill_demand": ["coalesce(skill_group, '')", "skill_key"],
    "mart_opportunity_lifecycle_trends": ["published_date_key", "opportunity_type", "effective_status"],
}
JSON_TYPES = {"json", "jsonb"}
NUMERIC_CONTRACT_TYPES = {
    "experience_years_min": "Decimal(5, 2)",
    "experience_years_max": "Decimal(5, 2)",
    "salary_min": "Decimal(14, 2)",
    "salary_max": "Decimal(14, 2)",
    "salary_midpoint": "Decimal(14, 2)",
    "run_duration_seconds": "Decimal(12, 2)",
    "invalid_record_rate": "Decimal(6, 4)",
    "share_of_opportunities_with_skills": "Decimal(6, 4)",
}
MIN_DATE, MAX_DATE = date(1900, 1, 1), date(2299, 12, 31)
MIN_DT = datetime(1900, 1, 1, tzinfo=timezone.utc)
MAX_DT = datetime(2299, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
log = logging.getLogger("matchpoint.gold_loader")


@dataclass(frozen=True)
class Column:
    name: str
    ch_type: str
    key: bool


def env(*names: str, default: str | None = None) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return default


def q(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def qpg(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def json_value(value: Any) -> str | None:
    """Serialize JSON without converting SQL NULL to an empty JSON value."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def normalize_value(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        utc_value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        return utc_value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        if value.is_zero():
            return "0"
        sign, digits, exponent = value.as_tuple()
        digits_text = "".join(str(digit) for digit in digits).rstrip("0") or "0"
        exponent += len(digits) - len(digits_text)
        if exponent >= 0:
            canonical = digits_text + ("0" * exponent)
        else:
            scale = -exponent
            if len(digits_text) <= scale:
                canonical = "0." + ("0" * (scale - len(digits_text))) + digits_text
            else:
                split = len(digits_text) - scale
                canonical = digits_text[:split] + "." + digits_text[split:]
        return ("-" if sign else "") + canonical
    if isinstance(value, (dict, list, tuple)):
        return value
    return value


def row_fingerprint(row: Iterable[Any]) -> str:
    payload = json.dumps([normalize_value(v) for v in row], ensure_ascii=False,
                         separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _date(value: Any) -> date:
    value = value.date() if isinstance(value, datetime) else value
    if not MIN_DATE <= value <= MAX_DATE:
        raise ValueError(f"date {value!s} is outside ClickHouse Date32 range")
    return value


def _timestamp(value: Any) -> datetime:
    value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if not MIN_DT <= value <= MAX_DT:
        raise ValueError(f"timestamp {value!s} is outside ClickHouse DateTime64 range")
    return value


def type_for(data_type: str, udt_name: str, precision: int | None, scale: int | None) -> str:
    dt = data_type.lower()
    if dt == "uuid":
        return "UUID"
    if dt in {"text", "character varying", "character", "name"} or udt_name == "citext":
        return "String"
    if dt == "smallint": return "Int16"
    if dt == "integer": return "Int32"
    if dt == "bigint": return "Int64"
    if dt == "boolean": return "Bool"
    if dt == "real": return "Float32"
    if dt == "double precision": return "Float64"
    if dt == "numeric":
        p, s = min(precision or 38, 38), min(scale if scale is not None else 18, precision or 38)
        return f"Decimal({p}, {s})"
    if dt == "date": return "Date32"
    if dt.startswith("timestamp"): return "DateTime64(6, 'UTC')"
    if dt in JSON_TYPES: return "String"
    if dt == "array":
        return "Array(String)"
    log.warning("Mapping PostgreSQL type %s/%s to String", data_type, udt_name)
    return "String"


def convert(value: Any, data_type: str, udt_name: str, column: str) -> Any:
    if value is None:
        return None
    dt = data_type.lower()
    if column in {"calendar_date", "deadline"} and (dt == "date" or dt.startswith("timestamp")):
        return normalize_value(value)
    if dt in JSON_TYPES:
        return json_value(value)
    if dt == "uuid": return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    if dt == "date": return _date(value)
    if dt.startswith("timestamp"): return _timestamp(value)
    if dt == "array":
        if value is None: return None
        return [str(item) for item in value if item is not None]
    if dt == "boolean": return bool(value)
    if dt in {"smallint", "integer", "bigint"}: return int(value)
    if dt in {"real", "double precision"}: return float(value)
    if dt == "numeric": return value if isinstance(value, Decimal) else Decimal(str(value))
    return value


def build_columns(raw: list[tuple[str, str, str, int | None, int | None]], table: str) -> list[Column]:
    keys = set(SORT_KEYS.get(table, ()))
    result = []
    for name, data_type, udt_name, precision, scale in raw:
        base = type_for(data_type, udt_name, precision, scale)
        if name in {"calendar_date", "deadline"} and (data_type.lower() == "date" or data_type.lower().startswith("timestamp")):
            base = "String"
        if data_type.lower() == "numeric" and name in NUMERIC_CONTRACT_TYPES:
            base = NUMERIC_CONTRACT_TYPES[name]
        nullable_base = base if base.startswith("Array(") else f"Nullable({base})"
        result.append(Column(name, base if name in keys else nullable_base, name in keys))
    return result


def ddl(database: str, table: str, columns: list[Column]) -> str:
    logical_table = table.split("__release_", 1)[0]
    keys = ORDER_BY.get(logical_table, SORT_KEYS.get(logical_table, []))
    order = ", ".join(key if "(" in key else q(key) for key in keys) if keys else "tuple()"
    body = ",\n  ".join(f"{q(c.name)} {c.ch_type}" for c in columns)
    column_types = {column.name: column.ch_type for column in columns}
    nullable_sort_key = any(
        "(" in key or column_types.get(key, "").startswith("Nullable(")
        for key in keys
    )
    setting = " SETTINGS allow_nullable_key = 1" if nullable_sort_key else ""
    return f"CREATE TABLE {q(database)}.{q(table)} (\n  {body}\n) ENGINE = MergeTree ORDER BY ({order}){setting}"


def _connect():
    import psycopg2
    import psycopg2.extras
    pg = psycopg2.connect(host=env("PG_HOST", default="localhost"),
                          port=int(env("PG_PORT", "POSTGRES_PORT", default="5432")),
                          dbname=env("PG_DATABASE", "POSTGRES_DB", default="matchpoint"),
                          user=env("PG_USER", "POSTGRES_USER", default="matchpoint"),
                          password=env("PG_PASSWORD", "POSTGRES_PASSWORD"))
    pg.set_session(isolation_level="REPEATABLE READ", readonly=True, autocommit=False)
    psycopg2.extras.register_uuid()
    import clickhouse_connect
    ch = clickhouse_connect.get_client(host=env("CH_HOST", default="localhost"),
                                       port=int(env("CH_PORT", "CLICKHOUSE_PORT", default="8123")),
                                       username=env("CH_USER", "CLICKHOUSE_USER", default="default"),
                                       password=env("CH_PASSWORD", "CLICKHOUSE_PASSWORD", default=""))
    return pg, ch


def _acquire_publication_lock(pg) -> None:
    """Serialize publishers without writing to the read-only warehouse."""
    _verify_postgres_session(pg)
    with pg.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(hashtext(%s))",
                    (PUBLICATION_LOCK_NAME,))
        if not cur.fetchone()[0]:
            raise RuntimeError("another ClickHouse publication is already running")
    _verify_postgres_session(pg, require_publication_lock=True)


def _verify_postgres_session(pg, *, require_publication_lock=False) -> None:
    """Verify connectivity and, when requested, actual publication-lock ownership."""

    if getattr(pg, "closed", 0):
        raise PublicationSessionLostError("PostgreSQL publication session is unavailable")
    try:
        with pg.cursor() as cur:
            cur.execute("SELECT 1", ())
            row = cur.fetchone()
            if row and row[0] == 1 and require_publication_lock:
                cur.execute(
                    """
                    SELECT pg_backend_pid(), current_database(), locks.pid,
                           locks.database, locks.locktype, locks.mode,
                           locks.granted, locks.classid, locks.objid,
                           locks.objsubid
                    FROM pg_locks AS locks
                    WHERE locks.pid = pg_backend_pid()
                      AND locks.database = (
                            SELECT oid FROM pg_database
                            WHERE datname = current_database()
                      )
                      AND locks.locktype = 'advisory'
                      AND locks.mode = 'ExclusiveLock'
                      AND locks.granted
                      AND locks.classid = ((hashtext(%s)::bigint >> 32) & 4294967295)
                      AND locks.objid = ((hashtext(%s)::bigint) & 4294967295)
                      AND locks.objsubid = 1
                    """,
                    (PUBLICATION_LOCK_NAME, PUBLICATION_LOCK_NAME),
                )
                lock_row = cur.fetchone()
                if (
                    not lock_row
                    or len(lock_row) < 10
                    or lock_row[0] != lock_row[2]
                    or not isinstance(lock_row[1], str)
                    or not lock_row[1]
                    or lock_row[3] in (None, 0)
                    or lock_row[4] != "advisory"
                    or lock_row[5] != "ExclusiveLock"
                    or lock_row[6] is not True
                    or lock_row[7] is None
                    or lock_row[8] is None
                    or lock_row[9] != 1
                ):
                    raise PublicationSessionLostError(
                        "PostgreSQL publication lock ownership was lost"
                    )
    except Exception as error:
        raise PublicationSessionLostError("PostgreSQL publication session was lost") from error
    if not row or row[0] != 1:
        raise PublicationSessionLostError("PostgreSQL publication session was lost")


def _release_publication_lock(pg) -> None:
    with pg.cursor() as cur:
        cur.execute("SELECT pg_advisory_unlock(hashtext(%s))",
                    (PUBLICATION_LOCK_NAME,))


@contextmanager
def _publication_lock(pg):
    """Serialize every active-pointer mutation on one PostgreSQL lock."""

    _acquire_publication_lock(pg)
    body_error = None
    try:
        yield
    except BaseException as error:
        body_error = error
        raise
    finally:
        try:
            _verify_postgres_session(pg, require_publication_lock=True)
            _release_publication_lock(pg)
        except BaseException:
            if body_error is None:
                raise
            log.exception(
                "Failed to release the publication lock after a protected operation failed"
            )


def assert_expected_active_release(ch, database: str, expected: str | None) -> None:
    """Reject stale workers while the loader publication lock is held."""
    try:
        actual = _pointer_release_id(ch, database, "__active_release")
        if actual is not None:
            _assert_published_pointer(ch, database, "__active_release", actual)
    except Exception as error:
        raise RuntimeError(
            "active release pointer metadata is unreadable; refusing stale publication"
        ) from error
    if actual != expected:
        raise RuntimeError(
            "active release changed before publication; refusing stale publication"
        )


def _pointer_release_id(ch, database: str, pointer: str) -> str | None:
    if not ch.query(f"EXISTS TABLE {q(database)}.{q(pointer)}").first_row[0]:
        return None
    result = ch.query(
        f"SELECT release_id FROM {q(database)}.{q(pointer)} LIMIT 2"
    )
    rows = getattr(result, "result_rows", [])
    if len(rows) != 1 or not isinstance(rows[0][0], str) or not rows[0][0]:
        raise RuntimeError("release pointer metadata is unreadable")
    return rows[0][0]


def _assert_published_pointer(
    ch,
    database: str,
    pointer: str,
    expected_release: str,
) -> None:
    """Require a complete published pointer before using it for recovery."""

    if not ch.query(f"EXISTS TABLE {q(database)}.{q(pointer)}").first_row[0]:
        raise RuntimeError(f"release pointer is missing: {pointer}")
    result = ch.query(
        f"SELECT release_id, table_count, status FROM {q(database)}.{q(pointer)} LIMIT 2"
    )
    rows = getattr(result, "result_rows", [])
    if (
        len(rows) != 1
        or len(rows[0]) < 3
        or rows[0][0] != expected_release
        or not isinstance(rows[0][0], str)
        or not rows[0][0]
        or rows[0][1] != len(GOLD_TABLES)
        or rows[0][2] != "published"
    ):
        raise RuntimeError("release pointer is incomplete or not published")


def _assert_release_tables_available(ch, database: str, release: str) -> None:
    """Require every immutable Gold table before a rollback exchange."""

    suffix = _candidate_suffix(release)
    for table in GOLD_TABLES:
        artifact = table + suffix
        if not ch.query(f"EXISTS TABLE {q(database)}.{q(artifact)}").first_row[0]:
            raise RuntimeError(f"rollback release table is missing: {artifact}")


def _retained_pointer_names(ch, database: str) -> list[str]:
    """Return retained-pointer tables without trusting their table names."""

    result = ch.query(
        "SELECT name FROM system.tables "
        "WHERE database = {database:String} "
        "AND startsWith(name, '__active_release__')",
        parameters={"database": database},
    )
    return [str(row[0]) for row in getattr(result, "result_rows", []) if row]


def _retained_pointer_for_release(ch, database: str, release: str) -> str | None:
    """Find a retained pointer by its stored release ID, not its table name."""

    for pointer in _retained_pointer_names(ch, database):
        if _pointer_release_id(ch, database, pointer) == release:
            return pointer
    return None


def _candidate_manifest_name(release: str) -> str:
    return f"__candidate_manifest__{release}"


def _candidate_suffix(release: str) -> str:
    return f"__release_{release}"


def _candidate_manifest_metadata(
    ch,
    database: str,
    release: str,
) -> tuple[str, str, str, tuple[str, ...], bool, str] | None:
    manifest = _candidate_manifest_name(release)
    if not ch.query(f"EXISTS TABLE {q(database)}.{q(manifest)}").first_row[0]:
        return None
    result = ch.query(
        f"SELECT release_id, owner_token, status, validated_tables, "
        f"publication_eligible, candidate_suffix FROM {q(database)}.{q(manifest)} "
        "ORDER BY created_at DESC LIMIT 1"
    )
    rows = getattr(result, "result_rows", [])
    if len(rows) != 1 or len(rows[0]) < 6:
        return None
    row = rows[0]
    if not all(isinstance(row[index], str) and row[index] for index in range(3)):
        return None
    try:
        validated_tables = json.loads(row[3])
    except (TypeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(validated_tables, list)
        or any(not isinstance(table, str) or not table for table in validated_tables)
        or len(set(validated_tables)) != len(validated_tables)
        or not isinstance(row[4], (bool, int))
        or row[4] not in (False, True, 0, 1)
        or not isinstance(row[5], str)
        or not row[5]
    ):
        return None
    return (
        row[0],
        row[1],
        row[2],
        tuple(validated_tables),
        bool(row[4]),
        row[5],
    )


def _candidate_owner_token(ch, database: str, release: str) -> str | None:
    metadata = _candidate_manifest_metadata(ch, database, release)
    if metadata is None or metadata[0] != release:
        return None
    return metadata[1]


def _create_candidate_manifest_locked(
    ch,
    database: str,
    release: str,
    owner_token: str,
) -> None:
    manifest = _candidate_manifest_name(release)
    if ch.query(f"EXISTS TABLE {q(database)}.{q(manifest)}").first_row[0]:
        raise RuntimeError("release ID already has candidate ownership metadata")
    ch.command(
        f"CREATE TABLE {q(database)}.{q(manifest)} "
        "(release_id String, owner_token String, created_at DateTime64(6, 'UTC'), "
        "status String, validated_tables String, publication_eligible UInt8, "
        "candidate_suffix String) ENGINE = MergeTree ORDER BY tuple()"
    )
    ch.insert(
        manifest,
        [[
            release,
            owner_token,
            datetime.now(timezone.utc),
            "loading",
            "[]",
            0,
            _candidate_suffix(release),
        ]],
        column_names=[
            "release_id",
            "owner_token",
            "created_at",
            "status",
            "validated_tables",
            "publication_eligible",
            "candidate_suffix",
        ],
        database=database,
    )


def _assert_candidate_owner_locked(
    ch,
    database: str,
    release: str,
    owner_token: str,
) -> None:
    metadata = _candidate_manifest_metadata(ch, database, release)
    if metadata is None or metadata[0] != release or metadata[1] != owner_token:
        raise RuntimeError("candidate ownership could not be verified")


def _assert_candidate_validation_locked(
    ch,
    database: str,
    release: str,
    owner_token: str,
    tables: Iterable[str],
) -> None:
    metadata = _candidate_manifest_metadata(ch, database, release)
    if (
        metadata is None
        or metadata[0] != release
        or metadata[1] != owner_token
        or metadata[2] != "validated"
        or metadata[4] is not True
        or metadata[5] != _candidate_suffix(release)
    ):
        if metadata is not None and metadata[2] == "validated" and not metadata[4]:
            raise RuntimeError("diagnostic-only candidate is not publication eligible")
        raise RuntimeError("candidate validation evidence is missing or stale")
    validated_tables = metadata[3]
    if (
        len(validated_tables) != len(GOLD_TABLES)
        or set(validated_tables) != set(GOLD_TABLES)
        or set(tables) != set(validated_tables)
    ):
        raise RuntimeError("complete Gold validation evidence is required")


def assert_release_artifacts_available(
    ch,
    database: str,
    tables: Iterable[str],
    suffix: str,
    release: str,
    *,
    pg=None,
) -> None:
    """Reject any release-id reuse before candidate-table mutation."""

    if pg is None:
        raise RuntimeError("publication lock connection is required")
    if suffix != _candidate_suffix(release):
        raise RuntimeError("candidate suffix does not match the release ID")
    _verify_postgres_session(pg, require_publication_lock=True)
    active_release = _pointer_release_id(ch, database, "__active_release")
    if active_release == release:
        raise RuntimeError("release ID is already the active release")
    if _retained_pointer_for_release(ch, database, release) is not None:
        raise RuntimeError("release ID is already retained by a prior publication")
    manifest = _candidate_manifest_name(release)
    if ch.query(f"EXISTS TABLE {q(database)}.{q(manifest)}").first_row[0]:
        raise RuntimeError("release ID already has candidate ownership metadata")
    for table in tables:
        candidate = table + suffix
        if ch.query(f"EXISTS TABLE {q(database)}.{q(candidate)}").first_row[0]:
            raise RuntimeError("release ID already has candidate table artifacts")
    _verify_postgres_session(pg, require_publication_lock=True)


def cleanup_candidate_artifacts(
    ch,
    database: str,
    owned_artifacts: Iterable[str],
    *,
    pg=None,
    release=None,
    owner_token=None,
) -> None:
    """Safely clean owned candidates under a verified publication lock."""

    if pg is None or release is None or owner_token is None:
        raise RuntimeError(
            "candidate ownership manifest and publication lock are required"
        )
    _cleanup_verified_candidate_artifacts_locked(
        pg,
        ch,
        database,
        release,
        owned_artifacts,
        owner_token,
    )


def _cleanup_verified_candidate_artifacts_locked(
    pg,
    ch,
    database: str,
    release: str,
    owned_artifacts: Iterable[str],
    owner_token: str,
) -> None:
    """Clean candidates only after fresh, serialized ownership verification."""

    _verify_postgres_session(pg, require_publication_lock=True)
    if _pointer_release_id(ch, database, "__active_release") == release:
        return
    _verify_postgres_session(pg, require_publication_lock=True)
    if _retained_pointer_for_release(ch, database, release) is not None:
        return
    _verify_postgres_session(pg, require_publication_lock=True)
    _assert_candidate_owner_locked(ch, database, release, owner_token)
    allowed = {table + f"__release_{release}" for table in GOLD_TABLES}
    requested = set(owned_artifacts)
    if not requested or not requested.issubset(allowed):
        raise RuntimeError("candidate cleanup artifact is not authorized")
    for artifact in sorted(set(owned_artifacts)):
        _verify_postgres_session(pg, require_publication_lock=True)
        _assert_candidate_owner_locked(ch, database, release, owner_token)
        ch.command(f"DROP TABLE IF EXISTS {q(database)}.{q(artifact)}")
        _verify_postgres_session(pg, require_publication_lock=True)
        _assert_candidate_owner_locked(ch, database, release, owner_token)
    _verify_postgres_session(pg, require_publication_lock=True)
    _assert_candidate_owner_locked(ch, database, release, owner_token)
    ch.command(
        f"DROP TABLE IF EXISTS {q(database)}.{q(_candidate_manifest_name(release))}"
    )
    _verify_postgres_session(pg, require_publication_lock=True)


def _reconcile_orphaned_candidates(
    database: str,
    release: str,
    owned_artifacts: Iterable[str],
    owner_token: str,
) -> None:
    """Reconcile candidates using a newly verified publication-lock session.

    The original PostgreSQL session may have been lost. Local artifact names
    are therefore never treated as ownership proof. A fresh session serializes
    the active-pointer check and cleanup, and failure to prove ownership leaves
    the artifacts in place for explicit forensic recovery.
    """

    fresh_pg, fresh_ch = _connect()
    failure = None
    cleanup_error = None
    try:
        with _publication_lock(fresh_pg):
            _cleanup_verified_candidate_artifacts_locked(
                fresh_pg,
                fresh_ch,
                database,
                release,
                owned_artifacts,
                owner_token,
            )
    except BaseException as error:
        failure = error
        raise
    finally:
        try:
            fresh_pg.rollback()
        except BaseException as error:
            cleanup_error = error
            log.exception(
                "Fresh reconciliation rollback failed; preserving the original error"
            )
        try:
            fresh_pg.close()
        except BaseException as error:
            if cleanup_error is None:
                cleanup_error = error
            log.exception(
                "Fresh reconciliation connection close failed; preserving the original error"
            )
        if failure is None and cleanup_error is not None:
            raise cleanup_error


def _run_failure_cleanup_preserving_original(
    cleanup,
    original_error: Exception,
    message: str,
) -> None:
    """Run best-effort cleanup without replacing the triggering failure."""

    try:
        cleanup()
    except Exception:
        log.exception(message)
    raise original_error


def _create_candidate_table(pg, ch, statement: str) -> None:
    """Create one candidate only while the original publication session lives."""

    _verify_postgres_session(pg, require_publication_lock=True)
    ch.command(statement)
    _verify_postgres_session(pg, require_publication_lock=True)


def _verify_recovery_coverage(
    pg,
    *,
    policy_id,
    fresh_run_ids,
):
    import importlib.util
    import sys
    from pathlib import Path

    module_path = (
        Path(__file__).resolve().parents[1]
        / "airflow"
        / "dags"
        / "historical_recovery.py"
    )

    if not module_path.is_file():
        raise RuntimeError(
            "Historical recovery validator unavailable"
        )

    name = "_matchpoint_loader_historical_recovery"

    spec = importlib.util.spec_from_file_location(
        name, module_path
    )

    if spec is None or spec.loader is None:
        raise RuntimeError(
            "Historical recovery validator unavailable"
        )

    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(name)
    sys.modules[name] = module

    try:
        spec.loader.exec_module(module)

        return module.verify_recovery_publication(
            pg,
            policy_id=policy_id,
            fresh_run_ids=fresh_run_ids,
        )
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


ACTIVE_OPERATIONAL_CONTRACT_VERSION = "matchpoint-operational-v2"
ACTIVE_OPERATIONAL_UNITS = {
    ("wuzzuf", "default"), ("forasna", "default"),
    ("egyincs", "jobs"), ("egyincs", "lp_course"),
    ("itida", "default"), ("nti", "default"), ("devpost", "default"),
}
OPERATIONAL_EVIDENCE_MAX_AGE = timedelta(hours=72)


def _verify_operational_coverage(pg, *, contract_version, run_ids):
    from uuid import UUID
    if contract_version != ACTIVE_OPERATIONAL_CONTRACT_VERSION:
        raise ValueError("Unsupported operational contract version")
    try:
        normalized = [str(UUID(str(value))) for value in run_ids]
    except (TypeError, ValueError, AttributeError):
        raise ValueError("Invalid operational run identity") from None
    if len(normalized) != 7 or len(set(normalized)) != 7 or any(UUID(x).int == 0 for x in normalized):
        raise ValueError("Exactly seven unique operational run IDs are required")
    with pg.cursor() as cursor:
        cursor.execute("""
            SELECT run_id::text, source_name, collection_scope, status,
                   started_at, finished_at, contract_version, hash_version,
                   metadata ->> 'load_strategy'
            FROM bronze.collection_runs WHERE run_id::text = ANY(%s)
        """, (normalized,))
        rows = cursor.fetchall()
    if len(rows) != 7:
        raise ValueError("Missing operational run evidence")
    units=set(); ids=set()
    now = datetime.now(timezone.utc)
    for row in rows:
        run_id, source, scope, status, started, finished, contract, hash_version, strategy = row
        unit=(source,scope)
        valid_times = (
            isinstance(started, datetime)
            and isinstance(finished, datetime)
            and started.tzinfo is not None
            and finished.tzinfo is not None
            and started <= finished <= now
            and now - started <= OPERATIONAL_EVIDENCE_MAX_AGE
        )
        if (unit not in ACTIVE_OPERATIONAL_UNITS or unit in units
                or status != "completed" or not valid_times
                or contract != "3.0.0" or hash_version != 1
                or strategy != "full"):
            raise ValueError("Incompatible operational run evidence")
        units.add(unit); ids.add(str(UUID(str(run_id))))
    if units != ACTIVE_OPERATIONAL_UNITS or ids != set(normalized):
        raise ValueError("Operational evidence does not match active contract")
    return ["complete", contract_version, 7, 7, None, True]


def _publish_release_locked(pg, ch, database: str, tables: list[str], suffix: str, release: str, expected_active_release: str | None, owner_token: str, *, historical_recovery_policy: str | None=None, fresh_run_ids=None, operational_contract_version: str | None=None, operational_run_ids=None) -> None:
    """Publish a complete validated release while the lock is already held."""


    _verify_postgres_session(pg, require_publication_lock=True)

    if historical_recovery_policy is not None and operational_contract_version is not None:
        raise ValueError("Historical and operational contracts cannot be combined")
    if historical_recovery_policy is not None:
        if fresh_run_ids is None:
            raise ValueError("Historical recovery evidence is required")
        evidence = _verify_recovery_coverage(pg, policy_id=historical_recovery_policy, fresh_run_ids=fresh_run_ids)
        coverage = [evidence["coverage_status"], evidence["historical_recovery_policy"], evidence["fresh_collection_units"], evidence["expected_collection_units"], evidence["historical_listing_count"], evidence["all_sources_complete"]]
        operational_coverage = ["", None]
    elif operational_contract_version is not None:
        if historical_recovery_policy is not None or fresh_run_ids:
            raise ValueError("Historical evidence cannot satisfy operational contract")
        _verify_operational_coverage(pg, contract_version=operational_contract_version, run_ids=operational_run_ids)
        coverage = ["complete", "", None, None, None, True]
        operational_coverage = [operational_contract_version, 7]
    else:
        if fresh_run_ids or operational_run_ids:
            raise ValueError(
                "Run evidence requires an explicit contract"
            )

        coverage = ["unknown", "", None, None, None, None]
        operational_coverage = ["", None]

    # Revalidate PostgreSQL lock ownership after evidence queries and before
    # any ClickHouse pointer creation or exchange.
    _verify_postgres_session(pg, require_publication_lock=True)
    _assert_candidate_owner_locked(ch, database, release, owner_token)
    _assert_candidate_validation_locked(ch, database, release, owner_token, tables)
    if suffix != _candidate_suffix(release):
        raise RuntimeError("candidate suffix does not match the release ID")
    active_release = _pointer_release_id(ch, database, "__active_release")
    if active_release == release:
        raise RuntimeError("release ID is already the active release")
    if _retained_pointer_for_release(ch, database, release) is not None:
        raise RuntimeError("release ID is already retained by a prior publication")
    assert_expected_active_release(ch, database, expected_active_release)
    if len(tables) != len(GOLD_TABLES) or set(tables) != set(GOLD_TABLES):
        raise RuntimeError(
            "partial Gold table selections cannot become an active release"
        )
    pointer = "__active_release"
    pointer_next = f"__active_release__{release}"
    if ch.query(f"EXISTS TABLE {q(database)}.{q(pointer_next)}").first_row[0]:
        raise RuntimeError(f"active-release candidate already exists: {pointer_next}")
    for table in tables:
        shadow = table + suffix
        if not ch.query(f"EXISTS TABLE {q(database)}.{q(shadow)}").first_row[0]:
            raise RuntimeError(f"validated release table is missing: {shadow}")

    ch.command(f"CREATE TABLE {q(database)}.{q(pointer_next)} (release_id String, published_at DateTime64(6, 'UTC'), table_count UInt32, status String, coverage_status String DEFAULT 'unknown', historical_recovery_policy String DEFAULT '', fresh_collection_units Nullable(UInt32), expected_collection_units Nullable(UInt32), historical_listing_count Nullable(UInt64), all_sources_complete Nullable(Bool), operational_contract_version String DEFAULT '', operational_collection_units Nullable(UInt32)) ENGINE = MergeTree ORDER BY tuple()")
    ch.insert(pointer_next, [[release, datetime.now(timezone.utc), len(tables), 'published', *coverage, *operational_coverage]], column_names=['release_id', 'published_at', 'table_count', 'status', 'coverage_status', 'historical_recovery_policy', 'fresh_collection_units', 'expected_collection_units', 'historical_listing_count', 'all_sources_complete', 'operational_contract_version', 'operational_collection_units'], database=database)
    _verify_postgres_session(pg, require_publication_lock=True)
    _assert_candidate_owner_locked(ch, database, release, owner_token)
    assert_expected_active_release(ch, database, expected_active_release)
    if ch.query(f"EXISTS TABLE {q(database)}.{q(pointer)}").first_row[0]:
        ch.command(f"EXCHANGE TABLES {q(database)}.{q(pointer)} AND {q(database)}.{q(pointer_next)}")
    else:
        ch.command(f"RENAME TABLE {q(database)}.{q(pointer_next)} TO {q(database)}.{q(pointer)}")
    _verify_postgres_session(pg, require_publication_lock=True)
    log.info("Atomically activated release pointer %s", release)


def publish_release(ch, database: str, tables: list[str], suffix: str, release: str, *, pg, owner_token=None, validated_tables=None, expected_active_release=_CAPTURE_ACTIVE_RELEASE, historical_recovery_policy: str | None=None, fresh_run_ids=None, operational_contract_version: str | None=None, operational_run_ids=None) -> None:
    """Publish a complete release under the shared publication advisory lock."""

    with _publication_lock(pg):
        _verify_postgres_session(pg, require_publication_lock=True)
        if owner_token is None or validated_tables is None:
            raise RuntimeError(
                "explicit candidate ownership and validation evidence are required"
            )
        if set(validated_tables) != set(GOLD_TABLES):
            raise RuntimeError("complete Gold validation evidence is required")
        if expected_active_release is _CAPTURE_ACTIVE_RELEASE:
            expected_active_release = _pointer_release_id(
                ch,
                database,
                "__active_release",
            )
        _publish_release_locked(pg, ch, database, tables, suffix, release, expected_active_release, owner_token, historical_recovery_policy=historical_recovery_policy, fresh_run_ids=fresh_run_ids, operational_contract_version=operational_contract_version, operational_run_ids=operational_run_ids)


def _rollback_release_locked(
    pg,
    ch,
    database: str,
    release: str,
    expected_active_release: str | None,
) -> None:
    """Roll back to a retained pointer while the lock is already held."""
    _verify_postgres_session(pg, require_publication_lock=True)
    assert_expected_active_release(ch, database, expected_active_release)
    current = "__active_release"
    _assert_published_pointer(ch, database, current, expected_active_release)
    retained = _retained_pointer_for_release(ch, database, release)
    if retained is None:
        raise RuntimeError(f"retained release pointer is missing: {release}")
    _assert_published_pointer(ch, database, retained, release)
    _assert_release_tables_available(ch, database, release)
    _verify_postgres_session(pg, require_publication_lock=True)
    assert_expected_active_release(ch, database, expected_active_release)
    _verify_postgres_session(pg, require_publication_lock=True)
    ch.command(f"EXCHANGE TABLES {q(database)}.{q(current)} AND {q(database)}.{q(retained)}")
    _verify_postgres_session(pg, require_publication_lock=True)
    log.info("Rolled back active release pointer to retained pointer %s", release)


def rollback_release(
    ch,
    database: str,
    release: str,
    *,
    pg,
    expected_active_release=_CAPTURE_ACTIVE_RELEASE,
) -> None:
    """Roll back a pointer under the same lock used by publication."""

    with _publication_lock(pg):
        if expected_active_release is _CAPTURE_ACTIVE_RELEASE:
            expected_active_release = _pointer_release_id(
                ch,
                database,
                "__active_release",
            )
        _rollback_release_locked(
            pg,
            ch,
            database,
            release,
            expected_active_release,
        )


def validate_table_selection(
    tables: Iterable[str],
    *,
    allow_publication: bool,
) -> list[str]:
    """Validate diagnostic subsets while rejecting partial active releases."""

    selected = [table.strip() for table in tables if table.strip()]
    if not selected:
        raise ValueError("at least one Gold table must be selected")
    if len(selected) != len(set(selected)):
        raise ValueError("--tables contains duplicate Gold tables")
    if any(table not in GOLD_TABLES for table in selected):
        raise ValueError("--tables contains an unknown Gold table")
    if allow_publication and set(selected) != set(GOLD_TABLES):
        raise ValueError(
            "partial Gold table selections require --no-publish or --dry-run"
        )
    return selected


def _schema(cur, explicit: str | None) -> str:
    if explicit: return explicit
    cur.execute("SELECT table_schema FROM information_schema.tables WHERE table_name=%s ORDER BY table_schema",
                ("fct_opportunities",))
    schemas = [row[0] for row in cur.fetchall()]
    if not schemas:
        raise RuntimeError("Gold tables are unavailable; run dbt build or set PG_GOLD_SCHEMA")
    return schemas[0]


def _columns(cur, schema: str, table: str) -> list[tuple]:
    cur.execute("""SELECT column_name, data_type, udt_name, numeric_precision, numeric_scale
                   FROM information_schema.columns WHERE table_schema=%s AND table_name=%s
                   ORDER BY ordinal_position""", (schema, table))
    return cur.fetchall()


def _fingerprint_pg(cur, schema: str, table: str, names: list[str], raw_columns: list[tuple]) -> tuple[int, str, dict[str, int]]:
    cur.execute(f"SELECT {', '.join(qpg(n) for n in names)} FROM {qpg(schema)}.{qpg(table)}")
    fingerprints, keys = [], {}
    for row in cur.fetchall():
        converted = [convert(value, raw[1], raw[2], raw[0]) for value, raw in zip(row, raw_columns)]
        fingerprints.append(row_fingerprint(converted))
        if names and names[0] in SORT_KEYS.get(table, []):
            key = str(normalize_value(row[0]))
            keys[key] = keys.get(key, 0) + 1
    digest = hashlib.sha256("".join(sorted(fingerprints)).encode("ascii")).hexdigest()
    return len(fingerprints), digest, keys


def validate_release(pg, ch, database: str, schema: str, table: str,
                     columns: list[Column], raw_columns: list[tuple], shadow: str, batch_size: int) -> dict[str, Any]:
    names = [c.name for c in columns]
    with pg.cursor() as cur:
        expected, fingerprint, key_counts = _fingerprint_pg(cur, schema, table, names, raw_columns)
    actual = ch.query(f"SELECT count() FROM {q(database)}.{q(shadow)}").first_row[0]
    if expected != actual:
        raise RuntimeError(f"{table}: row-count mismatch PostgreSQL={expected} ClickHouse={actual}")
    ch_rows = ch.query(f"SELECT {', '.join(q(n) for n in names)} FROM {q(database)}.{q(shadow)}")
    target_fingerprints = []
    target_keys: dict[str, int] = {}
    for row in ch_rows.result_rows:
        target_fingerprints.append(row_fingerprint(row))
        if names and names[0] in SORT_KEYS.get(table, []):
            key = str(normalize_value(row[0])); target_keys[key] = target_keys.get(key, 0) + 1
    target_digest = hashlib.sha256("".join(sorted(target_fingerprints)).encode("ascii")).hexdigest()
    if fingerprint != target_digest:
        raise RuntimeError(f"{table}: content fingerprint mismatch")
    if key_counts != target_keys:
        raise RuntimeError(f"{table}: business-key multiplicity mismatch")
    return {"table": table, "rows": expected, "fingerprint": fingerprint}


class PublicationAuditError(RuntimeError):
    """The active release was verified but its audit is incomplete."""


def _ensure_publication_audit_locked(pg, ch, database, release):
    """Repair the active release audit without changing its pointer."""
    _verify_postgres_session(pg, require_publication_lock=True)
    assert_expected_active_release(ch, database, release)
    _assert_release_tables_available(ch, database, release)

    relation = q(database) + ".__publication_manifest"

    ch.command(
        "CREATE TABLE IF NOT EXISTS " + relation +
        " (release_id String, published_at DateTime64(3, 'UTC'), "
        "table_count UInt32, status String) ENGINE=MergeTree "
        "ORDER BY (release_id, published_at)"
    )

    def existing():
        return ch.query(
            f"SELECT table_count, status FROM {relation} "
            "WHERE release_id = {release:String}",
            parameters={"release": release},
        ).result_rows

    rows = existing()

    if rows:
        if rows != [(len(GOLD_TABLES), "published")]:
            raise RuntimeError("publication audit metadata is inconsistent")
        return

    pointer = q(database) + ".__active_release"

    timestamp_rows = ch.query(
        f"SELECT published_at FROM {pointer} LIMIT 2"
    ).result_rows

    if len(timestamp_rows) != 1:
        raise RuntimeError("publication timestamp is unavailable")

    _verify_postgres_session(pg, require_publication_lock=True)
    assert_expected_active_release(ch, database, release)

    ch.insert(
        "__publication_manifest",
        [[release, timestamp_rows[0][0], len(GOLD_TABLES), "published"]],
        column_names=["release_id", "published_at", "table_count", "status"],
        database=database,
    )

    _verify_postgres_session(pg, require_publication_lock=True)

    if existing() != [(len(GOLD_TABLES), "published")]:
        raise RuntimeError("publication audit verification failed")


def reconcile_publication_audit(pg, ch, database, release):
    """Explicitly reconcile only the currently active published release."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", release):
        raise ValueError("Invalid release ID")

    with _publication_lock(pg):
        _ensure_publication_audit_locked(pg, ch, database, release)


def load(args: argparse.Namespace) -> int:
    database = env("CH_DATABASE", "CLICKHOUSE_DB", default="matchpoint_analytics")
    release = args.release_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    suffix = _candidate_suffix(release)
    selected_tables = (
        args.tables.split(",") if args.tables else list(GOLD_TABLES)
    )
    if args.expect_no_active_release and args.expected_active_release is not None:
        raise ValueError(
            "--expect-no-active-release and --expected-active-release are mutually exclusive"
        )
    tables = validate_table_selection(
        selected_tables,
        allow_publication=not args.no_publish and not args.dry_run,
    )
    if not re.fullmatch(r"[A-Za-z0-9_]+", release):
        raise ValueError("release ID contains unsupported characters")
    pg, ch = _connect()
    publication_started = False
    publication_lock = False
    owned_shadows: set[str] = set()
    owner_token = uuid.uuid4().hex
    candidate_manifest_created = False
    primary_error = None

    def cleanup_failed_shadows() -> None:
        if not owned_shadows:
            return
        if candidate_manifest_created:
            _verify_postgres_session(pg, require_publication_lock=True)
            _cleanup_verified_candidate_artifacts_locked(
                pg,
                ch,
                database,
                release,
                owned_shadows,
                owner_token,
            )
            return
        raise RuntimeError(
            "candidate ownership manifest was not established; preserving artifacts"
        )

    try:
        with pg.cursor() as cur:
            cur.execute("SELECT current_database(), current_user, current_setting('transaction_read_only')")
            current_db, current_user, read_only = cur.fetchone()
            if read_only != "on":
                raise RuntimeError("PostgreSQL extraction is not read-only")
            log.info("Read-only PostgreSQL snapshot: database=%s user=%s", current_db, current_user)
        _verify_postgres_session(pg)
        with pg.cursor() as cur:
            schema = _schema(cur, env("PG_GOLD_SCHEMA"))
            raw_plans = {t: _columns(cur, schema, t) for t in tables}
            plans = {t: build_columns(raw_plans[t], t) for t in tables}
        database_exists = ch.query("SELECT count() FROM system.databases WHERE name = {name:String}",
                                   parameters={"name": database}).first_row[0]
        if not database_exists:
            raise RuntimeError(f"ClickHouse acceptance database does not exist: {database}")
        if args.dry_run:
            for table, columns in plans.items(): print(ddl(database, table + suffix, columns) + ";")
            return 0
        _acquire_publication_lock(pg)
        publication_lock = True
        if not args.no_publish and not args.dry_run:
            expected_active_release = (
                None if args.expect_no_active_release else args.expected_active_release
            )
            if expected_active_release is None and not args.expect_no_active_release:
                _verify_postgres_session(pg, require_publication_lock=True)
                expected_active_release = _pointer_release_id(
                    ch,
                    database,
                    "__active_release",
                )
            _verify_postgres_session(pg, require_publication_lock=True)
            assert_expected_active_release(ch, database, expected_active_release)
        assert_release_artifacts_available(
            ch,
            database,
            tables,
            suffix,
            release,
            pg=pg,
        )
        _verify_postgres_session(pg, require_publication_lock=True)
        # Mark this before the create attempt. If the connection is lost after
        # ClickHouse creates the manifest, cleanup must still use verification.
        candidate_manifest_created = True
        _create_candidate_manifest_locked(ch, database, release, owner_token)
        _verify_postgres_session(pg, require_publication_lock=True)
        reports = []
        validation_failures = []
        collect_failures = env("COLLECT_VALIDATION_FAILURES", default="") == "1"
        for table, columns in plans.items():
            shadow = table + suffix
            owned_shadows.add(shadow)
            _create_candidate_table(pg, ch, ddl(database, shadow, columns))
            names = [c.name for c in columns]
            with pg.cursor(name=f"gold_{table}") as cur:
                cur.itersize = args.batch_size
                cur.execute(f"SELECT {', '.join(qpg(n) for n in names)} FROM {qpg(schema)}.{qpg(table)}")
                while rows := cur.fetchmany(args.batch_size):
                    _verify_postgres_session(pg, require_publication_lock=True)
                    values = [[convert(v, raw[1], raw[2], raw[0]) for v, raw in zip(row, raw_plans[table])] for row in rows]
                    ch.insert(shadow, values, column_names=names, database=database)
                    _verify_postgres_session(pg, require_publication_lock=True)
            _verify_postgres_session(pg, require_publication_lock=True)
            try:
                reports.append(validate_release(pg, ch, database, schema, table, columns, raw_plans[table], shadow, args.batch_size))
            except Exception as exc:
                if not collect_failures:
                    raise
                validation_failures.append(f"{table}: {exc}")
                log.error("Validation failed for %s; continuing diagnostic pass: %s", table, exc)
        if validation_failures:
            raise RuntimeError("validation failures:\n" + "\n".join(validation_failures))
        validated_tables = [report["table"] for report in reports]
        publication_eligible = (
            not args.no_publish
            and not args.dry_run
            and len(validated_tables) == len(GOLD_TABLES)
            and set(validated_tables) == set(GOLD_TABLES)
        )
        ch.insert(
            _candidate_manifest_name(release),
            [[
                release,
                owner_token,
                datetime.now(timezone.utc),
                "validated",
                json.dumps(validated_tables, separators=(",", ":")),
                int(publication_eligible),
                suffix,
            ]],
            column_names=[
                "release_id",
                "owner_token",
                "created_at",
                "status",
                "validated_tables",
                "publication_eligible",
                "candidate_suffix",
            ],
            database=database,
        )
        if args.no_publish:
            log.info("Validated release %s; publication skipped", release)
            return 0
        publication_started = True
        _verify_postgres_session(pg, require_publication_lock=True)
        _publish_release_locked(pg, ch, database, tables, suffix, release, expected_active_release, owner_token, historical_recovery_policy=getattr(args, 'historical_recovery_policy', None), fresh_run_ids=getattr(args, 'fresh_run_ids', None), operational_contract_version=getattr(args, 'operational_contract_version', None), operational_run_ids=getattr(args, 'operational_run_ids', None))
        _verify_postgres_session(pg, require_publication_lock=True)
        try:
            _ensure_publication_audit_locked(pg, ch, database, release)
        except Exception as audit_error:
            _verify_postgres_session(pg, require_publication_lock=True)
            assert_expected_active_release(ch, database, release)
            raise PublicationAuditError(
                "Active release verified; publication audit incomplete"
            ) from audit_error
        return 0
    except BaseException as error:
        primary_error = error
        if not publication_started:
            if env("PRESERVE_FAILED_SHADOWS", default="") == "1":
                log.warning("Preserving failed release shadows for forensic inspection")
            elif isinstance(error, PublicationSessionLostError):
                if candidate_manifest_created:
                    _run_failure_cleanup_preserving_original(
                        lambda: _reconcile_orphaned_candidates(
                            database,
                            release,
                            owned_shadows,
                            owner_token,
                        ),
                        error,
                        "Candidate reconciliation failed; preserving original session-loss failure",
                    )
                else:
                    log.warning("Preserving candidates because publication ownership could not be verified")
            else:
                _run_failure_cleanup_preserving_original(
                    cleanup_failed_shadows,
                    error,
                    "Candidate cleanup failed; preserving original loader failure",
                )
        elif isinstance(error, PublicationSessionLostError) and candidate_manifest_created:
            _run_failure_cleanup_preserving_original(
                lambda: _reconcile_orphaned_candidates(
                    database,
                    release,
                    owned_shadows,
                    owner_token,
                ),
                error,
                "Candidate reconciliation failed; preserving original session-loss failure",
            )
        raise
    finally:
        cleanup_error = None
        if publication_lock:
            try:
                _verify_postgres_session(pg, require_publication_lock=True)
                _release_publication_lock(pg)
            except BaseException as error:
                cleanup_error = error
                log.exception("Failed to release PostgreSQL publication advisory lock")
        try:
            pg.rollback()
        except BaseException as error:
            if cleanup_error is None:
                cleanup_error = error
            log.exception("PostgreSQL rollback failed; preserving the original loader error")
        try:
            pg.close()
        except BaseException as error:
            if cleanup_error is None:
                cleanup_error = error
            log.exception("PostgreSQL close failed; preserving the original loader error")
        if primary_error is None and cleanup_error is not None:
            raise cleanup_error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-publish", action="store_true")
    parser.add_argument("--release-id")
    parser.add_argument("--expected-active-release")
    parser.add_argument("--expect-no-active-release", action="store_true")
    parser.add_argument("--tables")
    parser.add_argument("--batch-size", type=int, default=50000)
    parser.add_argument("--historical-recovery-policy", choices=["bayt-20261128-recovery-v1"])
    parser.add_argument("--fresh-run-id", dest="fresh_run_ids", action="append")
    parser.add_argument("--operational-contract-version", choices=[ACTIVE_OPERATIONAL_CONTRACT_VERSION])
    parser.add_argument("--operational-run-id", dest="operational_run_ids", action="append")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        return load(args)
    except PublicationAuditError:
        log.error("publication_audit_incomplete active_release_verified=true")
        return 1
    except Exception:
        log.exception("ClickHouse Gold load failed; publication outcome requires verification")
        return 1


_ORIGINAL_TYPE_FOR = type_for
_SUPPORTED_POSTGRES_TYPE_NAMES = frozenset(
    {
        "uuid",
        "text",
        "character varying",
        "varchar",
        "character",
        "char",
        "integer",
        "int",
        "int4",
        "bigint",
        "int8",
        "smallint",
        "int2",
        "boolean",
        "bool",
        "numeric",
        "decimal",
        "real",
        "double precision",
        "date",
        "timestamp",
        "timestamp without time zone",
        "timestamp with time zone",
        "json",
        "jsonb",
    }
)


def type_for(data_type, udt_name, precision, scale):
    normalized_data_type = str(data_type).strip().lower()
    normalized_udt_name = str(udt_name).strip().lower()
    if (
        normalized_data_type not in _SUPPORTED_POSTGRES_TYPE_NAMES
        and normalized_udt_name not in _SUPPORTED_POSTGRES_TYPE_NAMES
    ):
        raise RuntimeError("unsupported PostgreSQL type mapping")
    return _ORIGINAL_TYPE_FOR(data_type, udt_name, precision, scale)


_ORIGINAL_SCHEMA = _schema


def _schema(pg, configured_schema):
    if configured_schema:
        environment = os.getenv("MATCHPOINT_ENVIRONMENT", "").strip().lower()
        if environment in {"production", "prod"} and configured_schema != "gold":
            raise RuntimeError("unapproved Gold schema for production")
        return _ORIGINAL_SCHEMA(pg, configured_schema)
    environment = os.getenv("MATCHPOINT_ENVIRONMENT", "").strip().lower()
    discovery_enabled = os.getenv("MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY", "") == "1"
    if environment not in {"development", "dev", "test"} or not discovery_enabled:
        raise RuntimeError("explicit Gold schema is required for publication")
    return _ORIGINAL_SCHEMA(pg, configured_schema)


_DIAGNOSTIC_STAGES = frozenset({
    "_connect", "_schema", "_columns", "_create_candidate_table",
    "_verify_operational_coverage", "_verify_recovery_coverage",
    "load", "validate_table_selection", "validate_release", "publish_release", "_publish_release_locked",
    "convert", "_date", "_timestamp", "build_columns", "type_for", "ddl",
    "_create_candidate_manifest_locked", "_assert_candidate_validation_locked",
    "_verify_postgres_session", "_run_failure_cleanup_preserving_original",
})
_DIAGNOSTIC_TYPES = frozenset({
    "ValueError", "TypeError", "RuntimeError", "KeyError", "OSError",
    "OperationalError", "DatabaseError", "ProgrammingError", "DataError",
    "IntegrityError", "InterfaceError", "PublicationSessionLostError",
})


def _sanitized_loader_exception(*_args, **_kwargs):
    try:
        error = sys.exc_info()[1]
        if error is None:
            log.error("loader_failed rule_id=LOADER_FAILURE")
            return
        error_type = type(error).__name__
        if error_type not in _DIAGNOSTIC_TYPES:
            error_type = "Other"
        stage = "unknown"
        line = None
        trace = error.__traceback__
        while trace is not None:
            name = trace.tb_frame.f_code.co_name
            if name in _DIAGNOSTIC_STAGES:
                stage = name
                if trace.tb_frame.f_code.co_filename == __file__ and 1 <= trace.tb_lineno <= 9999:
                    line = trace.tb_lineno
            trace = trace.tb_next
        fields = ["loader_failed", "rule_id=LOADER_FAILURE", f"stage={stage}", f"type={error_type}"]
        if line is not None:
            fields.append(f"line={line}")
        sqlstate = getattr(error, "pgcode", None) or getattr(error, "sqlstate", None)
        if isinstance(sqlstate, str) and len(sqlstate) == 5 and sqlstate.isascii() and sqlstate.isalnum():
            fields.append(f"sqlstate={sqlstate}")
        code = getattr(error, "code", None)
        if type(code) is int and 0 <= code <= 99999:
            fields.append(f"code={code}")
        log.error(" ".join(fields))
    except BaseException:
        log.error("loader_failed rule_id=LOADER_FAILURE")


log.exception = _sanitized_loader_exception


if __name__ == "__main__":
    sys.exit(main())
