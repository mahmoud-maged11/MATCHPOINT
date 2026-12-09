import pytest
from uuid import uuid4

from scrapers.storage.rejection_policy import (
    DEVPOST_REJECTION_REASONS,
    RejectionPolicy,
)
from scrapers.utils.invalid_records import InvalidRecord


@pytest.mark.parametrize(
    "message,reason",
    list(DEVPOST_REJECTION_REASONS.items()) + [
        ("synthetic-sensitive-value", "unclassified"),
        ("Missing Devpost URL synthetic-sensitive-value", "unclassified"),
    ],
)
def test_safe_devpost_rejection_reason(message, reason):
    record = InvalidRecord(
        run_id=str(uuid4()),
        source_name="devpost",
        raw_payload={
            "id": 123,
            "open_state": "open",
            "description": "synthetic-sensitive-value",
        },
        error_type="ValueError",
        error_message=message,
    )

    safe = RejectionPolicy(b"x" * 32).sanitize(record)

    assert safe.record_payload["rejection_reason"] == reason
    assert safe.record_payload["id"] == "123"
    assert safe.error_code == "ValueError"
    assert safe.source_url is None
    assert safe.error_message == "Source record rejected during collection"
    assert "synthetic-sensitive-value" not in repr(safe)
    assert "description" not in safe.record_payload
