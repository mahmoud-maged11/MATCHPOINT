"""Fast contract tests for the ClickHouse loader (no database required)."""
import json
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from gold_loader import (
    GOLD_TABLES,
    assert_expected_active_release,
    assert_release_artifacts_available,
    build_columns,
    convert,
    cleanup_candidate_artifacts,
    ddl,
    _create_candidate_table,
    json_value,
    publish_release,
    rollback_release,
    row_fingerprint,
    type_for,
    validate_table_selection,
)


class FakeClickHouse:
    def __init__(self, tables, pointer_rows=None):
        self.tables = set(tables)
        self.pointer_rows = list(pointer_rows or [])
        self.commands = []
        self.inserts = []

    def query(self, sql, parameters=None):
        class Result:
            def __init__(self, value):
                self.first_row = (value,)
        if "SELECT release_id" in sql:
            result = Result(0)
            result.result_rows = list(self.pointer_rows)
            return result
        if "EXISTS TABLE" in sql:
            name = sql.split("`.`")[-1].split("`")[0]
            return Result(name in self.tables)
        return Result(0)

    def command(self, sql):
        self.commands.append(sql)
        if sql.startswith("CREATE TABLE"):
            self.tables.add(sql.split("`.`")[-1].split("`")[0])
        elif sql.startswith("EXCHANGE TABLES"):
            parts = [part.strip() for part in sql.removeprefix("EXCHANGE TABLES ").split(" AND ")]
            left = parts[0].split("`.`")[-1].split("`")[0]
            right = parts[1].split("`.`")[-1].split("`")[0]
            self.tables.remove(left); self.tables.remove(right)
            self.tables.update((left, right))
        elif sql.startswith("RENAME TABLE"):
            text = sql.removeprefix("RENAME TABLE ")
            old, new = text.split(" TO ")
            old = old.split("`.`")[-1].split("`")[0]
            new = new.split("`.`")[-1].split("`")[0]
            self.tables.remove(old); self.tables.add(new)
        elif sql.startswith("DROP TABLE IF EXISTS"):
            name = sql.split("`.`")[-1].split("`")[0]
            self.tables.discard(name)

    def insert(self, table, rows, column_names, database):
        self.inserts.append((table, rows, column_names, database))


class FakePostgres:
    def __init__(self):
        self.calls = []

    class Cursor:
        def __init__(self, owner):
            self.owner = owner

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params):
            self.owner.calls.append((sql, params))

        def fetchone(self):
            return (True,)

    def cursor(self):
        return self.Cursor(self)


