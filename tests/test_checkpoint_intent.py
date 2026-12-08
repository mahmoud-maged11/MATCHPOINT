from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest

from scrapers.checkpoint_intent import CheckpointIntent


NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
RUN_ID = uuid4()
PREVIOUS_RUN_ID = uuid4()


def test_existing_checkpoint_builds_incremental_intent():
    checkpoint = {
        "type": "timestamp",
        "value": {"modified_gmt": "2026-12-07T09:00:00Z"},
        "last_successful_run_id": str(PREVIOUS_RUN_ID),
    }

    intent = CheckpointIntent.build(
        run_id=RUN_ID,
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=checkpoint,
        bootstrap=False,
        now=NOW,
    )

    assert intent.previous_run_id == PREVIOUS_RUN_ID
    assert intent.previous_watermark == datetime(
        2026, 12, 7, 9, 0, tzinfo=timezone.utc
    )
    assert intent.target_watermark == datetime(
        2026, 12, 7, 9, 58, tzinfo=timezone.utc
    )


def test_legacy_checkpoint_builds_incremental_intent():
    checkpoint = {
        "type": "timestamp",
        "value": {"timestamp": "2026-12-07T09:00:00+00:00"},
        "last_successful_run_id": str(PREVIOUS_RUN_ID),
    }

    intent = CheckpointIntent.build(
        run_id=RUN_ID,
        source_name="egyincs",
        collection_scope="lp_course",
        checkpoint=checkpoint,
        bootstrap=False,
        now=NOW,
    )

    assert intent.previous_run_id == PREVIOUS_RUN_ID
    assert intent.previous_watermark == datetime(
        2026, 12, 7, 9, 0, tzinfo=timezone.utc
    )


def test_ambiguous_checkpoint_keys_rejected():
    checkpoint = {
        "type": "timestamp",
        "value": {
            "timestamp": "2026-12-07T09:00:00Z",
            "modified_gmt": "2026-12-07T09:00:00Z",
        },
        "last_successful_run_id": str(PREVIOUS_RUN_ID),
    }

    with pytest.raises(ValueError):
        CheckpointIntent.build(
            run_id=RUN_ID,
            source_name="egyincs",
            collection_scope="jobs",
            checkpoint=checkpoint,
            bootstrap=False,
            now=NOW,
        )


def test_missing_checkpoint_requires_explicit_bootstrap():
    with pytest.raises(ValueError, match="explicit bootstrap"):
        CheckpointIntent.build(
            run_id=RUN_ID,
            source_name="egyincs",
            collection_scope="jobs",
            checkpoint=None,
            bootstrap=False,
            now=NOW,
        )


def test_explicit_bootstrap_creates_epoch_intent():
    intent = CheckpointIntent.build(
        run_id=RUN_ID,
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=None,
        bootstrap=True,
        now=NOW,
    )
    assert intent.previous_run_id is None
    assert intent.previous_watermark.year == 1970


def test_bootstrap_cannot_replace_existing_checkpoint():
    checkpoint = {
        "type": "timestamp",
        "value": {"modified_gmt": "2026-12-07T09:00:00Z"},
        "last_successful_run_id": str(PREVIOUS_RUN_ID),
    }
    with pytest.raises(ValueError, match="cannot replace"):
        CheckpointIntent.build(
            run_id=RUN_ID,
            source_name="egyincs",
            collection_scope="jobs",
            checkpoint=checkpoint,
            bootstrap=True,
            now=NOW,
        )


def test_intent_metadata_round_trip():
    intent = CheckpointIntent.build(
        run_id=RUN_ID,
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=None,
        bootstrap=True,
        now=NOW,
    )
    assert CheckpointIntent.from_metadata(intent.to_metadata()) == intent


def test_intent_rejects_wrong_run_binding():
    intent = CheckpointIntent.build(
        run_id=RUN_ID,
        source_name="egyincs",
        collection_scope="jobs",
        checkpoint=None,
        bootstrap=True,
        now=NOW,
    )
    with pytest.raises(ValueError, match="binding mismatch"):
        intent.validate_binding(
            run_id=uuid4(),
            source_name="egyincs",
            collection_scope="jobs",
        )


@pytest.mark.parametrize("scope", ["all", "invalid", ""])
def test_intent_rejects_unsupported_scope(scope):
    with pytest.raises(ValueError, match="Unsupported"):
        CheckpointIntent.build(
            run_id=RUN_ID,
            source_name="egyincs",
            collection_scope=scope,
            checkpoint=None,
            bootstrap=True,
            now=NOW,
        )


def test_intent_rejects_invalid_checkpoint_type():
    checkpoint = {
        "type": "cursor",
        "value": {"cursor": "abc"},
        "last_successful_run_id": str(PREVIOUS_RUN_ID),
    }
    with pytest.raises(ValueError, match="timestamp checkpoint"):
        CheckpointIntent.build(
            run_id=RUN_ID,
            source_name="egyincs",
            collection_scope="jobs",
            checkpoint=checkpoint,
            bootstrap=False,
            now=NOW,
        )
