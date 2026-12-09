import json

from unittest.mock import Mock

import pytest
import requests

from bs4 import BeautifulSoup

from scrapers.sources.forasna import ForasnaScraper


BASE = "https://forasna.com"

SEARCH = BASE + "/وظائف-خالية"

NEXT = SEARCH + "?start=20"


def job_url(job_id):

    return f"{BASE}/job/p/test-job-{job_id}"


def search_html(ids, next_url=None):

    cards = "".join(
        f"""
        <div class="result-wrp">
            <h2 class="job-title">
                <a href="{job_url(job_id)}">Job</a>
            </h2>
        </div>
        """
        for job_id in ids
    )

    pagination = (
        f'<link rel="next" href="{next_url}">'
        if next_url else ""
    )

    return f"""
    <html>
        <head>{pagination}</head>
        <div id="search-results-container">
            {cards}
        </div>
    </html>
    """


def detail_html(job_id, country="EG", active=True,
                deadline="2099-12-25T09:00:00+02:00"):

    posting = {
        "@type": "JobPosting",
        "identifier": {
            "value": str(job_id)
        },
        "title": f"Job {job_id}",
        "employmentType": "FULL_TIME",
        "validThrough": deadline,
        "jobLocation": {
            "address": {
                "addressCountry": country
            }
        }
    }

    button = (
        '<a class="apply-btn">تقدم للوظيفة</a>'
        if active else ""
    )

    return f"""
    <html>
        <script type="application/ld+json">
            {json.dumps(posting)}
        </script>
        {button}
    </html>
    """


def make_scraper(pages, max_jobs=20, max_pages=10):

    scraper = ForasnaScraper(
        max_jobs=max_jobs,
        max_pages=max_pages
    )

    scraper.client.close()
    scraper.client = Mock()

    def fake_get(url):

        if url == BASE + "/robots.txt":
            return Mock(
                text="User-agent: *\nDisallow:",
                url=url
            )

        value = pages[url]

        if isinstance(value, Exception):
            raise value

        return Mock(text=value, url=url)

    scraper.client.get.side_effect = fake_get

    return scraper


def test_extract_links():

    soup = BeautifulSoup(
        search_html([1, 2, 2]),
        "lxml"
    )

    links = ForasnaScraper.extract_job_links(soup)

    assert list(links) == ["1", "2"]


def test_extract_next_page():

    soup = BeautifulSoup(
        search_html([1], NEXT),
        "lxml"
    )

    assert ForasnaScraper.extract_next_page(soup) == NEXT


def test_external_pagination_rejected():

    soup = BeautifulSoup(
        search_html([1], "https://example.com"),
        "lxml"
    )

    with pytest.raises(ValueError):
        ForasnaScraper.extract_next_page(soup)


























def test_invalid_limits():

    with pytest.raises(ValueError):
        ForasnaScraper(max_jobs=0)

    with pytest.raises(ValueError):
        ForasnaScraper(max_pages=0)


@pytest.mark.parametrize(
    "method,args",
    [
        ("scrape", ()),
        ("load_robots", ()),
        ("fetch_html", (BASE,)),
    ],
)
def test_retired_collection_blocks_network(method, args):
    scraper = make_scraper({})

    with pytest.raises(RuntimeError, match="permanently disabled"):
        getattr(scraper, method)(*args)

    scraper.client.get.assert_not_called()


def test_retired_collection_run_is_blocked():
    scraper = make_scraper({})

    with pytest.raises(RuntimeError, match="permanently disabled"):
        scraper.run()

    scraper.client.get.assert_not_called()
