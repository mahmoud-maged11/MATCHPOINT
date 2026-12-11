from unittest.mock import Mock

import pytest
import requests

from tests.test_egyincs import make_scraper, make_record
from tests.test_egyincs_incremental import make_window
from scrapers.sources.egyincs import EgyincsScraper


def http_error(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(response=response)


@pytest.mark.parametrize("status", [403, 429, 500, 503])
def test_first_page_http_failure_remains_failed(status):
    scraper = make_scraper(endpoint="jobs")
    scraper.fetch_page = Mock(side_effect=http_error(status))

    with pytest.raises(requests.HTTPError):
        scraper.run()

    assert scraper.stats["accepted"] == 0
    assert scraper.fetch_page.call_count == 1


@pytest.mark.parametrize("status", [403, 429, 500, 503])
def test_later_page_http_failure_preserves_accepted(status):
    scraper = make_scraper(endpoint="jobs", page_size=2)

    scraper.fetch_page = Mock(side_effect=[
        ([make_record(1), make_record(2)], 3),
        http_error(status),
    ])

    results = scraper.run()

    assert [r.source_opportunity_id for r in results] == ["1", "2"]
    assert scraper.stats["accepted"] == 2
    assert scraper.stop_reason == "source_error"
    assert scraper.fetch_page.call_count == 2


@pytest.mark.parametrize("status", [429, 500, 503])
def test_company_http_failure_preserves_accepted(status):
    scraper = make_scraper(endpoint="jobs", page_size=3)

    scraper.fetch_page = Mock(return_value=(
        [make_record(1), make_record(2), make_record(3)],
        1,
    ))

    scraper.fetch_company_name = Mock(side_effect=[
        "Test Company",
        http_error(status),
    ])

    results = scraper.run()

    assert [r.source_opportunity_id for r in results] == ["1"]
    assert scraper.stats["accepted"] == 1
    assert scraper.stop_reason == "source_error"
    assert scraper.fetch_company_name.call_count == 2


def test_first_company_http_failure_remains_failed():
    scraper = make_scraper(endpoint="jobs")

    scraper.fetch_page = Mock(return_value=(
        [make_record(1)],
        1,
    ))

    scraper.fetch_company_name = Mock(
        side_effect=http_error(503)
    )

    with pytest.raises(requests.HTTPError):
        scraper.run()

    assert scraper.stats["accepted"] == 0


def test_incremental_http_failure_blocks_coverage():
    scraper = make_scraper(
        endpoint="jobs",
        page_size=2,
        incremental_window=make_window(),
    )

    records = [make_record(i) for i in (101, 102)]

    for record in records:
        record["modified_gmt"] = "2026-12-07T09:30:00Z"

    response = Mock()
    response.json.return_value = records
    response.headers = {
        "X-WP-Total": "4",
        "X-WP-TotalPages": "2",
    }

    scraper.fetch = Mock(side_effect=[
        response,
        http_error(503),
    ])

    results = scraper.run()

    assert len(results) == 2
    assert scraper.stop_reason == "source_error"
    assert scraper.pagination_evidence.pages_seen == 1
    assert not scraper.pagination_evidence.boundary_verified
    assert not scraper.incremental_coverage_verified()


def test_normal_collection_remains_completed():
    scraper = make_scraper(endpoint="jobs", page_size=2)

    scraper.fetch_page = Mock(side_effect=[
        ([make_record(1), make_record(2)], 2),
        ([make_record(3), make_record(4)], 2),
    ])

    results = scraper.run()

    assert len(results) == 4
    assert scraper.stats["accepted"] == 4
    assert scraper.stop_reason == "source_exhausted"

def test_multi_endpoint_failure_preserves_previous_jobs():
    scraper = make_scraper(endpoint="all", page_size=2)

    response = requests.Response()
    response.status_code = 503

    scraper.fetch_page = Mock(side_effect=[
        ([make_record(930001), make_record(930002)], 1),
        requests.HTTPError(response=response),
    ])

    results = scraper.run()

    assert len(results) == 2
    assert scraper.stop_reason == "source_error"
    assert scraper.endpoint_stop_reasons["jobs"] == "source_exhausted"
    assert scraper.endpoint_stop_reasons["lp_course"] == "source_error"


def test_multi_endpoint_first_failure_remains_failed():
    scraper = make_scraper(endpoint="all", page_size=2)

    response = requests.Response()
    response.status_code = 503

    scraper.fetch_page = Mock(
        side_effect=requests.HTTPError(response=response)
    )

    with pytest.raises(requests.HTTPError):
        scraper.run()


def test_late_listing_connection_failure_preserves_partial_and_sanitized_counts(monkeypatch):
    from unittest.mock import Mock

    scraper = make_scraper(endpoint="lp_course", page_size=2, max_jobs=None, max_pages=None)
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    first_page = Mock()
    first_page.json.return_value = [make_record(801, "lp_course"), make_record(802, "lp_course")]
    first_page.headers = {"X-WP-TotalPages": "3"}
    def fetch(endpoint, params):
        assert endpoint == "lp_course"
        if params["page"] == 1:
            return first_page
        raise requests.ConnectionError("private-host-and-token")
    scraper.fetch = Mock(side_effect=fetch)

    records = scraper.run()

    assert [item.source_opportunity_id for item in records] == ["801", "802"]
    assert scraper.stop_reason == "source_error"
    assert scraper.endpoint_stop_reasons["lp_course"] == "source_error"
    assert scraper.stats["pages"] == 1
    assert scraper.stats["fetched"] == 2
    assert scraper.stats["accepted"] == 2
    failures = [entry for entry in messages if "egyincs_request_failure" in entry[0]]
    assert len(failures) == 1
    template, args = failures[0]
    assert "egyincs_request_failure" in template
    assert args == (
        "listing_get", 2, "ConnectionError", "connection_error",
        1, 2, 2, 0, 0, 0,
    )
    assert "private-host-and-token" not in str(messages)


def test_first_listing_connection_failure_is_blocking_and_stage_is_reported(monkeypatch):
    from unittest.mock import Mock

    scraper = make_scraper(endpoint="lp_course")
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    scraper.fetch = Mock(side_effect=requests.ConnectionError("private-url"))

    with pytest.raises(requests.ConnectionError):
        scraper.run()

    assert scraper.stats["accepted"] == 0
    assert scraper.stats["pages"] == 0
    failure = next(entry for entry in messages if "egyincs_request_failure" in entry[0])
    assert failure[1][:4] == ("listing_get", 1, "ConnectionError", "connection_error")
    assert "private-url" not in str(messages)


def test_robots_connection_failure_is_blocking_and_sanitized(monkeypatch):
    from unittest.mock import Mock

    scraper = make_scraper(endpoint="lp_course")
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    scraper.load_robots.side_effect = requests.ConnectionError("private-url")

    with pytest.raises(requests.ConnectionError):
        scraper.run()

    failure = next(entry for entry in messages if "egyincs_request_failure" in entry[0])
    assert failure[1][:4] == ("robots_get", 0, "ConnectionError", "connection_error")
    assert "private-url" not in str(messages)


def test_late_company_connection_failure_preserves_prior_jobs():
    from unittest.mock import Mock

    scraper = make_scraper(endpoint="jobs", page_size=2, max_jobs=None, max_pages=None)
    scraper.fetch_page = Mock(return_value=(
        [make_record(851), make_record(852)], 2,
    ))
    messages = []
    scraper.logger.error = lambda template, *args: messages.append((template, args))
    scraper.fetch_company_name = Mock(
        side_effect=["Known Company", requests.ConnectionError("private-company-url")]
    )

    records = scraper.run()

    assert [item.source_opportunity_id for item in records] == ["851"]
    assert records[0].organization == "Known Company"
    assert scraper.stop_reason == "source_error"
    assert messages[0][1][:4] == ("company_get", 1, "ConnectionError", "connection_error")
    assert "private-company-url" not in str(messages)


def test_incremental_late_connection_failure_remains_partial_and_unverified():
    from unittest.mock import Mock
    from tests.test_egyincs import make_record
    from tests.test_egyincs_incremental import make_window

    scraper = make_scraper(endpoint="jobs", page_size=2, max_jobs=None, max_pages=None,
                           incremental_window=make_window())
    first_page = Mock()
    records_on_first_page = [make_record(901), make_record(902)]
    for record in records_on_first_page:
        record["modified_gmt"] = "2026-12-07T09:30:00Z"
    first_page.json.return_value = records_on_first_page
    first_page.headers = {"X-WP-Total": "3", "X-WP-TotalPages": "2"}
    scraper.fetch = Mock(side_effect=[first_page, requests.ConnectionError("private")])

    records = scraper.run()

    assert len(records) == 2
    assert scraper.stop_reason == "source_error"
    assert not scraper.incremental_coverage_verified()
    assert scraper.pagination_evidence.pages_seen == 1


def test_connection_category_reports_only_verified_exception_types():
    from urllib3.exceptions import MaxRetryError, NewConnectionError

    establishment = requests.ConnectionError(
        MaxRetryError(None, "/", NewConnectionError(None, "secret-host"))
    )
    interrupted = requests.ConnectionError(ConnectionResetError("secret-detail"))

    assert EgyincsScraper._connection_category(establishment) == "connection_establishment"
    assert EgyincsScraper._connection_category(interrupted) == "connection_interrupted"
    assert EgyincsScraper._connection_category(requests.ConnectionError("opaque")) == "connection_error"
