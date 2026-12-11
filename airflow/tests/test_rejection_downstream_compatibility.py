"""The existing downstream verifier accepts only completed, identity-valid runs."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))
from downstream_orchestration import (
    ConfigurationError, REQUIRED_COLLECTION_UNITS, RunIdentity,
    verify_operational_evidence,
)


def _evidence(*, jobs_status="completed"):
    now = datetime.now(timezone.utc)
    ids = tuple(str(uuid4()) for _ in REQUIRED_COLLECTION_UNITS)
    sources = {}
    rows = []
    for run_id, (source, scope) in zip(ids, sorted(REQUIRED_COLLECTION_UNITS)):
        metadata = {"run_id": run_id, "source_name": source, "collection_scope": scope}
        if (source, scope) == ("egyincs", "jobs"):
            metadata.update({"status": jobs_status, "accepted": 7614, "rejected": 1,
                            "stop_reason": "source_exhausted",
                            "rejection_policy": "egyincs-isolated-opportunity-type-v1"})
        sources[source if scope == "default" else f"{source}.{scope}"] = metadata
        status = jobs_status if (source, scope) == ("egyincs", "jobs") else "completed"
        rows.append([run_id, source, scope, status, now - timedelta(minutes=3), now,
                     "3.0.0", 1, "full"])
    identity = RunIdentity("manual__downstream-compatibility", "a" * 40, ids)
    class Connection:
        def execute(self, sql, params=None): return self
        def fetchone(self): return ("matchpoint",)
        def fetchall(self): return rows
    config = SimpleNamespace(expected_database="matchpoint")
    return config, identity, {"load_strategy": "full", "sources": sources}, Connection()


def test_downstream_accepts_completed_run_with_authorized_rejection_metadata():
    verify_operational_evidence(*_evidence())


def test_downstream_still_rejects_partial_run_with_rejection_metadata():
    with pytest.raises(ConfigurationError, match="Incompatible operational Bronze evidence"):
        verify_operational_evidence(*_evidence(jobs_status="partial"))
