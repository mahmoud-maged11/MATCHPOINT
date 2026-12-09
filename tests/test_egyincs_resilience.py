from unittest.mock import Mock
import pytest
import requests

from scrapers.sources.egyincs import EgyincsScraper
from scrapers.sources.egyincs_mapper import EgyincsMapper


@pytest.mark.parametrize("status", [401, 403])
def test_company_access_denial_stops_enrichment(status):
    scraper = EgyincsScraper(endpoint="jobs")
    scraper.stats = {
        "company_access_failures": 0,
        "company_enrichment_deferred": 0,
    }

    response = requests.Response()
    response.status_code = status
    scraper.fetch = Mock(
        side_effect=requests.HTTPError(response=response)
    )

    assert scraper.fetch_company_name(123) is None
    assert scraper.company_access_blocked is True
    assert scraper.fetch_company_name(456) is None
    assert scraper.fetch.call_count == 1
    assert scraper.stats["company_access_failures"] == 1
    assert scraper.stats["company_enrichment_deferred"] == 2


def test_company_404_does_not_disable_enrichment():
    scraper = EgyincsScraper(endpoint="jobs")
    response = requests.Response()
    response.status_code = 404
    scraper.fetch = Mock(
        side_effect=requests.HTTPError(response=response)
    )

    assert scraper.fetch_company_name(123) is None
    assert scraper.fetch_company_name(123) is None
    assert scraper.fetch.call_count == 1
    assert scraper.company_access_blocked is False


@pytest.mark.parametrize("slugs,title,expected", [
    ([], "Job vacancy", "job"),
    (["full-time"], "Hiring engineers", "job"),
    (["job", "internship"], "Job vacancy", "job"),
    (["job", "internship"], "Summer internship", "internship"),
])
def test_recovered_classification(slugs, title, expected):
    terms = {"jobs-type": [{"slug": s} for s in slugs]}
    assert EgyincsMapper.extract_opportunity_type(
        terms, title, "jobs"
    ) == expected


def test_ambiguous_classification_remains_rejected():
    terms = {"jobs-type": [
        {"slug": "job"}, {"slug": "internship"}
    ]}
    with pytest.raises(ValueError):
        EgyincsMapper.extract_opportunity_type(
            terms, "Job and internship", "jobs"
        )


@pytest.mark.parametrize("status", [401, 403])
def test_deferred_records_excluded_from_incremental_output(status):
    from tests.test_egyincs import make_scraper, make_record
    from tests.test_egyincs_incremental import make_window

    scraper = make_scraper(
        endpoint="jobs",
        incremental_window=make_window(),
    )
    scraper.load_robots = Mock()
    del scraper.fetch_company_name
    scraper.invalid_records = []

    records = [make_record(i) for i in (101, 102, 103)]

    for record, company in zip(records, (201, 202, 203)):
        record["modified_gmt"] = "2026-12-07T09:30:00Z"
        record["felan-jobs_select_company"] = company

    listing = Mock()
    listing.json.return_value = records
    listing.headers = {
        "X-WP-Total": "3",
        "X-WP-TotalPages": "1",
    }

    company = Mock()
    company.json.return_value = {
        "id": 201,
        "title": {"rendered": "Test Company"},
    }

    denied = requests.Response()
    denied.status_code = status

    scraper.fetch = Mock(side_effect=[
        listing,
        company,
        requests.HTTPError(response=denied),
    ])

    opportunities = scraper.scrape()

    assert len(opportunities) == 1
    assert opportunities[0].source_opportunity_id == "101"
    assert opportunities[0].organization == "Test Company"
    assert scraper.fetch.call_count == 3
    assert scraper.stats["fetched"] == 3
    assert scraper.stats["accepted"] == 1
    assert scraper.stats["company_access_failures"] == 1
    assert scraper.stats["company_enrichment_deferred"] == 2
    assert scraper.pagination_evidence.boundary_verified
    assert not scraper.incremental_coverage_verified()
