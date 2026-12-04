"""Verify publisher serialization using PostgreSQL session advisory locks."""
from __future__ import annotations

import os

import psycopg2


def main() -> int:
    args = dict(host=os.environ["PG_HOST"], port=os.environ["PG_PORT"], dbname=os.environ["PG_DATABASE"], user=os.environ["PG_USER"], password=os.environ["PG_PASSWORD"], options="-c default_transaction_read_only=on")
    first = psycopg2.connect(**args)
    second = psycopg2.connect(**args)
    try:
        with first.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(hashtext(%s))", ("matchpoint.clickhouse.gold.publication",))
            assert cursor.fetchone()[0] is True
        with second.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(hashtext(%s))", ("matchpoint.clickhouse.gold.publication",))
            assert cursor.fetchone()[0] is False
        print("advisory_lock: first publisher acquired; concurrent publisher rejected")
        return 0
    finally:
        first.close()
        second.close()


if __name__ == "__main__":
    raise SystemExit(main())
