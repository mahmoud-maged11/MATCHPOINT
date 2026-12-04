import pytest

from scrapers.sources.itida import ITIDAScraper, StopReason
from scrapers.sources.itida_mapper import ITIDAMapper


def program_link(slug):
    return (
        '<a href="/English/Programs/'
        + slug
        + '/Pages/default.aspx">Program</a>'
    )


def test_reviewed_pages_are_not_unknown():
    html = "".join(
        program_link(slug)
        for slug in ITIDAScraper.OUT_OF_SCOPE_PROGRAMS
    )
    html += program_link("graduation")
    html += program_link("future-unclassified-program")

    links, unknown = (
        ITIDAScraper.extract_program_links_with_diagnostics(html)
    )

    assert len(links) == 1
    assert unknown == ["future-unclassified-program"]


def test_exclusions_do_not_overlap_supported_programs():
    assert not (
        ITIDAScraper.OUT_OF_SCOPE_PROGRAMS
        & set(ITIDAMapper.PROGRAM_TYPES)
    )



def test_accelerator_is_supported_training():
    links, unknown = (
        ITIDAScraper.extract_program_links_with_diagnostics(
            program_link("acceleratorprogram")
        )
    )

    assert len(links) == 1
    assert unknown == []
    assert ITIDAMapper.PROGRAM_TYPES["acceleratorprogram"] == "training"


def test_final_classification_counts():
    assert len(ITIDAMapper.PROGRAM_TYPES) == 11
    assert len(ITIDAScraper.OUT_OF_SCOPE_PROGRAMS) == 15


def test_future_unknown_program_remains_unclassified():
    links, unknown = (
        ITIDAScraper.extract_program_links_with_diagnostics(
            program_link("future-unknown-program")
        )
    )

    assert links == []
    assert unknown == ["future-unknown-program"]


@pytest.mark.parametrize(
    "first,second",
    [
        (StopReason.PARSING_ERROR, StopReason.SOURCE_ERROR),
        (StopReason.SOURCE_ERROR, StopReason.PARSING_ERROR),
    ],
)
def test_source_error_priority(first, second):
    scraper = ITIDAScraper(max_jobs=None, max_pages=None)
    scraper._running = True
    scraper._collection_issue = None
    scraper.stats = {"scope_results": {}}

    try:
        scraper.report_scope("programs", first, [])
        scraper.report_scope("events", second, [])

        assert scraper._collection_issue == StopReason.SOURCE_ERROR

        reports = scraper.stats["scope_results"]

        assert reports["programs"]["stop_reason"] == first.value
        assert reports["events"]["stop_reason"] == second.value
        assert not reports["programs"]["completed"]
        assert not reports["events"]["completed"]

    finally:
        scraper._running = False
        scraper.client.close()
