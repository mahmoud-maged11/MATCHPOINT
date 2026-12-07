import sys
from pathlib import Path
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from matchpoint_ingestion import gate, registry


@pytest.mark.parametrize("unit", registry.all_units(), ids=lambda u: u.key)
def test_partial_bronze_run_cannot_be_promoted(unit):
    run_id = str(uuid4())

    persisted = {
        "run_id": run_id,
        "source_name": unit.source.id,
        "collection_scope": unit.endpoint or "default",
        "status": "partial",
        "contract_version": registry.CONTRACT_VERSION,
        "hash_version": registry.HASH_VERSION,
        "load_strategy": "bounded",
    }

    result = {
        "operation": "collection",
        "run_id": run_id,
        "status": "completed",
        "persistence_status": "finalized",
    }

    assert gate._validate_persisted_run(
        unit=unit,
        result=result,
        persisted=persisted,
        expected_strategy="bounded",
    ) == "persisted collection run is not completed"
