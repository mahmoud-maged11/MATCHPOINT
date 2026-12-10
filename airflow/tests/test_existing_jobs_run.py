import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))
from matchpoint_ingestion import existing_run, gate, registry, runner

RUN_ID = "2e1f8308-2f57-48d4-a565-771c266321ec"
START = "2026-12-11T20:52:00+00:00"
FINISH = "2026-12-11T21:54:51+00:00"


@pytest.fixture
def evidence():
    return dict(
        run_id=RUN_ID, source_name="egyincs", collection_scope="jobs",
        status="completed", contract_version=registry.CONTRACT_VERSION,
        hash_version=registry.HASH_VERSION, load_strategy="full", started_at=START,
        finished_at=FINISH, records_received=8246, records_inserted=631,
        records_updated=0, records_unchanged=7614, records_invalid=1,
        observed_count=8245, rejected_count=1, opportunity_type_rejections=1,
        rejection_acceptance=dict(
            policy="egyincs-isolated-opportunity-type-v1", stop_reason="source_exhausted",
            source_fetched=8247, source_accepted=8245, source_invalid=1,
            duplicates=1, unpublished=0,
        ),
    )


def recover(evidence, workflow="manual__fixture", strategy="full"):
    binding = json.dumps(dict(workflow_run_id="manual__fixture", bronze_run_id=RUN_ID,
                              attempt_started_at=START, attempt_finished_at=FINISH))

    def lookup(run_id):
        assert run_id == RUN_ID
        return evidence

    return existing_run.recover(binding, workflow_run_id=workflow, strategy=strategy,
                                lookup=lookup, now=datetime(2026, 12, 12, tzinfo=timezone.utc))


def test_idempotent_read_only_result_matches_gate(evidence, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Recovery called a collector")

    monkeypatch.setattr(runner, "collect", unexpected)
    monkeypatch.setattr(runner, "run_collector", unexpected)
    result = recover(evidence)
    assert result == recover(evidence) == json.loads(json.dumps(result))
    assert result["run_id"] == RUN_ID
    assert result["unit"] == "egyincs.jobs"
    assert result["accepted"] == 8245
    unit = next(u for u in registry.SOURCES["egyincs"].units() if u.endpoint == "jobs")
    assert gate._validate_persisted_run(unit=unit, result=result, persisted=evidence,
                                        expected_strategy="full") is None


@pytest.mark.parametrize(("key", "value"), [
    ("source_name", "nti"), ("collection_scope", "lp_course"),
    ("status", "partial"), ("status", "failed"),
    ("run_id", "00000000-0000-0000-0000-000000000001"),
    ("records_received", 8245), ("observed_count", 8244),
    ("rejection_acceptance", None), ("opportunity_type_rejections", 0),
    ("finished_at", None), ("started_at", "2026-12-10T00:00:00+00:00"),
])
def test_reject_bad_bronze_evidence(evidence, key, value):
    evidence[key] = value
    with pytest.raises(runner.CollectorFailure, match="evidence rejected"):
        recover(evidence)


def test_reject_source_error_and_wrong_workflow_or_strategy(evidence):
    for kwargs in ({"workflow": "manual__other"}, {"strategy": "incremental"}):
        with pytest.raises(runner.CollectorFailure):
            recover(evidence, **kwargs)
    evidence["rejection_acceptance"]["stop_reason"] = "source_error"
    with pytest.raises(runner.CollectorFailure):
        recover(evidence)
