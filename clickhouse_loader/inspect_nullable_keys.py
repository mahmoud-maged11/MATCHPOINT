"""Read-only audit of all physical sorting-key definitions."""
from __future__ import annotations

import os

import psycopg2

from gold_loader import GOLD_TABLES, ORDER_BY, SORT_KEYS, build_columns


def main() -> int:
    connection = psycopg2.connect(
        host=os.environ["PG_HOST"], port=os.environ["PG_PORT"],
        dbname=os.environ["PG_DATABASE"], user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        options="-c default_transaction_read_only=on",
    )
    try:
        with connection.cursor() as cursor:
            for table in GOLD_TABLES:
                cursor.execute(
                    "SELECT column_name, data_type, udt_name, numeric_precision, numeric_scale "
                    "FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                    "ORDER BY ordinal_position",
                    (os.environ["PG_GOLD_SCHEMA"], table),
                )
                raw_columns = cursor.fetchall()
                columns = {column.name: column for column in build_columns(raw_columns, table)}
                expressions = ORDER_BY.get(table, SORT_KEYS.get(table, []))
                resolved = []
                for expression in expressions:
                    if "(" in expression:
                        resolved.append((expression, "expression; nullable-key setting required"))
                    else:
                        column = columns[expression]
                        resolved.append((expression, column.ch_type, column.ch_type.startswith("Nullable(")))
                print(f"{table}: {resolved}")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
