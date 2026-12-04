"""Compare representative analytical KPI outputs across the accepted pair."""
from __future__ import annotations

import json
import os

import clickhouse_connect
import psycopg2


def run() -> int:
    schema = os.environ.get("PG_GOLD_SCHEMA", "gold")
    pg = psycopg2.connect(host=os.environ["PG_HOST"], port=os.environ["PG_PORT"], dbname=os.environ["PG_DATABASE"], user=os.environ["PG_USER"], password=os.environ["PG_PASSWORD"], options="-c default_transaction_read_only=on")
    ch = clickhouse_connect.get_client(host=os.environ["CH_HOST"], port=int(os.environ["CH_PORT"]), username=os.environ["CH_USER"], password=os.environ["CH_PASSWORD"], database=os.environ["CH_DATABASE"])
    try:
        release = ch.query("SELECT release_id FROM __active_release LIMIT 1").first_row[0]
        def ct(name: str) -> str: return f"`{os.environ['CH_DATABASE']}`.`{name}__release_{release}`"
        cases = [
            ("executive", f"SELECT count(*), count(*) FILTER (WHERE is_active), count(*) FILTER (WHERE is_expired), count(*) FILTER (WHERE is_closed), count(*) FILTER (WHERE is_unknown_status), count(*) FILTER (WHERE is_multi_source), count(*) FILTER (WHERE has_disclosed_salary), coalesce(sum(source_count), 0) FROM {schema}.fct_opportunities", f"SELECT count(), countIf(is_active), countIf(is_expired), countIf(is_closed), countIf(is_unknown_status), countIf(is_multi_source), countIf(has_disclosed_salary), sum(source_count) FROM {ct('fct_opportunities')}"),
            ("sources", f"SELECT source_name, total_source_listings, canonical_opportunities_contributed, primary_canonical_opportunities FROM {schema}.mart_opportunities_by_source ORDER BY source_authority_rank", f"SELECT source_name, total_source_listings, canonical_opportunities_contributed, primary_canonical_opportunities FROM {ct('mart_opportunities_by_source')} ORDER BY source_authority_rank"),
            ("skills", f"SELECT skill_key, skill_name, canonical_opportunity_count, active_opportunity_count FROM {schema}.mart_skill_demand ORDER BY canonical_opportunity_count DESC, skill_name ASC LIMIT 20", f"SELECT skill_key, skill_name, canonical_opportunity_count, active_opportunity_count FROM {ct('mart_skill_demand')} ORDER BY canonical_opportunity_count DESC, skill_name ASC LIMIT 20"),
            ("lifecycle", f"SELECT published_date, opportunity_type, canonical_opportunity_count, multi_source_opportunity_count, disclosed_salary_opportunity_count FROM {schema}.mart_opportunity_lifecycle_trends ORDER BY published_date, opportunity_type, effective_status", f"SELECT published_date, opportunity_type, canonical_opportunity_count, multi_source_opportunity_count, disclosed_salary_opportunity_count FROM {ct('mart_opportunity_lifecycle_trends')} ORDER BY published_date, opportunity_type, effective_status"),
        ]
        report = []
        for name, pg_sql, ch_sql in cases:
            with pg.cursor() as cur:
                cur.execute(pg_sql); left = cur.fetchall()
            right = ch.query(ch_sql).result_rows
            equal = len(left) == len(right) and all(tuple(str(v) for v in a) == tuple(str(v) for v in b) for a, b in zip(left, right))
            item = {"kpi": name, "postgres_rows": len(left), "clickhouse_rows": len(right), "equal": equal}
            if not equal:
                for index, (a, b) in enumerate(zip(left, right)):
                    if tuple(str(v) for v in a) != tuple(str(v) for v in b):
                        item["first_mismatch"] = {"row": index, "postgres": [str(v) for v in a], "clickhouse": [str(v) for v in b], "postgres_types": [type(v).__name__ for v in a], "clickhouse_types": [type(v).__name__ for v in b]}
                        break
            report.append(item)
        print(json.dumps({"release_id": release, "checks": report, "all_equal": all(x["equal"] for x in report)}, indent=2))
        return 0 if all(x["equal"] for x in report) else 1
    finally:
        pg.close(); ch.close()


if __name__ == "__main__":
    raise SystemExit(run())
