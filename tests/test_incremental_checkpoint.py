import pytest

from scrapers.storage import bronze


VALID = {
    "type": "timestamp",
    "value": {"modified_gmt": "2026-12-07T11:58:00Z"},
}


@pytest.mark.parametrize("value,expected", [
    (
        "2026-12-07T11:58:00Z",
        "2026-12-07T11:58:00Z",
    ),
    (
        "2026-12-07T11:58:00+00:00",
        "2026-12-07T11:58:00Z",
    ),
])
def test_checkpoint_normalization(value, expected):
    kind, result = bronze._normalize_checkpoint({
        "type": "timestamp",
        "value": {"modified_gmt": value},
    })
    assert kind == "timestamp"
    assert result["modified_gmt"] == expected


@pytest.mark.parametrize("checkpoint", [
    {},
    {"type": "cursor", "value": {"id": 10}},
    {"type": "timestamp", "value": {}},
    {"type": "timestamp", "value": {"modified_gmt": "invalid"}},
    {"type": "timestamp", "value": {"modified_gmt": "2026-12-07T11:00:00"}},
    {"type": "timestamp", "value": {"modified_gmt": "2026-12-07T11:00:00+02:00"}},
    {"type": "timestamp", "value": {"modified_gmt": "2026-12-07T11:00:00.123Z"}},
])
def test_invalid_checkpoint_rejected(checkpoint):
    with pytest.raises(ValueError):
        bronze._normalize_checkpoint(checkpoint)


def test_legacy_timestamp_checkpoint_normalizes_to_canonical():
    kind, result = bronze._normalize_checkpoint({
        "type": "timestamp",
        "value": {"timestamp": "2026-11-27T11:48:25+00:00"},
    })
    assert kind == "timestamp"
    assert result == {"modified_gmt": "2026-11-27T11:48:25Z"}


@pytest.mark.parametrize("value", [
    {"timestamp": "2026-11-27T11:48:25+00:00",
     "modified_gmt": "2026-11-27T11:48:25Z"},
    {"timestamp": "2026-11-27T11:48:25"},
    {"timestamp": "2026-11-27T11:48:25+02:00"},
    {"timestamp": "2026-11-27T11:48:25.123Z"},
])
def test_ambiguous_or_invalid_legacy_checkpoint_rejected(value):
    with pytest.raises(ValueError):
        bronze._normalize_checkpoint({
            "type": "timestamp",
            "value": value,
        })


def test_incremental_requires_checkpoint(monkeypatch):
    monkeypatch.setattr(
        bronze,
        "connect",
        lambda: pytest.fail("Database connection must not occur"),
    )

    with pytest.raises(ValueError):
        bronze.persist_collection(
            [],
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="incremental",
            run_id="00000000-0000-0000-0000-000000000099",
        )


def test_bounded_run_rejects_checkpoint(monkeypatch):
    monkeypatch.setattr(
        bronze,
        "connect",
        lambda: pytest.fail("Database connection must not occur"),
    )

    with pytest.raises(ValueError):
        bronze.persist_collection(
            [],
            source="egyincs",
            scope="jobs",
            mode="api",
            strategy="bounded",
            run_id="00000000-0000-0000-0000-000000000099",
            checkpoint=VALID,
        )
