import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORIES = (
    ROOT / "backend" / "src" /
    "MatchPoint.Infrastructure" / "Repositories"
)


class BackendSourcePolicyTests(unittest.TestCase):

    def test_insights_retains_analytics_eligible_historical_sources(self):
        source = (
            REPOSITORIES / "ClickHouseInsightsRepository.cs"
        ).read_text(encoding="utf-8-sig")

        self.assertRegex(
            source,
            r'mart_opportunities_by_source[^;\n]*'
            r'WHERE is_analytics_eligible = true'
        )

    def test_pulse_excludes_inactive_sources(self):
        source = (
            REPOSITORIES / "ClickHouseDataPulseRepository.cs"
        ).read_text(encoding="utf-8-sig")

        self.assertRegex(
            source,
            r'WHERE m\.is_active_collection = true\s+'
            r'ORDER BY m\.source_authority_rank'
        )

    def test_successful_collection_uses_active_sources(self):
        source = (
            REPOSITORIES / "ClickHouseDataPulseRepository.cs"
        ).read_text(encoding="utf-8-sig")

        self.assertIn(
            "maxOrNull(r.finished_at) FROM {runs} r "
            "INNER JOIN {sources} s ON "
            "s.source_name = r.source_name "
            "WHERE r.run_status = 'completed' "
            "AND s.is_active_collection = true",
            source,
        )


if __name__ == "__main__":
    unittest.main()
