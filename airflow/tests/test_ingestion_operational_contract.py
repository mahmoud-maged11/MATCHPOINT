import sys
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from matchpoint_ingestion import gate, registry
from downstream_orchestration import REQUIRED_COLLECTION_UNITS


def _complete_evidence(units):
    results = {}
    persisted = {}
    for unit in units:
        run_id = str(uuid4())
        results[unit.key] = {
            "operation": "collection",
            "run_id": run_id,
            "status": "completed",
            "persistence_status": "finalized",
            "accepted": 1,
            "rejected": 0,
        }
        persisted[unit.key] = {
            "run_id": run_id,
            "source_name": unit.source.id,
            "collection_scope": unit.endpoint or "default",
            "status": "completed",
            "contract_version": registry.CONTRACT_VERSION,
            "hash_version": registry.HASH_VERSION,
            "load_strategy": "full",
            "started_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
    return results, persisted


def test_active_registry_is_exactly_six_sources_and_seven_units():
    assert set(registry.SOURCES) == {
        "devpost",
        "wuzzuf",
        "forasna",
        "egyincs",
        "itida",
        "nti",
    }
    assert len(registry.all_units()) == 7
    assert frozenset(
        (unit.source.id, unit.endpoint or "default") for unit in registry.all_units()
    ) == REQUIRED_COLLECTION_UNITS
    assert {unit.key for unit in registry.all_units()} == {
        "devpost",
        "wuzzuf",
        "forasna",
        "egyincs.jobs",
        "egyincs.lp_course",
        "itida",
        "nti",
    }


@pytest.mark.parametrize("retired", ["bayt", "un_volunteers", "amideast", "unknown"])
def test_retired_or_unknown_source_selection_fails_closed(retired):
    with pytest.raises(gate.GateClosed, match="retired or unsupported"):
        gate.selected_units({"sources": [retired], "endpoints": ["jobs", "lp_course"]})


def test_complete_operational_handoff_is_explicitly_versioned():
    units = registry.all_units()
    results, persisted = _complete_evidence(units)
    handoff = gate.build_gate_result(
        params={
            "sources": list(registry.SOURCES),
            "endpoints": ["jobs", "lp_course"],
            "load_strategy": "full",
        },
        results=results,
        persisted_runs=persisted,
        still_running=[],
        workflow_run_id="test-operational-run",
        logical_date=None,
        git_sha="a" * 40,
    )

    assert handoff["ready_for_dbt"] is True
    assert handoff["handoff_schema_version"] == registry.HANDOFF_SCHEMA_VERSION
    assert handoff["operational_contract_version"] == "matchpoint-operational-v2"
    assert len(handoff["bronze_run_ids"]) == 7
    assert set(handoff["sources"]) == {unit.key for unit in units}


def test_selected_subset_cannot_become_operationally_ready():
    units = registry.all_units()
    selected = [unit for unit in units if unit.source.id != "nti"]
    results, persisted = _complete_evidence(selected)
    handoff = gate.build_gate_result(
        params={
            "sources": [source for source in registry.SOURCES if source != "nti"],
            "endpoints": ["jobs", "lp_course"],
            "load_strategy": "full",
        },
        results=results,
        persisted_runs=persisted,
        still_running=[],
        workflow_run_id="test-partial-run",
        logical_date=None,
        git_sha="b" * 40,
    )

    assert handoff["ready_for_dbt"] is False
    assert handoff["all_sources_complete"] is False
    assert "nti" in handoff["not_ready_reasons"][0]


def test_unexpected_retired_collection_evidence_is_rejected():
    units = registry.all_units()
    results, persisted = _complete_evidence(units)
    results["bayt"] = {"run_id": str(uuid4())}

    with pytest.raises(gate.GateClosed, match="unexpected or retired unit"):
        gate.build_gate_result(
            params={
                "sources": list(registry.SOURCES),
                "endpoints": ["jobs", "lp_course"],
                "load_strategy": "full",
            },
            results=results,
            persisted_runs=persisted,
            still_running=[],
            workflow_run_id="test-unexpected-run",
            logical_date=None,
            git_sha="c" * 40,
        )


@pytest.mark.parametrize("scenario", ["expired", "future", "missing", "naive", "reversed"])
def test_invalid_operational_timestamps_block_trigger(scenario):
    results, persisted = _complete_evidence(registry.all_units())
    evidence = next(iter(persisted.values()))
    now = datetime.now(timezone.utc)

    if scenario == "expired":
        evidence["started_at"] = (now - timedelta(hours=73)).isoformat()
    elif scenario == "future":
        evidence["finished_at"] = (now + timedelta(hours=1)).isoformat()
    elif scenario == "missing":
        evidence.pop("started_at")
    elif scenario == "naive":
        evidence["started_at"] = now.replace(tzinfo=None).isoformat()
    else:
        evidence["started_at"] = (now + timedelta(minutes=1)).isoformat()

    handoff = gate.build_gate_result(
        params={
            "sources": list(registry.SOURCES),
            "endpoints": ["jobs", "lp_course"],
            "load_strategy": "full",
        },
        results=results,
        persisted_runs=persisted,
        still_running=[],
        workflow_run_id="test-invalid-evidence",
        logical_date=None,
        git_sha="a" * 40,
        now=now,
    )
    assert handoff["ready_for_dbt"] is False
    assert handoff["trigger_enabled"] is False


@pytest.mark.parametrize("strategy", ["bounded", "recurring"])
def test_operational_strategy_trigger_policy(strategy):
    units = registry.all_units()
    results, persisted = _complete_evidence(units)

    for unit in units:
        persisted[unit.key]["load_strategy"] = (
            unit.source.recurring_strategy
            if strategy == "recurring" else strategy
        )

    handoff = gate.build_gate_result(
        params={
            "sources": list(registry.SOURCES),
            "endpoints": ["jobs", "lp_course"],
            "load_strategy": strategy,
        },
        results=results,
        persisted_runs=persisted,
        still_running=[],
        workflow_run_id="test-non-full",
        logical_date=None,
        git_sha="a" * 40,
    )
    assert handoff["ready_for_dbt"] is (strategy == "recurring")
    assert handoff["trigger_enabled"] is (strategy == "recurring")


@pytest.mark.parametrize("scenario", [
    "wrong_strategy", "mixed_strategy", "partial",
    "running", "expired", "zero_uuid",
])
def test_recurring_rejects_invalid_evidence(scenario):
    units = registry.all_units()
    results, persisted = _complete_evidence(units)

    for unit in units:
        persisted[unit.key]["load_strategy"] = unit.source.recurring_strategy

    key = "egyincs.jobs"
    running = []

    if scenario == "wrong_strategy":
        persisted["wuzzuf"]["load_strategy"] = "incremental"
    elif scenario == "mixed_strategy":
        persisted[key]["load_strategy"] = "full"
    elif scenario == "partial":
        persisted[key]["status"] = "partial"
    elif scenario == "running":
        running = [persisted[key]["run_id"]]
    elif scenario == "expired":
        persisted[key]["started_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=73)
        ).isoformat()
    elif scenario == "zero_uuid":
        zero = "00000000-0000-0000-0000-000000000000"
        persisted[key]["run_id"] = zero
        results[key]["run_id"] = zero

    kwargs = dict(
        params={
            "sources": list(registry.SOURCES),
            "endpoints": ["jobs", "lp_course"],
            "load_strategy": "recurring",
        },
        results=results,
        persisted_runs=persisted,
        still_running=running,
        workflow_run_id="test-recurring-invalid",
        logical_date=None,
        git_sha="a" * 40,
    )

    if scenario in ("expired", "zero_uuid"):
        handoff = gate.build_gate_result(**kwargs)
        assert handoff["ready_for_dbt"] is False
        assert handoff["trigger_enabled"] is False
    else:
        with pytest.raises(gate.GateClosed):
            gate.build_gate_result(**kwargs)
