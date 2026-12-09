from unittest.mock import Mock

import pytest
import requests

from tests.test_egyincs import make_scraper, make_record
from tests.test_egyincs_incremental import make_window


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
