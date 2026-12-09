"""Read-only PostgreSQL and ClickHouse serving reconciliation."""

import os
import math
from decimal import Decimal
from datetime import timezone

import psycopg2
import clickhouse_connect
import serving_views as serving


def compare(name, expected, actual):
    if expected is None or actual is None:
        passed = expected is None and actual is None

    elif isinstance(expected, (int, float, Decimal)):
        passed = math.isclose(
            float(expected),
            float(actual),
            rel_tol=1e-10,
            abs_tol=1e-10,
        )

    elif hasattr(expected, "tzinfo"):
        if expected.tzinfo is None:
            expected = expected.replace(tzinfo=timezone.utc)

        if actual.tzinfo is None:
            actual = actual.replace(tzinfo=timezone.utc)

        passed = expected == actual

    else:
        passed = expected == actual

    print(f"CHECK={name} STATUS={'PASSED' if passed else 'FAILED'}")

    return passed


def main():
    pg_db = os.environ["PG_DATABASE"]
    ch_db = os.environ["CH_DATABASE"]
    serving_db = os.environ["SERVING_DATABASE"]
    release = os.environ["ACCEPTANCE_RELEASE"]

    assert pg_db == "mp_ws03_p01_accept"
    assert ch_db == "ws03p01_accept"
    assert serving_db == "ws03p02_serving"

    q = serving.identifier
    q(release)

    def view(name):
        return (
            f"{q(serving_db)}."
            f"{q(name + '__release_' + release)}"
        )

    pg = psycopg2.connect(
        host=os.environ["PG_HOST"],
        port=int(os.environ["PG_PORT"]),
        dbname=pg_db,
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
    )

    pg.set_session(
        readonly=True,
        isolation_level="REPEATABLE READ",
        autocommit=False,
    )

    ch = None

    try:
        ch = clickhouse_connect.get_client(
            host=os.environ["CH_HOST"],
            port=int(os.environ["CH_PORT"]),
            username=os.environ["CH_USER"],
            password=os.environ["CH_PASSWORD"],
            database=ch_db,
            settings={"readonly": 1},
        )

        cur = pg.cursor()

        cur.execute(
            "SELECT current_database(), "
            "current_setting('transaction_read_only')"
        )

        assert cur.fetchone() == (pg_db, "on")

        pointer_sql = (
            f"SELECT * FROM {q(ch_db)}.`__active_release`"
        )

        pointer = ch.query(pointer_sql).result_rows

        assert len(pointer) == 1
        assert pointer[0][0] == release

        print("DATABASE_IDENTITY_GUARD=PASSED")
        print("READ_ONLY_GUARD=PASSED")

        checks = []

        cur.execute("""
            SELECT
                count(*) AS total_canonical_opportunities,
                count(*) FILTER (
                    WHERE is_active AND is_operationally_eligible
                ) AS active_opportunities,
                count(*) FILTER (
                    WHERE is_active AND NOT is_operationally_eligible
                ) AS historical_only_active_opportunities,
                count(*) FILTER (
                    WHERE is_expired
                ) AS expired_opportunities,
                count(*) FILTER (
                    WHERE is_closed
                ) AS closed_opportunities,
                count(*) FILTER (
                    WHERE is_unknown_status
                ) AS unknown_status_opportunities,
                count(*) FILTER (
                    WHERE is_multi_source
                ) AS multi_source_opportunities,
                round(
                    count(*) FILTER (
                        WHERE is_multi_source
                    )::numeric / nullif(count(*), 0), 4
                ) AS deduplication_overlap_rate,
                count(*) FILTER (
                    WHERE has_disclosed_salary
                ) AS disclosed_salary_opportunities,
                round(
                    count(*) FILTER (
                        WHERE has_disclosed_salary
                    )::numeric / nullif(count(*), 0), 4
                ) AS salary_disclosure_rate,
                (
                    SELECT count(*)
                    FROM gold.fct_opportunity_sources mappings
                    JOIN gold.dim_sources policy USING (source_name)
                    WHERE policy.is_analytics_eligible
                ) AS total_accepted_source_listings,
                max(latest_collected_at)
                    AS latest_collection_timestamp_utc
            FROM gold.fct_opportunities
            WHERE is_analytics_eligible
        """)

        expected = dict(zip(
            [item.name for item in cur.description],
            cur.fetchone(),
        ))

        result = ch.query(
            f"SELECT * FROM {view('vw_kpi_executive_summary')}"
        )

        assert len(result.result_rows) == 1

        actual = dict(zip(
            result.column_names,
            result.result_rows[0],
        ))

        assert set(expected) == set(actual)

        for name, value in expected.items():
            checks.append(compare(name, value, actual[name]))

        print(f"EXECUTIVE_KPIS_CHECKED={len(expected)}")

        cur.execute("""
            SELECT
                count(*),
                count(*) FILTER (WHERE is_active_collection),
                count(*) FILTER (
                    WHERE is_current_opportunity_eligible
                ),
                sum(active_collection_unit_count)
            FROM gold.dim_sources
            WHERE is_analytics_eligible
        """)

        pg_sources = cur.fetchone()

        ch_sources = ch.query(f"""
            SELECT
                count(),
                countIf(is_active_collection),
                countIf(is_current_opportunity_eligible),
                sum(active_collection_unit_count)
            FROM {view('vw_dim_sources')}
        """).result_rows[0]

        for name, expected_value, actual_value in zip(
            (
                "total_sources",
                "active_collection_sources",
                "eligible_sources",
                "active_collection_units",
            ),
            pg_sources,
            ch_sources,
        ):
            checks.append(
                compare(name, expected_value, actual_value)
            )

        checks.append(compare(
            "active_source_policy", 5, ch_sources[1]
        ))

        checks.append(compare(
            "active_unit_policy", 6, ch_sources[3]
        ))

        cur.execute("""
            SELECT count(*)
            FROM gold.dim_sources
            WHERE lower(source_name) IN (
                'bayt', 'un_volunteers'
            )
            AND (
                is_active_collection
                OR is_current_opportunity_eligible
                OR is_analytics_eligible
            )
        """)

        checks.append(compare(
            "historical_source_exclusion_pg",
            0, cur.fetchone()[0],
        ))

        excluded = ch.query(f"""
            SELECT count()
            FROM {view('vw_dim_sources')}
            WHERE lower(source_name) IN (
                'bayt', 'un_volunteers'
            )
            AND (
                is_active_collection
                OR is_current_opportunity_eligible
                OR is_analytics_eligible
            )
        """).result_rows[0][0]

        checks.append(compare(
            "historical_source_exclusion_ch", 0, excluded
        ))

        cur.execute("""
            SELECT
                currency,
                salary_period,
                count(*),
                percentile_cont(0.5)
                    WITHIN GROUP (ORDER BY salary_midpoint)
            FROM gold.fct_opportunities
            WHERE is_active
              AND is_operationally_eligible
              AND salary_midpoint IS NOT NULL
              AND nullif(btrim(currency), '') IS NOT NULL
              AND nullif(btrim(salary_period), '') IS NOT NULL
            GROUP BY currency, salary_period
        """)

        pg_salary = {
            (currency, period): (count, median)
            for currency, period, count, median in cur.fetchall()
        }

        ch_salary = {
            (currency, period): (count, median)
            for currency, period, count, median in ch.query(f"""
                SELECT
                    currency,
                    salary_period,
                    count(),
                    quantileExactInclusive(0.5)(
                        toFloat64(salary_midpoint)
                    )
                FROM {view('vw_fct_opportunities')}
                WHERE is_active
                  AND is_operationally_eligible
                  AND salary_midpoint IS NOT NULL
                  AND notEmpty(trimBoth(currency))
                  AND notEmpty(trimBoth(salary_period))
                GROUP BY currency, salary_period
            """).result_rows
        }

        checks.append(compare(
            "salary_group_identity",
            set(pg_salary),
            set(ch_salary),
        ))

        for index, key in enumerate(
            sorted(set(pg_salary) & set(ch_salary)), 1
        ):
            checks.append(compare(
                f"salary_group_{index}_count",
                pg_salary[key][0],
                ch_salary[key][0],
            ))

            checks.append(compare(
                f"salary_group_{index}_median",
                pg_salary[key][1],
                ch_salary[key][1],
            ))

        print(f"SALARY_GROUPS_VERIFIED={len(pg_salary)}")
        print("SALARY_CURRENCY_PERIOD_ISOLATION=ENFORCED")

        if not pg_salary:
            print("SALARY_MEDIAN_DATA_COVERAGE=EMPTY")
        else:
            print("SALARY_MEDIAN_DATA_COVERAGE=NONEMPTY")

        cur.execute("""
            SELECT count(*), count(DISTINCT opportunity_id)
            FROM gold.fct_opportunities
            WHERE is_analytics_eligible
        """)

        pg_identity = cur.fetchone()

        ch_identity = ch.query(f"""
            SELECT count(), uniqExact(opportunity_id)
            FROM {view('vw_fct_opportunities')}
        """).result_rows[0]

        checks.append(compare(
            "canonical_row_count",
            pg_identity[0], ch_identity[0],
        ))

        checks.append(compare(
            "canonical_unique_identity",
            pg_identity[1], ch_identity[1],
        ))

        metadata = ch.query(f"""
            SELECT release_id, table_count, status, coverage_status
            FROM {view('vw_active_release_info')}
        """).result_rows

        assert len(metadata) == 1

        checks.append(compare(
            "serving_release_identity", release, metadata[0][0]
        ))

        checks.append(compare(
            "serving_release_table_count", 20, metadata[0][1]
        ))

        checks.append(compare(
            "serving_release_status", "published", metadata[0][2]
        ))

        checks.append(compare(
            "serving_coverage_status", pointer[0][4], metadata[0][3]
        ))

        assert ch.query(pointer_sql).result_rows == pointer

        print("ACTIVE_RELEASE_UNCHANGED=PASSED")
        print(f"CHECKS_TOTAL={len(checks)}")
        print(f"CHECKS_PASSED={sum(checks)}")
        print(f"CHECKS_FAILED={len(checks) - sum(checks)}")
        print("DATABASE_WRITES=False")

        if not all(checks):
            raise AssertionError("Serving reconciliation failed")

        print("SERVING_KPI_RECONCILIATION=PASSED")

    finally:
        if ch is not None:
            ch.close()

        pg.rollback()
        pg.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        raise SystemExit(1)