import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "dags"),
)

from historical_recovery import (
    EXPECTED_RUNS,
    HistoricalRecoveryError,
    validate_historical_snapshot,
)


def evidence():
    return {
        "source_name": "bayt",
        "runs": [
            {
                "run_id": run_id,
                "source_name": "bayt",
                "collection_scope": "default",
                "status": item["status"],
                "finished_at": item["finished_at"],
                "contract_version": "3.0.0",
                "hash_version": 1,
            }
            for run_id, item in EXPECTED_RUNS.items()
        ],
        "listing_counts": {
            run_id: item["listings"]
            for run_id, item in EXPECTED_RUNS.items()
        },
        "total_listings": 5133,
    }


def test_exact_snapshot_is_accepted_as_historical_partial():
    result = validate_historical_snapshot(**evidence())
    assert result["coverage_status"] == "historical_partial"
    assert result["fresh_collection_complete"] is False
    assert result["automatic_trigger_allowed"] is False
    assert result["historical_listing_count"] == 5133


@pytest.mark.parametrize("field,value", [
    ("source_name", "wuzzuf"),
    ("source_name", "itida"),
    ("total_listings", 5132),
    ("total_listings", 5134),
    ("total_listings", "5133"),
    ("listing_counts", {}),
    ("runs", []),
    ("runs", None),
])
def test_invalid_snapshot_is_rejected(field, value):
    data = evidence()
    data[field] = value

    with pytest.raises(HistoricalRecoveryError):
        validate_historical_snapshot(**data)


@pytest.mark.parametrize("field,value", [
    ("source_name", "nti"),
    ("collection_scope", "other"),
    ("status", "completed"),
    ("contract_version", "2.0.0"),
    ("hash_version", 2),
    ("hash_version", True),
    ("finished_at", None),
    ("run_id", "00000000-0000-0000-0000-000000000000"),
])
def test_invalid_run_evidence_is_rejected(field, value):
    data = evidence()
    data["runs"][0][field] = value

    with pytest.raises(HistoricalRecoveryError):
        validate_historical_snapshot(**data)


def test_duplicate_run_is_rejected():
    data = evidence()
    data["runs"][1] = copy.deepcopy(data["runs"][0])

    with pytest.raises(HistoricalRecoveryError):
        validate_historical_snapshot(**data)


def test_incorrect_lineage_distribution_is_rejected():
    data = evidence()
    ids = list(data["listing_counts"])
    data["listing_counts"][ids[0]] -= 1
    data["listing_counts"][ids[1]] += 1

    with pytest.raises(HistoricalRecoveryError):
        validate_historical_snapshot(**data)
