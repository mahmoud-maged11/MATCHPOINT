"""Run bounded PostgreSQL-vs-ClickHouse analytical benchmarks.

Credentials are read from process environment variables so this runner never
places a password in a command-line argument or a report.
"""
from __future__ import annotations

import json
import os
import time
import uuid

import clickhouse_connect
import psycopg2


QUERIES = {
    "executive_overview": """
        SELECT count(*), count(*) FILTER (WHERE is_active),
               count(*) FILTER (WHERE is_multi_source),
               count(*) FILTER (WHERE has_disclosed_salary)
        FROM {fact}
    """,
    "type_status_matrix": """
        SELECT opportunity_type, effective_status, count(*)
        FROM {fact} GROUP BY opportunity_type, effective_status
    """,
    "source_attribution": """
        SELECT source_name, primary_canonical_opportunities,
               canonical_opportunities_contributed
        FROM {source_mart} ORDER BY source_authority_rank
    """,
    "top_skills": """
        SELECT skill_key, skill_name, canonical_opportunity_count
        FROM {skill_mart} ORDER BY canonical_opportunity_count DESC LIMIT 20
    """,
    "lifecycle_trends": """
        SELECT published_date, opportunity_type,
               sum(canonical_opportunity_count)
        FROM {trend_mart}
        GROUP BY published_date, opportunity_type
    """,
}


def run() -> int:
    pg_schema = os.environ.get("PG_GOLD_SCHEMA", "gold")
    pg_fact = f'"{pg_schema}"."fct_opportunities"'
    pg_source = f'"{pg_schema}"."mart_opportunities_by_source"'
    pg_skills = f'"{pg_schema}"."mart_skill_demand"'
    pg_trends = f'"{pg_schema}"."mart_opportunity_lifecycle_trends"'
    ch_db = os.environ["CH_DATABASE"]

    pg = psycopg2.connect(
        host=os.environ["PG_HOST"], port=int(os.environ["PG_PORT"]),
        dbname=os.environ["PG_DATABASE"], user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"], options="-c default_transaction_read_only=on",
    )
    ch = clickhouse_connect.get_client(
        host=os.environ["CH_HOST"], port=int(os.environ["CH_PORT"]),
        username=os.environ["CH_USER"], password=os.environ["CH_PASSWORD"],
        database=ch_db,
    )
    try:
        release = ch.query("SELECT release_id FROM __active_release LIMIT 1").first_row[0]
        if not release.replace("_", "").isalnum():
            raise RuntimeError("invalid active release id")
        ch_table = lambda name: f"`{ch_db}`.`{name}__release_{release}`"
        ch_fact = ch_table("fct_opportunities")
        ch_source = ch_table("mart_opportunities_by_source")
        ch_skills = ch_table("mart_skill_demand")
        ch_trends = ch_table("mart_opportunity_lifecycle_trends")
        output = []
        for name, template in QUERIES.items():
            sources = {
                "fact": pg_fact, "source_mart": pg_source,
                "skill_mart": pg_skills, "trend_mart": pg_trends,
            }
            sql = template.format(**sources)
            with pg.cursor() as cur:
                start = time.perf_counter()
                cur.execute(sql)
                rows = cur.fetchall()
                pg_ms = (time.perf_counter() - start) * 1000

            sources.update({
                "fact": ch_fact, "source_mart": ch_source,
                "skill_mart": ch_skills, "trend_mart": ch_trends,
            })
            sql = template.format(**sources)
            query_id = f"acceptance_benchmark_{name}_{uuid.uuid4().hex}"
            start = time.perf_counter()
            result = ch.query(sql, settings={"query_id": query_id})
            ch_ms = (time.perf_counter() - start) * 1000
            output.append({"query": name, "postgres_ms": round(pg_ms, 3),
                           "clickhouse_ms": round(ch_ms, 3),
                           "postgres_rows": len(rows),
                           "clickhouse_rows": len(result.result_rows)})
        print(json.dumps(output, indent=2))
        return 0
    finally:
        pg.close()
        ch.close()


if __name__ == "__main__":
    raise SystemExit(run())
