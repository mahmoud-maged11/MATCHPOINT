"""Print field-level differences for one failed shadow-table validation."""
from __future__ import annotations

import os
import json
import sys
import psycopg2
import clickhouse_connect

from gold_loader import SORT_KEYS, convert, normalize_value, row_fingerprint


def required(name: str, *aliases: str) -> str:
    for candidate in (name, *aliases):
        value = os.environ.get(candidate)
        if value:
            return value
    raise RuntimeError(f"missing required environment variable: {name}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    table = os.environ.get("CH_TABLE", "dim_sources")
    shadow = os.environ.get("CH_SHADOW", f"{table}__release_final_20261130_microseconds_fixed")
    pg = psycopg2.connect(host=required("PG_HOST"), port=int(required("PG_PORT")),
                          dbname=required("PG_DATABASE", "POSTGRES_DB"), user=required("PG_USER"),
                          password=os.environ["PG_PASSWORD"])
    pg.set_session(readonly=True)
    with pg.cursor() as cur:
        cur.execute("""SELECT column_name, data_type, udt_name, numeric_precision, numeric_scale
                       FROM information_schema.columns
                       WHERE table_schema='gold' AND table_name=%s ORDER BY ordinal_position""", (table,))
        raw = cur.fetchall()
        names = [row[0] for row in raw]
        quoted = ",".join('"' + name.replace('"', '""') + '"' for name in names)
        cur.execute(f"SELECT {quoted} FROM gold.{table} ORDER BY {quoted.split(',')[0]}")
        pg_rows = [tuple(convert(value, spec[1], spec[2], spec[0]) for value, spec in zip(row, raw))
                   for row in cur.fetchall()]
    ch = clickhouse_connect.get_client(host=required("CH_HOST"), port=int(required("CH_PORT")),
                                       username=required("CH_USER"), password=os.environ["CH_PASSWORD"])
    database = required("CH_DATABASE", "CLICKHOUSE_DB")
    ddl = ch.query("SELECT create_table_query FROM system.tables WHERE database={db:String} AND name={table:String}",
                   parameters={"db": database, "table": shadow}).first_row[0]
    print(f"shadow={shadow}")
    print(f"ddl={ddl}")
    ch_rows = ch.query(
        f"SELECT {','.join('`' + name + '`' for name in names)} FROM `{database}`.`{shadow}` ORDER BY `{names[0]}`"
    ).result_rows
    timestamp_names = [row[0] for row in raw if row[1].startswith("timestamp")]
    serial_names = [names[0], *timestamp_names]
    serialized = ch.query(
        f"SELECT {','.join('toString(`' + name + '`)' for name in serial_names)} FROM `{database}`.`{shadow}` ORDER BY `{names[0]}`"
    ).result_rows
    key_indexes = [names.index(name) for name in SORT_KEYS[table]]
    pg_map = {tuple(normalize_value(row[index]) for index in key_indexes): row for row in pg_rows}
    ch_map = {tuple(normalize_value(row[index]) for index in key_indexes): row for row in ch_rows}
    serial_map = {row[0]: row for row in serialized}
    print(f"columns={names}")
    print(f"business_keys={SORT_KEYS[table]}")
    print(f"row_counts pg={len(pg_rows)} ch={len(ch_rows)}")
    for business_key in sorted(set(pg_map) | set(ch_map)):
        pg_row = pg_map.get(business_key)
        ch_row = ch_map.get(business_key)
        if pg_row is None or ch_row is None:
            print(f"business_key={business_key!r} missing_pg={pg_row is None} missing_ch={ch_row is None}")
            continue
        differences = [(name, pg_value, ch_value) for name, pg_value, ch_value in zip(names, pg_row, ch_row)
                       if pg_value != ch_value or type(pg_value) is not type(ch_value)]
        pg_fingerprint = row_fingerprint(pg_row)
        ch_fingerprint = row_fingerprint(ch_row)
        if pg_fingerprint == ch_fingerprint:
            continue
        print(f"business_key={business_key!r}")
        for name, pg_value, ch_value in differences:
            print(f"  {name}: pg={pg_value!r} ({type(pg_value).__name__}) ch={ch_value!r} ({type(ch_value).__name__})")
        print(f"  serialized_ch={serial_map.get(business_key[0])!r}")
        samples = []
        for name, pg_value, ch_value in differences:
            samples.append({"column": name, "pg_type": type(pg_value).__name__, "ch_type": type(ch_value).__name__,
                            "pg": repr(pg_value)[:120], "ch": repr(ch_value)[:120]})
        print(f"  mismatch_columns={json.dumps(samples, ensure_ascii=False, separators=(',', ':'))}")
        print(f"  fingerprints pg={pg_fingerprint} ch={ch_fingerprint}")


if __name__ == "__main__":
    main()
