import pytest

from scrapers.storage.rejection_policy import (
    ITIDA_REJECTION_REASONS,
    RejectionPolicy,
)
from scrapers.utils.invalid_records import InvalidRecord


@pytest.mark.parametrize(
    "message, expected",
    list(ITIDA_REJECTION_REASONS.items()) + [
        ("Unrecognized sensitive diagnostic", "unclassified"),
    ],
)
def test_itida_safe_rejection_reason(message, expected):
    record = InvalidRecord(
        run_id="11111111-1111-4111-8111-111111111111",
        source_name="itida",
        source_url="https://itida.gov.eg/English/Pages/Event.aspx",
        raw_payload={
            "page_type": "event",
            "slug": "fixture-event",
            "private_content": "synthetic-sensitive-content",
        },
        error_type="ValueError",
        error_message=message,
    )

    result = RejectionPolicy(b"x" * 32).sanitize(record)

    assert result.record_payload["rejection_reason"] == expected
    assert result.source_opportunity_id == "event:fixture-event"
    assert result.source_url is None
    assert result.record_payload["policy_version"] == 1
    assert "private_content" not in result.record_payload
    assert result.error_message == "Source record rejected during collection"
    assert len(result.record_payload["evidence_fingerprint"]) == 64
