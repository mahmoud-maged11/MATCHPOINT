"""Apply the PostgreSQL warehouse migrations once, tracking completed versions."""

from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg2



def verify_identity_migrations(cursor, applied_versions):
    if "008" in applied_versions:
        cursor.execute(
            """
            SELECT pg_get_constraintdef(oid)
            FROM pg_constraint
            WHERE conrelid = 'bronze.source_listings'::regclass
              AND conname = 'source_listings_opportunity_type_check'
              AND convalidated
              AND contype = 'c'
            """
        )
        row = cursor.fetchone()

        if row is None or "'grant'" not in row[0]:
            raise RuntimeError(
                "MIGRATION_REGISTRY_SCHEMA_MISMATCH_008"
            )

    expected = {
        "009": (
            "chk_source_id_byte_length",
            "chk_source_id_boundary_whitespace",
        ),
        "010": (
            "chk_published_at_precision_consistency",
            "chk_deadline_precision_consistency",
        ),
    }

    for version, constraints in expected.items():
        if version not in applied_versions:
            continue

        cursor.execute(
            """
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'bronze.source_listings'::regclass
              AND convalidated
              AND contype = 'c'
              AND conname = ANY(%s)
            """,
            (list(constraints),),
        )

        actual = {row[0] for row in cursor.fetchall()}

        if actual != set(constraints):
            raise RuntimeError(
                f"MIGRATION_REGISTRY_SCHEMA_MISMATCH_{version}"
            )


def main() -> None:
    migrations_dir = Path("/app/migrations")
    connection = psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "postgres"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "matchpoint"),
        user=os.environ.get("POSTGRES_USER", "matchpoint"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.matchpoint_schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        connection.commit()

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT version FROM public.matchpoint_schema_migrations"
            )
            applied_versions = {row[0] for row in cursor.fetchall()}
            verify_identity_migrations(cursor, applied_versions)
        connection.commit()

        for migration_path in sorted(migrations_dir.glob("*.sql")):
            version = migration_path.name.split("_", maxsplit=1)[0]
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM public.matchpoint_schema_migrations WHERE version = %s",
                    (version,),
                )
                already_applied = cursor.fetchone() is not None
            connection.commit()
            if already_applied:
                print(f"Warehouse migration {version} already applied; skipping.")
                continue

            sql = migration_path.read_text(encoding="utf-8-sig")
            sql = re.sub(r"(?im)^\s*(?:BEGIN|COMMIT)\s*;\s*$", "", sql)
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute(sql)
                    cursor.execute(
                        "INSERT INTO public.matchpoint_schema_migrations (version) VALUES (%s)",
                        (version,),
                    )
            print(f"Applied warehouse migration {version}.")
    finally:
        connection.close()


def verify_only():
    migrations = Path("/app/migrations")
    required = {
        p.name.split("_", 1)[0]
        for p in migrations.glob("*.sql")
    }
    if not required:
        raise RuntimeError("MIGRATION_FILES_MISSING")

    connection = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ["POSTGRES_PORT"]),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )
    try:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT version FROM public.matchpoint_schema_migrations"
            )
            applied = {row[0] for row in cursor.fetchall()}
            if not required.issubset(applied):
                raise RuntimeError("REQUIRED_MIGRATIONS_MISSING")
        print("Warehouse migrations verified.")
    finally:
        connection.close()


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--verify-only"]:
        verify_only()
    elif not sys.argv[1:]:
        main()
    else:
        raise SystemExit("Unsupported bootstrap arguments")
