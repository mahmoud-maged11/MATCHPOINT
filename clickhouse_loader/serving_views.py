"""Release-pinned analytical serving definitions for MATCHPOINT."""

import json
import re
from pathlib import Path


CONTRACT_PATH = (
    Path(__file__).resolve().parents[1]
    / "clickhouse"
    / "contracts"
    / "powerbi_views.json"
)

DERIVED_VIEWS = {
    "vw_active_release_info",
    "vw_kpi_executive_summary",
}

SPECIAL_VIEWS = {
    "vw_dim_dates_standard": (
        "dim_dates",
        "is_within_standard_calendar_range = true",
    ),
    "vw_dim_locations_active": (
        "dim_locations",
        "has_canonical_opportunities = true",
    ),
    "vw_dim_organizations_active": (
        "dim_organizations",
        "has_canonical_opportunities = true",
    ),
}


def identifier(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError("Invalid SQL identifier")
    return f"`{value}`"


def load_contract():
    contract = json.loads(
        CONTRACT_PATH.read_text(encoding="utf-8")
    )
    if len(contract) != 15:
        raise ValueError("Unexpected serving contract size")
    return contract


def release_table(database, table, release):
    identifier(release)
    return (
        f"{identifier(database)}."
        f"{identifier(table + '__release_' + release)}"
    )


def projection(column, expected, actual):
    name = identifier(column)
    base = actual

    if base.startswith("Nullable("):
        base = base[9:-1]

    expected = expected.lower()

    if expected == "string" and base == "UUID":
        return f"toString({name}) AS {name}"

    if expected == "datetime" and base == "String":
        if column == "calendar_date":
            return f"toDate32OrNull({name}) AS {name}"

        if column == "deadline":
            return (
                "if(deadline_precision = 'exact', "
                "parseDateTime64BestEffortOrNull("
                "deadline, 6, 'UTC'), "
                "NULL) AS `deadline`"
            )

        raise ValueError("Unsupported temporal conversion")

    compatible = (
        (expected == "string" and base == "String")
        or (expected == "boolean" and base == "Bool")
        or (
            expected == "int64"
            and base in {
                "Int8", "Int16", "Int32", "Int64",
                "UInt8", "UInt16", "UInt32",
            }
        )
        or (
            expected in {"double", "decimal"}
            and base.startswith(("Decimal", "Float"))
        )
        or (
            expected == "datetime"
            and base.startswith(("Date", "DateTime"))
        )
    )

    if not compatible:
        raise ValueError("Unsupported serving column type")

    return name


def physical_view_sql(database, release, view, columns, schema):
    identifier(view)

    if view in DERIVED_VIEWS:
        raise ValueError("Derived view requires explicit definition")

    table, condition = SPECIAL_VIEWS.get(
        view, (view[3:], None)
    )

    derived_columns = (
        {"deadline_calendar_date"}
        if view == "vw_fct_opportunities"
        else set()
    )

    if set(columns) - set(schema) - derived_columns:
        raise ValueError("Missing required source columns")

    fields = [
        projection(column, expected, schema[column])
        for column, expected in columns.items()
        if column not in derived_columns
    ]

    if view == "vw_fct_opportunities":
        fields.append(
            "if(deadline_precision IN ('exact', 'date_only'), "
            "toDate32OrNull(concat("
            "substring(toString(deadline_date_key), 1, 4), '-', "
            "substring(toString(deadline_date_key), 5, 2), '-', "
            "substring(toString(deadline_date_key), 7, 2)"
            ")), NULL) AS deadline_calendar_date"
        )

    sql = (
        f"SELECT {', '.join(fields)} "
        f"FROM {release_table(database, table, release)}"
    )

    if condition:
        sql += f" WHERE {condition}"

    return sql


def executive_kpi_sql(database, release):
    table = release_table(
        database, "fct_opportunities", release
    )

    return f"""
        SELECT
            count() AS total_canonical_opportunities,
            countIf(
                is_active AND is_operationally_eligible
            ) AS active_opportunities,
            countIf(
                is_active AND NOT is_operationally_eligible
            ) AS historical_only_active_opportunities,
            countIf(is_expired) AS expired_opportunities,
            countIf(is_closed) AS closed_opportunities,
            countIf(is_unknown_status) AS unknown_status_opportunities,
            countIf(is_multi_source) AS multi_source_opportunities,
            round(
                countIf(is_multi_source) / nullIf(count(), 0), 4
            ) AS deduplication_overlap_rate,
            countIf(has_disclosed_salary)
                AS disclosed_salary_opportunities,
            round(
                countIf(has_disclosed_salary)
                / nullIf(count(), 0), 4
            ) AS salary_disclosure_rate,
            sum(source_count) AS total_accepted_source_listings,
            max(latest_collected_at)
                AS latest_collection_timestamp_utc
        FROM {table}
    """


def release_metadata_sql(metadata, synced_at):
    from datetime import timezone

    release, published_at, table_count, status, coverage = metadata

    identifier(release)

    if table_count != 20 or status != "published":
        raise ValueError("Release is not published")

    def literal(value):
        return "'" + str(value).replace(
            "\\", "\\\\"
        ).replace("'", "\\'") + "'"

    def timestamp(value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        value = value.astimezone(timezone.utc)

        return (
            "toDateTime64("
            + literal(value.strftime("%Y-%m-%d %H:%M:%S.%f"))
            + ", 6, 'UTC')"
        )

    return f"""
        SELECT
            {literal(release)} AS release_id,
            {timestamp(published_at)} AS published_at,
            toFloat64({table_count}) AS table_count,
            {literal(status)} AS status,
            {timestamp(synced_at)} AS view_synced_at_utc,
            {literal(coverage)} AS coverage_status
    """


def build_serving_definitions(ch, database, release, synced_at):
    identifier(database)
    identifier(release)

    pointer = (
        f"{identifier(database)}.`__active_release`"
    )

    rows = ch.query(
        "SELECT release_id, published_at, table_count, "
        f"status, coverage_status FROM {pointer}"
    ).result_rows

    if len(rows) != 1 or rows[0][0] != release:
        raise ValueError("Active release mismatch")

    metadata = rows[0]
    contract = load_contract()
    definitions = {}

    for view, columns in contract.items():
        if view == "vw_active_release_info":
            sql = release_metadata_sql(metadata, synced_at)

        elif view == "vw_kpi_executive_summary":
            sql = executive_kpi_sql(database, release)

        else:
            table, _ = SPECIAL_VIEWS.get(
                view, (view[3:], None)
            )

            physical = table + "__release_" + release

            schema = dict(ch.query(
                "SELECT name, type FROM system.columns "
                "WHERE database={db:String} "
                "AND table={table:String}",
                parameters={
                    "db": database,
                    "table": physical,
                },
            ).result_rows)

            sql = physical_view_sql(
                database, release, view, columns, schema
            )

        result = ch.query(
            f"SELECT * FROM ({sql}) LIMIT 0"
        )

        if set(result.column_names) != set(columns):
            raise ValueError(
                "Serving output contract mismatch: " + view
            )

        ordered = ", ".join(
            identifier(column) for column in columns
        )

        definitions[view] = (
            f"SELECT {ordered} FROM ({sql})"
        )

    return definitions