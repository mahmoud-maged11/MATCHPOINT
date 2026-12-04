"""Bounded all-table fingerprint audit for existing acceptance shadows."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

from gold_loader import GOLD_TABLES, SORT_KEYS, _columns, _connect, _schema, build_columns, convert, normalize_value, q, qpg, row_fingerprint


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    pg, ch = _connect()
    database = __import__("os").environ["CH_DATABASE"]
    release = __import__("os").environ.get("CH_RELEASE", "all_tables_diag_20261130")
    schema = None
    root_causes: Counter[str] = Counter()
    table_failures = 0
    try:
        with pg.cursor() as cur:
            schema = _schema(cur, __import__("os").environ.get("PG_GOLD_SCHEMA"))
        for table in GOLD_TABLES:
            shadow = f"{table}__release_{release}"
            raw = _columns(pg.cursor(), schema, table)
            names = [row[0] for row in raw]
            columns = build_columns(raw, table)
            keys = SORT_KEYS[table]
            key_indexes = [names.index(key) for key in keys]
            with pg.cursor() as cur:
                cur.execute(f"SELECT {', '.join(qpg(n) for n in names)} FROM {qpg(schema)}.{qpg(table)}")
                pg_rows = [tuple(convert(value, spec[1], spec[2], spec[0]) for value, spec in zip(row, raw)) for row in cur.fetchall()]
            ch_rows = ch.query(f"SELECT {', '.join(q(n) for n in names)} FROM {q(database)}.{q(shadow)}").result_rows
            pg_map = {tuple(normalize_value(row[i]) for i in key_indexes): row for row in pg_rows}
            ch_map = {tuple(normalize_value(row[i]) for i in key_indexes): row for row in ch_rows}
            mismatches = []
            for key in sorted(set(pg_map) | set(ch_map)):
                pg_row, ch_row = pg_map.get(key), ch_map.get(key)
                if pg_row is None or ch_row is None:
                    mismatches.append({"key": key, "kind": "missing_row"})
                    root_causes["missing_row"] += 1
                    continue
                pg_hash, ch_hash = row_fingerprint(pg_row), row_fingerprint(ch_row)
                if pg_hash == ch_hash:
                    continue
                fields = []
                for name, pg_value, ch_value, column in zip(names, pg_row, ch_row, columns):
                    if normalize_value(pg_value) != normalize_value(ch_value) or type(pg_value) is not type(ch_value):
                        cause = "timestamp" if "DateTime64" in column.ch_type else "numeric" if "Decimal" in column.ch_type else "other"
                        root_causes[cause] += 1
                        fields.append({"column": name, "cause": cause, "pg_type": type(pg_value).__name__, "ch_type": type(ch_value).__name__,
                                       "pg": repr(pg_value)[:100], "ch": repr(ch_value)[:100]})
                mismatches.append({"key": key, "fields": fields[:8]})
            if mismatches:
                table_failures += 1
                print(json.dumps({"table": table, "pg_rows": len(pg_rows), "ch_rows": len(ch_rows), "mismatch_count": len(mismatches),
                                  "samples": mismatches[:3]}, ensure_ascii=False, separators=(",", ":")))
        print(json.dumps({"tables_with_mismatches": table_failures, "root_causes": root_causes}, default=dict, separators=(",", ":")))
        return 1 if table_failures else 0
    finally:
        pg.rollback()
        pg.close()


if __name__ == "__main__":
    raise SystemExit(main())