class LoaderContractTests(unittest.TestCase):
    def test_publication_swaps_only_one_active_pointer(self):
        tables = set(GOLD_TABLES)
        tables.update(f"{table}__release_r1" for table in GOLD_TABLES)
        tables.add("__active_release")
        ch = FakeClickHouse(tables)
        pg = FakePostgres()
        publish_release(ch, "acceptance", list(GOLD_TABLES), "__release_r1", "r1", pg=pg)
        self.assertEqual(len([c for c in ch.commands if c.startswith("EXCHANGE TABLES")]), 1)
        self.assertIn("__active_release__r1", ch.tables)
        self.assertEqual(
            len([call for call in pg.calls if "advisory" in call[0]]),
            2,
        )

    def test_partial_selection_is_allowed_only_for_diagnostic_workflows(self):
        self.assertEqual(
            validate_table_selection(["fct_opportunities"], allow_publication=False),
            ["fct_opportunities"],
        )
        with self.assertRaisesRegex(ValueError, "partial Gold table selections"):
            validate_table_selection(["fct_opportunities"], allow_publication=True)

    def test_active_release_id_collision_fails_without_mutation(self):
        ch = FakeClickHouse({"__active_release"}, pointer_rows=[("r1",)])

        with self.assertRaisesRegex(RuntimeError, "already the active"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
            )

        self.assertEqual(ch.commands, [])

    def test_retained_release_id_collision_fails_without_mutation(self):
        ch = FakeClickHouse({"__active_release__r1"})

        with self.assertRaisesRegex(RuntimeError, "already retained"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
            )

        self.assertEqual(ch.commands, [])

    def test_duplicate_workflow_candidate_collision_fails_without_mutation(self):
        ch = FakeClickHouse({"fct_opportunities__release_r1"})

        with self.assertRaisesRegex(RuntimeError, "candidate table artifacts"):
            assert_release_artifacts_available(
                ch,
                "acceptance",
                ["fct_opportunities"],
                "__release_r1",
                "r1",
            )

        self.assertEqual(ch.commands, [])

    def test_candidate_cleanup_cannot_remove_unowned_or_retained_artifacts(self):
        ch = FakeClickHouse({
            "candidate__release_r1",
            "other__release_r1",
            "__active_release",
            "__active_release__previous",
        })

        cleanup_candidate_artifacts(
            ch,
            "acceptance",
            {"candidate__release_r1"},
        )

        self.assertNotIn("candidate__release_r1", ch.tables)
        self.assertIn("other__release_r1", ch.tables)
        self.assertIn("__active_release", ch.tables)
        self.assertIn("__active_release__previous", ch.tables)

    def test_rollback_uses_the_shared_publication_lock(self):
        ch = FakeClickHouse({"__active_release", "__active_release__r0"})
        pg = FakePostgres()
        rollback_release(ch, "acceptance", "r0", pg=pg)
        self.assertEqual(len([c for c in ch.commands if c.startswith("EXCHANGE TABLES")]), 1)
        self.assertEqual(
            len([call for call in pg.calls if "advisory" in call[0]]),
            2,
        )

    def test_publication_session_loss_during_candidate_creation_cleans_only_owned_artifact(self):
        class LossyPostgres(FakePostgres):
            def __init__(self):
                super().__init__()
                self.session_checks = 0

            class Cursor(FakePostgres.Cursor):
                def execute(self, sql, params=None):
                    if sql == "SELECT 1":
                        self.owner.session_checks += 1
                        if self.owner.session_checks >= 2:
                            raise RuntimeError("session lost")
                    super().execute(sql, params)

        ch = FakeClickHouse({
            "other__release_r1",
            "__active_release",
            "__active_release__previous",
        })
        pg = LossyPostgres()
        owned = {"fct_opportunities__release_r1"}

        with self.assertRaisesRegex(RuntimeError, "session was lost"):
            _create_candidate_table(
                pg,
                ch,
                "CREATE TABLE `acceptance`.`fct_opportunities__release_r1` (x UInt8)",
            )

        cleanup_candidate_artifacts(ch, "acceptance", owned)
        self.assertNotIn("fct_opportunities__release_r1", ch.tables)
        self.assertIn("other__release_r1", ch.tables)
        self.assertIn("__active_release", ch.tables)
        self.assertIn("__active_release__previous", ch.tables)

    def test_expected_active_release_rejects_stale_worker_without_pointer_change(self):
        ch = FakeClickHouse({"__active_release"}, pointer_rows=[("r2",)])

        with self.assertRaisesRegex(RuntimeError, "stale publication"):
            assert_expected_active_release(ch, "acceptance", "r1")

        self.assertEqual(ch.commands, [])

    def test_first_publication_requires_pointer_absence(self):
        ch = FakeClickHouse(set())

        assert_expected_active_release(ch, "acceptance", None)

        ch.tables.add("__active_release")
        ch.pointer_rows = [("r1",)]
        with self.assertRaisesRegex(RuntimeError, "stale publication"):
            assert_expected_active_release(ch, "acceptance", None)

    def test_analytical_order_key_is_distinct_from_business_key(self):
        columns = build_columns([
            ("opportunity_id", "uuid", "uuid", None, None),
            ("effective_status", "text", "text", None, None),
            ("opportunity_type", "text", "text", None, None),
            ("primary_source_name", "text", "text", None, None),
            ("published_date_key", "integer", "int4", None, None),
        ], "fct_opportunities")
        sql = ddl("acceptance", "fct_opportunities__release_r1", columns)
        self.assertIn("ORDER BY (`effective_status`, `opportunity_type`, `primary_source_name`, coalesce(published_date_key, 0), `opportunity_id`)", sql)
        self.assertIn("SETTINGS allow_nullable_key = 1", sql)

    def test_json_null_is_not_empty_array(self):
        self.assertIsNone(json_value(None))
        self.assertEqual(json_value([]), "[]")
        self.assertEqual(json.loads(json_value({"مدينة": "القاهرة"})), {"مدينة": "القاهرة"})

    def test_json_fingerprint_is_unicode_and_order_stable(self):
        self.assertEqual(row_fingerprint(["القاهرة", Decimal("1.20")]),
                         row_fingerprint(["القاهرة", Decimal("1.20")]))

    def test_decimal_fingerprint_is_scale_independent_and_exact(self):
        self.assertEqual(row_fingerprint([Decimal("2")]), row_fingerprint([Decimal("2.00")]))
        self.assertEqual(row_fingerprint([Decimal("5166")]),
                         row_fingerprint([Decimal("5166.000000000000000000")]))
        self.assertEqual(row_fingerprint([Decimal("0")]), row_fingerprint([Decimal("-0.0000")]))
        self.assertEqual(row_fingerprint([Decimal("-2")]), row_fingerprint([Decimal("-2.00")]))
        self.assertNotEqual(row_fingerprint([Decimal("2.01")]), row_fingerprint([Decimal("2.02")]))
        exact = Decimal("123456789012345678901234567890.12345678901234567890")
        self.assertEqual(row_fingerprint([exact]), row_fingerprint([Decimal(str(exact))]))

    def test_type_mapping_preserves_nullable_json_and_numeric_precision(self):
        self.assertEqual(type_for("jsonb", "jsonb", None, None), "String")
        self.assertEqual(type_for("numeric", "numeric", 14, 2), "Decimal(14, 2)")
        columns = build_columns([
            ("opportunity_id", "uuid", "uuid", None, None),
            ("description", "jsonb", "jsonb", None, None),
        ], "fct_opportunities")
        self.assertEqual(columns[0].ch_type, "UUID")
        self.assertEqual(columns[1].ch_type, "Nullable(String)")

    def test_unconstrained_numeric_uses_contract_scale(self):
        columns = build_columns([
            ("run_duration_seconds", "numeric", "numeric", None, None),
            ("invalid_record_rate", "numeric", "numeric", None, None),
        ], "fct_collection_runs")
        self.assertEqual(columns[0].ch_type, "Nullable(Decimal(12, 2))")
        self.assertEqual(columns[1].ch_type, "Nullable(Decimal(6, 4))")

    def test_scalar_conversion(self):
        self.assertEqual(convert("2026-01-01", "text", "text", "x"), "2026-01-01")
        self.assertEqual(convert(Decimal("12.30"), "numeric", "numeric", "x"), Decimal("12.30"))
        self.assertEqual(convert(date(2026, 1, 1), "date", "date", "x"), date(2026, 1, 1))
        timestamp = convert(datetime(2026, 1, 1, 12, 34, 56, 123456, tzinfo=timezone.utc),
                            "timestamp with time zone", "timestamptz", "x")
        self.assertEqual(timestamp.tzinfo, timezone.utc)
        self.assertEqual(timestamp.microsecond, 123456)

    def test_timestamp_mapping_preserves_postgres_microseconds(self):
        self.assertEqual(type_for("timestamp with time zone", "timestamptz", None, None),
                         "DateTime64(6, 'UTC')")
        source = datetime(2026, 11, 28, 6, 32, 40, 38929, tzinfo=timezone.utc)
        round_trip = convert(source, "timestamp with time zone", "timestamptz", "earliest_seen_at")
        self.assertEqual(round_trip, source)
        self.assertEqual(row_fingerprint([round_trip]), row_fingerprint([source]))

    def test_timestamp_fingerprint_normalizes_clickhouse_naive_utc(self):
        aware = datetime(2026, 11, 28, 6, 32, 40, 38929, tzinfo=timezone.utc)
        naive = aware.replace(tzinfo=None)
        self.assertEqual(row_fingerprint([aware]), row_fingerprint([naive]))


if __name__ == "__main__":
    unittest.main()
