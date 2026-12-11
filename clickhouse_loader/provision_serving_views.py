"""Provision immutable release-pinned analytical serving views."""

import argparse
import os
import re
from datetime import datetime, timezone

import serving_views as serving

ISOLATED_SOURCE = "mp_airflow_v3_4a0fb968caaf"
ISOLATED_POSTGRES = "mp_airflow_v3_1b984359495b"


def provision_isolated_active_views(pg, ch, database, release):
    """Install missing serving aliases for the isolated first publication."""
    from gold_loader import (
        _assert_release_tables_available,
        _publication_lock,
        _verify_postgres_session,
        assert_expected_active_release,
    )

    if database != ISOLATED_SOURCE:
        raise ValueError("Unexpected isolated ClickHouse database")
    with pg.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_setting('transaction_read_only')")
        if cursor.fetchone() != (ISOLATED_POSTGRES, "on"):
            raise ValueError("Unexpected isolated PostgreSQL session")

    quote = serving.identifier
    with _publication_lock(pg):
        _verify_postgres_session(pg)
        assert_expected_active_release(ch, database, release)
        _assert_release_tables_available(ch, database, release)
        definitions = serving.build_serving_definitions(ch, database, release, datetime.now(timezone.utc))
        contract = serving.load_contract()
        if set(definitions) != set(contract):
            raise ValueError("Incomplete serving definitions")
        names = ch.query(
            "SELECT name FROM system.tables WHERE database={db:String}",
            parameters={"db": database},
        ).result_rows
        if set(definitions) & {name for name, in names}:
            raise ValueError("Serving aliases already exist and require reconciliation")
        for name, sql in definitions.items():
            _verify_postgres_session(pg)
            assert_expected_active_release(ch, database, release)
            relation = f"{quote(database)}.{quote(name)}"
            ch.command(f"CREATE VIEW {relation} AS {sql}")
            if list(ch.query(f"SELECT * FROM {relation} LIMIT 0").column_names) != list(contract[name]):
                raise ValueError("Serving schema mismatch")
            if ch.query(f"SELECT count() FROM {relation}").first_row != ch.query(
                f"SELECT count() FROM ({sql})"
            ).first_row:
                raise ValueError("Serving row count mismatch")
        assert_expected_active_release(ch, database, release)


def validate_serving_destination(database):
    if not re.fullmatch(
        r"ws03p02_serving(?:_retry_[a-f0-9]{32})?",
        database,
    ):
        raise ValueError("Unexpected acceptance destination")


