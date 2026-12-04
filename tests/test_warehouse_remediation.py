import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dbt"))

import clickhouse_loader.gold_loader as gold_loader
import run_protected


class WarehouseRemediationTests(unittest.TestCase):
    def test_unknown_postgres_type_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "unsupported PostgreSQL type mapping"):
            gold_loader.type_for("USER-DEFINED", "mystery_type", None, None)

    def test_supported_gold_postgres_types_remain_mapped(self):
        for postgres_type in (
            ("uuid", "uuid", None, None),
            ("text", "text", None, None),
            ("bigint", "int8", None, None),
            ("boolean", "bool", None, None),
            ("numeric", "numeric", 12, 2),
            ("date", "date", None, None),
            ("timestamp with time zone", "timestamptz", None, None),
            ("jsonb", "jsonb", None, None),
        ):
            with self.subTest(postgres_type=postgres_type):
                self.assertTrue(gold_loader.type_for(*postgres_type))

    def test_production_schema_selection_requires_explicit_configuration(self):
        with patch.dict(os.environ, {"MATCHPOINT_ENVIRONMENT": "production"}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "explicit Gold schema"):
                gold_loader._schema(None, None)

    def test_production_schema_selection_rejects_unapproved_schema(self):
        with patch.dict(os.environ, {"MATCHPOINT_ENVIRONMENT": "production"}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "unapproved Gold schema"):
                gold_loader._schema(None, "staging")

    def test_development_schema_discovery_requires_explicit_opt_in(self):
        with patch.dict(
            os.environ,
            {
                "MATCHPOINT_ENVIRONMENT": "development",
                "MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY": "1",
            },
            clear=False,
        ):
            with patch.object(gold_loader, "_ORIGINAL_SCHEMA", return_value="gold") as original:
                self.assertEqual(gold_loader._schema(None, None), "gold")
                original.assert_called_once_with(None, None)

    def test_loader_exception_diagnostic_is_allowlisted(self):
        with patch.object(gold_loader.log, "error") as error:
            gold_loader._sanitized_loader_exception(RuntimeError("secret diagnostic"))
            error.assert_called_once_with("loader_failed rule_id=LOADER_FAILURE")

    def test_running_collection_blocks_protected_publication(self):
        cursor = Mock()
        cursor.fetchone.return_value = (1,)
        cursor.__enter__ = Mock(return_value=cursor)
        cursor.__exit__ = Mock(return_value=False)
        connection = Mock()
        connection.cursor.return_value = cursor
        connection.execute.return_value.fetchall.return_value = []

        with self.assertRaisesRegex(
            run_protected.PublicationBlockedError,
            "publication blocked by running collection",
        ):
            run_protected.verify_publication_ready(connection)

        connection.execute.assert_called_once()
        cursor.execute.assert_called_once()
        cursor.fetchone.assert_called_once()

    def test_supplementary_checks_list_all_release_tables_and_bridges(self):
        query_path = ROOT / "clickhouse" / "queries" / "02_parity_and_integrity_checks.sql"
        sql = query_path.read_text(encoding="utf-8")
        required_tables = (
            "dim_sources",
            "dim_organizations",
            "dim_locations",
            "dim_skills",
            "dim_categories",
            "dim_dates",
            "fct_collection_runs",
            "fct_opportunities",
            "fct_opportunity_sources",
            "bridge_opportunity_categories",
            "bridge_opportunity_employment_types",
            "bridge_opportunity_skills",
            "bridge_opportunity_work_modes",
            "mart_opportunities_by_category",
            "mart_opportunities_by_employment_type",
            "mart_opportunities_by_location",
            "mart_opportunities_by_source",
            "mart_opportunities_by_work_mode",
            "mart_opportunity_lifecycle_trends",
            "mart_skill_demand",
        )
        for table_name in required_tables:
            with self.subTest(table_name=table_name):
                self.assertIn(table_name, sql)
        for relationship in (
            "source_opportunity",
            "category_opportunity",
            "category_dimension",
            "employment_opportunity",
            "skill_opportunity",
            "skill_dimension",
            "work_mode_opportunity",
        ):
            with self.subTest(relationship=relationship):
                self.assertIn(relationship, sql)


if __name__ == "__main__":
    unittest.main()
