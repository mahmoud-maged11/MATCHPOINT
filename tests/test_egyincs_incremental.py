from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from scrapers.incremental_window import IncrementalWindow
from tests.test_egyincs import make_scraper, make_record


def make_window():
    return IncrementalWindow(
        lower=datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc),
        upper=datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc),
    )


def test_incremental_request_uses_modified_window_and_id_order():
    scraper = make_scraper(
        endpoint="jobs",
        incremental_window=make_window(),
    )

    record = make_record(101)
    record["modified_gmt"] = "2026-12-07T09:30:00Z"

    response = Mock()
    response.json.return_value = [record]
    response.headers = {
        "X-WP-Total": "1",
        "X-WP-TotalPages": "1",
    }

    scraper.fetch = Mock(return_value=response)

    records, pages = scraper.fetch_page("jobs", 1, 20)

    params = scraper.fetch.call_args.args[1]

    assert params["orderby"] == "id"
    assert params["order"] == "asc"
    assert params["modified_after"] == "2026-12-07T09:00:00Z"
    assert params["modified_before"] == "2026-12-07T10:00:00Z"
    assert "modified_gmt" in params["_fields"]
    assert pages == 1
    assert scraper.pagination_evidence.boundary_verified


def test_incremental_requires_explicit_endpoint():
    with pytest.raises(ValueError):
        make_scraper(
            endpoint="all",
            incremental_window=make_window(),
        )


def test_incremental_rejects_missing_total_metadata():
    scraper = make_scraper(
        endpoint="jobs",
        incremental_window=make_window(),
    )

    response = Mock()
    response.json.return_value = []
    response.headers = {"X-WP-TotalPages": "0"}
    scraper.fetch = Mock(return_value=response)

    with pytest.raises(ValueError, match="Missing incremental"):
        scraper.fetch_page("jobs", 1, 20)


def test_incremental_rejects_endpoint_mismatch():
    scraper = make_scraper(
        endpoint="jobs",
        incremental_window=make_window(),
    )

    with pytest.raises(ValueError, match="endpoint mismatch"):
        scraper.fetch_page("lp_course", 1, 20)
