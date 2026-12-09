import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from matchpoint_ingestion import runner


def test_safe_egyincs_diagnostic_pipeline():
    prefix = "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id="
    proc = MagicMock()
    proc.stdout = iter([
        prefix + "egyincs_http_failure | operation=company | http_status=403 | page=12",
        prefix + "egyincs_invalid_record | reason=opportunity_type | page=3",
        prefix + "egyincs_http_failure | http_status=999 | page=-1 | password=FAKE_SECRET",
        prefix + "egyincs_invalid_record | reason=FAKE_SECRET",
        "Authorization: Bearer FAKE_SECRET",
    ])
    proc.wait.return_value = 1
    proc.poll.return_value = 1
    events = []

    with patch.object(runner, "validate_collectors_python"), patch.object(
        runner, "build_child_environment", return_value={}
    ), patch.object(runner.subprocess, "Popen", return_value=proc):
        result = runner.run_collector(
            [sys.executable], cwd=str(Path.cwd()), emit=events.append
        )

    parsed = [json.loads(event) for event in events]

    def has(code, key, value):
        return any(
            e.get("code") == code and e.get(key) == value
            for e in parsed
        )

    assert has("source_http_status", "count", 403)
    assert has("source_page", "count", 12)
    assert has("source_page", "count", 3)
    assert has("source_detail", "action", "operation=company")
    assert has("source_detail", "action", "reason=opportunity_type")
    assert not has("source_http_status", "count", 999)
    assert not has("source_page", "count", -1)
    assert "FAKE_SECRET" not in "\\n".join(events)
    assert result.exit_code == 1