def _provision_locked(pg, ch, source_db, serving_db, release):
    if source_db != "ws03p01_accept":
        raise ValueError("Unexpected acceptance source")

    validate_serving_destination(serving_db)

    if source_db == serving_db:
        raise ValueError("Serving isolation required")

    q = serving.identifier
    q(release)

    pointer_sql = (
        f"SELECT * FROM {q(source_db)}.`__active_release`"
    )

    before = ch.query(pointer_sql).result_rows

    if len(before) != 1 or before[0][0] != release:
        raise ValueError("Active release mismatch")

    from gold_loader import GOLD_TABLES, _verify_postgres_session

    _verify_postgres_session(pg)

    protected = ch.query(
        "SELECT name FROM system.tables "
        "WHERE database={db:String} ORDER BY name",
        parameters={"db": source_db},
    ).result_rows

    protected_names = {row[0] for row in protected}

    required = {
        table + "__release_" + release
        for table in GOLD_TABLES
    }

    if len(required) != 20 or not required <= protected_names:
        raise ValueError("Incomplete release artifacts")

    print("RELEASE_ARTIFACTS_VERIFIED=20/20")

    exists = ch.query(
        "SELECT count() FROM system.databases "
        "WHERE name={db:String}",
        parameters={"db": serving_db},
    ).result_rows[0][0]

    if exists:
        raise ValueError("Serving destination already exists")

    definitions = serving.build_serving_definitions(
        ch, source_db, release, datetime.now(timezone.utc)
    )

    if len(definitions) != 15:
        raise ValueError("Incomplete serving definitions")

    if ch.query(pointer_sql).result_rows != before:
        raise ValueError("Release changed before provisioning")

    created = []
    database_created = False

    try:
        _verify_postgres_session(pg)
        ch.command(
            f"CREATE DATABASE {q(serving_db)} ENGINE = Atomic"
        )

        database_created = True

        for view, sql in definitions.items():
            name = view + "__release_" + release

            if ch.query(pointer_sql).result_rows != before:
                raise ValueError("Release changed during provisioning")

            _verify_postgres_session(pg)
            ch.command(
                f"CREATE VIEW {q(serving_db)}.{q(name)} "
                f"AS {sql}"
            )

            created.append(name)

        contract = serving.load_contract()
        verified = 0

        for view, columns in contract.items():
            name = view + "__release_" + release
            physical = f"{q(serving_db)}.{q(name)}"

            result = ch.query(
                f"SELECT * FROM {physical} LIMIT 0"
            )

            if list(result.column_names) != list(columns):
                raise ValueError("Serving schema mismatch")

            rows = ch.query(
                f"SELECT count() FROM {physical}"
            ).result_rows[0][0]

            expected = ch.query(
                f"SELECT count() FROM ({definitions[view]})"
            ).result_rows[0][0]

            if rows != expected:
                raise ValueError("Serving row count mismatch")

            verified += 1

            print(
                f"VIEW={view} COLUMNS={len(columns)} "
                f"ROWS={rows} STATUS=PASSED"
            )

        objects = ch.query(
            "SELECT name, engine FROM system.tables "
            "WHERE database={db:String}",
            parameters={"db": serving_db},
        ).result_rows

        if len(objects) != 15:
            raise ValueError("Unexpected serving object count")

        if any(engine != "View" for _, engine in objects):
            raise ValueError("Unexpected serving object type")

        if {name for name, _ in objects} != set(created):
            raise ValueError("Unexpected serving object identity")

        if ch.query(pointer_sql).result_rows != before:
            raise ValueError("Active release changed")

        after = ch.query(
            "SELECT name FROM system.tables "
            "WHERE database={db:String} ORDER BY name",
            parameters={"db": source_db},
        ).result_rows

        if after != protected:
            raise ValueError("Protected source inventory changed")

        print(f"SERVING_VIEWS_CREATED={len(created)}/15")
        print(f"SERVING_VIEWS_VERIFIED={verified}/15")
        print("SERVING_DATABASE_ISOLATED=True")
        print("SOURCE_OBJECT_INVENTORY_UNCHANGED=PASSED")
        print("ACTIVE_RELEASE_UNCHANGED=PASSED")
        print("SOURCE_DATA_WRITES=False")
        print("SERVING_DDL_EXECUTED=True")

    except Exception:
        print(f"PARTIAL_VIEWS_CREATED={len(created)}")
        print(f"SERVING_DATABASE_CREATED={database_created}")
        print("MANUAL_RECONCILIATION_REQUIRED=True")
        raise


def provision(pg, ch, source_db, serving_db, release):
    from gold_loader import (
        _publication_lock,
        _verify_postgres_session,
    )

    with _publication_lock(pg):
        _verify_postgres_session(pg)

        result = _provision_locked(
            pg, ch, source_db, serving_db, release
        )

        _verify_postgres_session(pg)

        return result


def main():
    from gold_loader import _connect

    parser = argparse.ArgumentParser()
    parser.add_argument("--release-id")
    args = parser.parse_args()
    source_db = os.environ["CH_DATABASE"]
    release = args.release_id or os.environ["ACCEPTANCE_RELEASE"]

    if source_db == ISOLATED_SOURCE:
        if (
            os.environ.get("MATCHPOINT_ENVIRONMENT") != "production"
            or os.environ.get("PG_DATABASE") != ISOLATED_POSTGRES
            or os.environ.get("PG_HOST") != "mp-downstream-pg-1b984359495b4a0fb968caaff605b79f"
            or os.environ.get("CH_HOST") != "mp-downstream-ch-1b984359495b4a0fb968caaff605b79f"
            or not args.release_id
        ):
            raise ValueError("Unexpected isolated serving configuration")
        pg, ch = _connect()
        try:
            provision_isolated_active_views(pg, ch, source_db, release)
        finally:
            try:
                ch.close()
            finally:
                pg.close()
        return

    serving_db = os.environ["SERVING_DATABASE"]
    if os.environ.get("MATCHPOINT_ENVIRONMENT") != "acceptance":
        raise ValueError("Acceptance environment required")

    if os.environ.get("PG_DATABASE") != "mp_ws03_p01_accept":
        raise ValueError("Unexpected PostgreSQL database")

    if source_db != "ws03p01_accept":
        raise ValueError("Unexpected ClickHouse database")

    validate_serving_destination(serving_db)

    pg, ch = _connect()

    try:
        with pg.cursor() as cur:
            cur.execute(
                "SELECT current_database(), "
                "current_setting('transaction_read_only')"
            )

            if cur.fetchone() != (
                "mp_ws03_p01_accept", "on"
            ):
                raise ValueError("PostgreSQL identity mismatch")

        provision(
            pg, ch, source_db, serving_db, release
        )

    finally:
        try:
            ch.close()
        finally:
            pg.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        raise SystemExit(1)
