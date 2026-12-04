"""Apply the PostgreSQL warehouse migrations once, tracking completed versions."""

from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg2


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


if __name__ == "__main__":
    main()
