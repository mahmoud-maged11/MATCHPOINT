"""Read-only bounded release integrity audit for isolated acceptance."""

import argparse
import logging
import os
import re
import sys

import gold_loader as loader


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", required=True)
    parser.add_argument("--expected-pg-database", required=True)
    parser.add_argument("--expected-ch-database", required=True)
    args = parser.parse_args()

    logging.disable(logging.CRITICAL)

    pg = None
    ch = None

    try:
        if not re.fullmatch(r"[A-Za-z0-9_]+", args.release):
            raise ValueError("Invalid release ID")

        if os.environ.get("MATCHPOINT_ENVIRONMENT") != "acceptance":
            raise RuntimeError("Acceptance environment required")

        if not re.fullmatch(r"mp_ws[0-9]+_p[0-9]+_accept",
                            args.expected_pg_database):
            raise RuntimeError("Isolated PostgreSQL database required")

        if not re.fullmatch(r"ws[0-9]+p[0-9]+_accept",
                            args.expected_ch_database):
            raise RuntimeError("Isolated ClickHouse database required")

        if os.environ.get("PG_DATABASE") != args.expected_pg_database:
            raise RuntimeError("PostgreSQL target mismatch")

        if os.environ.get("CH_DATABASE") != args.expected_ch_database:
            raise RuntimeError("ClickHouse target mismatch")

        if os.environ.get("PG_GOLD_SCHEMA") != "gold":
            raise RuntimeError("Explicit Gold schema required")

        pg, ch = loader._connect()

        with pg.cursor() as cur:
            cur.execute("""
                SELECT current_database(),
                       current_setting('transaction_read_only')
            """)
            if cur.fetchone() != (args.expected_pg_database, "on"):
                raise RuntimeError("Read-only PostgreSQL guard failed")

        database = args.expected_ch_database
        suffix = loader._candidate_suffix(args.release)

        total = 0
        passed = 0

        for table in loader.GOLD_TABLES:
            with pg.cursor() as cur:
                raw = loader._columns(cur, "gold", table)

            if not raw:
                raise RuntimeError("Gold schema unavailable")

            columns = loader.build_columns(raw, table)

            result = loader.validate_release(
                pg, ch, database, "gold", table,
                columns, raw, table + suffix, 1000
            )

            total += result["rows"]
            passed += 1

            print(
                f"TABLE={table} ROWS={result['rows']} "
                "INTEGRITY=PASSED",
                flush=True
            )

        print(f"TABLES_VALIDATED={passed}/{len(loader.GOLD_TABLES)}")
        print(f"TOTAL_ROWS={total}")
        print("RELEASE_INTEGRITY=PASSED")
        return 0

    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        print("RELEASE_INTEGRITY=FAILED")
        return 1

    finally:
        if pg is not None:
            pg.close()
        if ch is not None:
            ch.close()


if __name__ == "__main__":
    sys.exit(main())
