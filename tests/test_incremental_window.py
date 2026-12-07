from datetime import datetime, timedelta, timezone

import pytest

from scrapers.incremental_window import (
    IncrementalWindow,
    PaginationEvidence,
    parse_modified_gmt,
)

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
CHECKPOINT = NOW - timedelta(hours=1)


def make_window():
    return IncrementalWindow.from_checkpoint(CHECKPOINT, now=NOW)


def record(identifier, modified="2026-12-07T11:30:00"):
    return {"id": identifier, "modified_gmt": modified}


def test_window_overlap_and_safety_lag():
    window = make_window()
    assert window.lower == CHECKPOINT - timedelta(minutes=5)
    assert window.upper == NOW - timedelta(minutes=2)


def test_api_parameters_are_stable():
    params = make_window().api_params()
    assert params["orderby"] == "id"
    assert params["order"] == "asc"
    assert params["modified_after"].endswith("Z")
    assert params["modified_before"].endswith("Z")


def test_naive_checkpoint_rejected():
    with pytest.raises(ValueError):
        IncrementalWindow.from_checkpoint(
            datetime(2026, 12, 7, 11),
            now=NOW,
        )


def test_future_checkpoint_rejected():
    with pytest.raises(ValueError):
        IncrementalWindow.from_checkpoint(
            NOW + timedelta(minutes=1),
            now=NOW,
        )


def test_invalid_modified_timestamp_rejected():
    with pytest.raises(ValueError):
        parse_modified_gmt("not-a-date")


def test_non_utc_timestamp_rejected():
    with pytest.raises(ValueError):
        parse_modified_gmt("2026-12-07T11:30:00+02:00")


def test_complete_pagination():
    evidence = PaginationEvidence(make_window(), page_size=2)
    evidence.observe(
        page=1, records=[record(1), record(2)],
        total=3, total_pages=2,
    )
    evidence.observe(
        page=2, records=[record(3)],
        total=3, total_pages=2,
    )
    assert evidence.boundary_verified


def test_empty_pagination():
    evidence = PaginationEvidence(make_window(), page_size=2)
    evidence.observe(page=1, records=[], total=0, total_pages=0)
    assert evidence.boundary_verified


def test_duplicate_id_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    evidence.observe(
        page=1, records=[record(1), record(2)],
        total=3, total_pages=2,
    )
    with pytest.raises(ValueError):
        evidence.observe(
            page=2, records=[record(2)],
            total=3, total_pages=2,
        )
    assert evidence.failed
    assert not evidence.boundary_verified


def test_changed_total_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    evidence.observe(
        page=1, records=[record(1), record(2)],
        total=3, total_pages=2,
    )
    with pytest.raises(ValueError):
        evidence.observe(
            page=2, records=[record(3)],
            total=4, total_pages=2,
        )


def test_missing_record_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    with pytest.raises(ValueError):
        evidence.observe(
            page=1, records=[record(1)],
            total=2, total_pages=1,
        )
    assert evidence.failed


def test_outside_window_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    with pytest.raises(ValueError):
        evidence.observe(
            page=1,
            records=[record(1, "2026-12-07T11:59:00")],
            total=1, total_pages=1,
        )


def test_unordered_ids_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    with pytest.raises(ValueError):
        evidence.observe(
            page=1, records=[record(2), record(1)],
            total=2, total_pages=1,
        )


def test_page_sequence_enforced():
    evidence = PaginationEvidence(make_window(), page_size=2)
    with pytest.raises(ValueError):
        evidence.observe(page=2, records=[], total=0, total_pages=0)
    assert evidence.failed


def test_changed_page_metadata_rejected():
    evidence = PaginationEvidence(make_window(), page_size=2)
    with pytest.raises(ValueError):
        evidence.observe(
            page=1, records=[record(1), record(2)],
            total=3, total_pages=1,
        )


def test_pagination_cannot_continue_after_completion():
    evidence = PaginationEvidence(make_window(), page_size=2)
    evidence.observe(page=1, records=[], total=0, total_pages=0)
    with pytest.raises(ValueError):
        evidence.observe(page=2, records=[], total=0, total_pages=0)


def test_negative_overlap_rejected():
    with pytest.raises(ValueError):
        IncrementalWindow.from_checkpoint(
            CHECKPOINT, now=NOW,
            overlap=timedelta(seconds=-1),
        )


def test_naive_record_timestamp_is_normalized_as_utc():
    parsed = parse_modified_gmt("2026-12-07T11:30:00")
    assert parsed.tzinfo == timezone.utc
