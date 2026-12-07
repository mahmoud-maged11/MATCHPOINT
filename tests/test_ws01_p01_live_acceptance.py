"""Offline regression tests for WS01-P01 acceptance gates."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools import ws01_p01_live as live


@pytest.mark.parametrize(
    "count,missing,reason,pages,invalid,unsupported,expected",
    [
        (20, False, "requested_limit", 3, 0, 0, None),
        (0, False, "requested_limit", 3, 0, 0, "empty_collection"),
        (20, True, "requested_limit", 3, 0, 0, "missing_required_fields"),
        (20, False, "source_error", 3, 0, 0, "invalid_stop_reason"),
        (20, False, "requested_limit", 2, 0, 0, "nti_traversal_incomplete"),
        (20, False, "requested_limit", 3, 1, 0, "nti_invalid_records"),
        (20, False, "requested_limit", 3, 0, 1, "unsupported_content"),
        (19, False, "requested_limit", 3, 0, 0, "nti_count_mismatch"),
        (20, False, "source_exhausted", 3, 0, 0, "nti_stop_reason_mismatch"),
    ],
)
def test_nti_traversal_acceptance(
    monkeypatch, capsys, count, missing, reason,
    pages, invalid, unsupported, expected
):
    records = [
        SimpleNamespace(
            source_name="nti",
            source_url="https://example.invalid/course",
            title="Training course",
            opportunity_type="training",
        )
        for _ in range(count)
    ]

    if missing and records:
        records[0].title = ""

    scraper = Mock()
    scraper.run.return_value = records
    scraper.stop_reason = reason
    scraper.stats = {
        "listing_pages": pages,
        "invalid": invalid,
        "unsupported": unsupported,
    }

    monkeypatch.setitem(
        live.FACTORIES, "nti_traversal", lambda: scraper
    )

    exit_code = live.main("nti_traversal")
    result = json.loads(capsys.readouterr().out)

    scraper.run.assert_called_once_with()

    if expected is None:
        assert exit_code == 0
        assert result["status"] == "ok"
        assert result["acceptance_failures"] == []
    else:
        assert exit_code == 1
        assert result["status"] == "failed"
        assert expected in result["acceptance_failures"]
