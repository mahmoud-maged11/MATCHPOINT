import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "airflow" / "dags"))

from matchpoint_ingestion import runner


class CredentialIsolationTests(unittest.TestCase):

    def setUp(self):
        self.values = {
            key: "synthetic_value"
            for keys in runner._REQUIRED_ENV.values()
            for key in keys
        }
        self.values.update({
            "POSTGRES_USER": "transform_test",
            "POSTGRES_PASSWORD": "synthetic_transform",
            "INGEST_USER": "ingest_test",
            "INGEST_PASSWORD": "synthetic_ingest",
        })

    def test_ingestion_credentials_are_isolated(self):
        for operation in ("collector", "database", "orphan"):
            with self.subTest(operation=operation):
                result = runner.build_child_environment(
                    operation, self.values
                )
                self.assertEqual(
                    result["POSTGRES_USER"], "ingest_test"
                )
                self.assertEqual(
                    result["POSTGRES_PASSWORD"], "synthetic_ingest"
                )
                self.assertNotIn("INGEST_USER", result)
                self.assertNotIn("INGEST_PASSWORD", result)

    def test_browser_path_is_forwarded_only_to_collector(self):
        values = dict(self.values)
        values["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/test-browser"

        result = runner.build_child_environment("collector", values)

        self.assertEqual(
            result["PLAYWRIGHT_BROWSERS_PATH"],
            "/opt/test-browser",
        )

        for operation in ("database", "orphan"):
            result = runner.build_child_environment(
                operation, values
            )
            self.assertNotIn("PLAYWRIGHT_BROWSERS_PATH", result)

    def test_original_environment_is_unchanged(self):
        original = dict(self.values)
        runner.build_child_environment("collector", self.values)
        self.assertEqual(self.values, original)

    def test_incomplete_ingestion_configuration_is_rejected(self):
        for missing in ("INGEST_USER", "INGEST_PASSWORD"):
            with self.subTest(missing=missing):
                values = dict(self.values)
                values.pop(missing)
                with self.assertRaises(runner.CollectorFailure):
                    runner.build_child_environment("collector", values)

    def test_legacy_configuration_remains_supported(self):
        values = dict(self.values)
        values.pop("INGEST_USER")
        values.pop("INGEST_PASSWORD")

        result = runner.build_child_environment("collector", values)

        self.assertEqual(
            result["POSTGRES_USER"], "transform_test"
        )
        self.assertEqual(
            result["POSTGRES_PASSWORD"], "synthetic_transform"
        )


if __name__ == "__main__":
    unittest.main()