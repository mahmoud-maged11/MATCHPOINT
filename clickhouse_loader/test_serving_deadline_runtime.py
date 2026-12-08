"""Read-only runtime regression for serving deadline semantics."""

import os
from datetime import datetime, timezone

import clickhouse_connect
import serving_views as serving


def validate_deadlines(ch, database, release):
    definitions = serving.build_serving_definitions(
        ch, database, release, datetime.now(timezone.utc)
    )

    facts = serving.release_table(
        database, "fct_opportunities", release
    )

    view = definitions["vw_fct_opportunities"]

    source = ch.query(f"""
        SELECT
            count(),
            countIf(
                deadline_precision = 'exact'
                AND isNotNull(deadline)
            ),
            countIf(
                deadline_precision = 'date_only'
                AND is_deadline_reliable = true
            ),
            countIf(
                deadline_precision = 'date_only'
                AND is_deadline_reliable = false
            )
        FROM {facts}
    """).result_rows[0]

    actual = ch.query(f"""
        SELECT
            count(),
            countIf(
                deadline_precision = 'exact'
                AND isNotNull(deadline)
            ),
            countIf(
                deadline_precision = 'date_only'
                AND is_deadline_reliable = true
                AND isNotNull(deadline_calendar_date)
            ),
            countIf(
                deadline_precision = 'date_only'
                AND is_deadline_reliable = false
                AND isNull(deadline_calendar_date)
            ),
            countIf(
                deadline_precision = 'date_only'
                AND isNotNull(deadline)
            ),
            countIf(
                isNull(deadline_date_key)
                AND isNotNull(deadline_calendar_date)
            )
        FROM ({view})
    """).result_rows[0]

    print(f"SOURCE_ROWS={source[0]}")
    print(f"SERVING_ROWS={actual[0]}")
    print(f"EXACT_DEADLINES={actual[1]}")
    print(f"RELIABLE_DATE_ONLY={actual[2]}")
    print(f"UNRELIABLE_DATE_ONLY_NULL={actual[3]}")
    print(f"FABRICATED_TIMESTAMPS={actual[4]}")
    print(f"FABRICATED_CALENDAR_DATES={actual[5]}")

    assert tuple(actual[:4]) == tuple(source)
    assert actual[4] == 0
    assert actual[5] == 0

    print("DEADLINE_RUNTIME_REGRESSION=PASSED")


def main():
    database = os.environ["CH_DATABASE"]
    release = os.environ["ACCEPTANCE_RELEASE"]

    assert database == "ws03p01_accept"

    ch = clickhouse_connect.get_client(
        host=os.environ["CH_HOST"],
        port=int(os.environ["CH_PORT"]),
        username=os.environ["CH_USER"],
        password=os.environ["CH_PASSWORD"],
        database=database,
        settings={"readonly": 1},
    )

    try:
        pointer_sql = (
            f"SELECT * FROM {database}.__active_release"
        )

        before = ch.query(pointer_sql).result_rows

        assert len(before) == 1
        assert before[0][0] == release

        validate_deadlines(ch, database, release)

        assert ch.query(pointer_sql).result_rows == before

        print("ACTIVE_RELEASE_UNCHANGED=PASSED")
        print("DATABASE_WRITES=False")

    finally:
        ch.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR_TYPE={type(exc).__name__}")
        raise SystemExit(1)