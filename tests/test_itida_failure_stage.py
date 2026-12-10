"""Safe stage diagnostics retain earlier records as blocking partial evidence."""

import pytest

from scrapers.sources.itida import ITIDAScraper


@pytest.mark.parametrize("failing_stage,expected", [
    ("load_robots", "robots"),
    ("collect_programs", "programs"),
    ("collect_events", "events"),
])
def test_itida_reports_allowlisted_failure_stage(monkeypatch, failing_stage, expected):
    scraper = ITIDAScraper(max_jobs=2, max_pages=1)
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    monkeypatch.setattr(scraper, "load_robots", lambda: None)
    monkeypatch.setattr(scraper, "collect_programs", lambda *_: [])
    monkeypatch.setattr(scraper, "collect_events", lambda *_: [])
    def fail(*_):
        raise KeyError("private-key-must-not-appear")
    monkeypatch.setattr(scraper, failing_stage, fail)
    try:
        with pytest.raises(KeyError):
            scraper.scrape()
        assert scraper.stop_reason == "source_error"
        assert len(messages) == 1
        template, args = messages[0]
        assert "itida_collection_failure" in template
        assert args == (expected, "KeyError", "not_connection")
        assert "private-key" not in template
    finally:
        scraper.client.close()


def test_later_event_detail_failure_retains_completed_program_and_event(monkeypatch):
    from unittest.mock import Mock

    scraper = ITIDAScraper(max_jobs=4, max_pages=1)
    scraper.load_robots = Mock()
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    def fetch(url):
        if url == scraper.PROGRAMS_URL:
            return '<main><a href="https://itida.gov.eg/English/Programs/StudentSummerTraining/Pages/default.aspx">Summer Training</a></main>'
        if url.endswith("StudentSummerTraining/Pages/default.aspx"):
            return '<main><h1 class="briefHeader">Summer Training</h1><div class="ms-rtestate-field">Training for students.</div></main>'
        if url == scraper.EVENTS_URL:
            return '<main><h4 class="listingHeader"><a href="/English/MediaCenter/Events/Pages/first-event.aspx">First</a></h4><h4 class="listingHeader"><a href="/English/MediaCenter/Events/Pages/second-event.aspx">Second</a></h4></main>'
        if url.endswith("first-event.aspx"):
            return '<main><div class="EventItemDev"><h4>AI Workshop</h4><div>Start Date: 20/11/2026</div><div>End Date: 21/11/2026</div><div>Location: Cairo</div><div>Category: Workshop</div></div><div class="innerPageContent">Learn AI.</div></main>'
        raise KeyError("private event traversal detail")
    scraper.fetch_html = Mock(side_effect=fetch)
    try:
        result = scraper.scrape()
        assert len(result) == 2
        assert result[0].organization == "ITIDA"
        assert result[1].organization == "ITIDA"
        assert scraper.stop_reason == "source_error"
        assert scraper.stats["accepted"] == 2
        assert messages[0][1] == ("event_detail", "KeyError", "not_connection")
    finally:
        scraper.client.close()


@pytest.mark.parametrize("stage", ["event_listing_get", "event_page_post"])
def test_connection_diagnostic_preserves_partial_and_privacy(monkeypatch, stage):
    import requests
    scraper = ITIDAScraper()
    messages = []
    monkeypatch.setattr(scraper.logger, "error", lambda template, *args: messages.append((template, args)))
    monkeypatch.setattr(scraper, "load_robots", lambda: None)
    def programs(*_):
        scraper._collected_results.append("accepted-sentinel")
        return ["accepted-sentinel"]
    def events(*_):
        scraper._diagnostic_stage = stage
        raise requests.ConnectionError("secret-url-token")
    monkeypatch.setattr(scraper, "collect_programs", programs)
    monkeypatch.setattr(scraper, "collect_events", events)
    try:
        assert scraper.scrape() == ["accepted-sentinel"]
        assert scraper.stop_reason == "source_error"
        assert messages[0][1] == (stage, "ConnectionError", "connection_error")
        assert "secret-url-token" not in str(messages)
    finally:
        scraper.client.close()


def test_only_verified_establishment_failure_is_retried(monkeypatch):
    import requests
    from urllib3.exceptions import MaxRetryError, NewConnectionError
    from unittest.mock import Mock
    scraper = ITIDAScraper()
    response = object()
    error = requests.ConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "private")))
    monkeypatch.setattr(scraper.client, "post", Mock(side_effect=[error, response]))
    try:
        assert scraper._post_event_page({"state": "unchanged"}) is response
        assert scraper.client.post.call_count == 2
        assert scraper.client.post.call_args_list[0] == scraper.client.post.call_args_list[1]
        scraper.client.post = Mock(side_effect=error)
        with pytest.raises(requests.ConnectionError):
            scraper._post_event_page({})
        assert scraper.client.post.call_count == 2
        scraper.client.post = Mock(side_effect=requests.ConnectionError("uncertain delivery"))
        with pytest.raises(requests.ConnectionError):
            scraper._post_event_page({})
        assert scraper.client.post.call_count == 1
    finally:
        scraper.client.close()
