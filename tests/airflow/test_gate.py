"""Unit tests for the ingestion gate and the handoff payload (stdlib only)."""
import json
import pathlib
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "airflow" / "dags"))

from matchpoint_ingestion import gate, registry  # noqa: E402

ALL_SOURCES = list(registry.SOURCES)
ALL_ENDPOINTS = ["jobs", "lp_course"]


def params(strategy="full", sources=None, endpoints=None):
    return {"sources": sources or ALL_SOURCES, "endpoints": endpoints or ALL_ENDPOINTS, "load_strategy": strategy}


def ok_results(p):
    return {
        u.key: {"status": "completed", "persistence_status": "finalized", "run_id": f"run-{u.key}",
                "accepted": 3, "rejected": 1, "stop_reason": "exhausted"}
        for u in gate.selected_units(p)
    }


def build(p, results=None, running=(), sha="abc123"):
    return gate.build_gate_result(
        params=p, results=ok_results(p) if results is None else results, still_running=list(running),
        workflow_run_id="manual__2026-12-02", logical_date="2026-12-02T00:00:00+00:00", git_sha=sha,
        now=datetime(2026, 12, 2, 10, 30, tzinfo=timezone.utc))


def test_complete_non_bounded_run_is_the_only_ready_signal():
    out = build(params("full"))
    assert out["ready_for_dbt"] is True and out["not_ready_reasons"] == []
    assert out["all_sources_complete"] is True
    assert len(out["bronze_run_ids"]) == len(out["expected_units"]) == 9


def test_recurring_complete_run_is_ready():
    assert build(params("recurring"))["ready_for_dbt"] is True


def test_bounded_run_is_never_ready_even_when_everything_completed():
    out = build(params("bounded"))
    assert out["ready_for_dbt"] is False
    assert any("bounded" in r for r in out["not_ready_reasons"])
    assert out["all_sources_complete"] is True


def test_subset_of_sources_is_never_ready():
    out = build(params("full", sources=["un_volunteers"]))
    assert out["ready_for_dbt"] is False and out["all_sources_complete"] is False
    assert "wuzzuf" in " ".join(out["not_ready_reasons"])


def test_missing_egyincs_endpoint_is_not_complete():
    out = build(params("full", endpoints=["lp_course"]))
    assert out["ready_for_dbt"] is False
    assert "egyincs.jobs" in " ".join(out["not_ready_reasons"])


@pytest.mark.parametrize("mutation", [
    {"status": "partial"}, {"status": "failed"}, {"status": "running"},
    {"persistence_status": "pending"}, {"persistence_status": None},
])
def test_any_unfinished_selected_unit_closes_the_gate(mutation):
    p = params("full")
    results = ok_results(p)
    results["bayt"] = {**results["bayt"], **mutation}
    with pytest.raises(gate.GateClosed, match="bayt"):
        build(p, results)


def test_missing_result_closes_the_gate():
    p = params("full")
    results = ok_results(p)
    results["nti"] = None
    with pytest.raises(gate.GateClosed, match="nti"):
        build(p, results)


def test_a_run_left_running_closes_the_gate_even_if_all_collectors_completed():
    with pytest.raises(gate.GateClosed, match="still 'running'"):
        build(params("full"), running=[["9503ad95", "un_volunteers"]])


def test_handoff_fields_requested_by_the_downstream_owners():
    out = build(params("full"), sha="deadbeef")
    assert out["handoff_schema_version"] == 1
    assert out["workflow_run_id"] == "manual__2026-12-02"
    assert out["source_dag_id"] == "ingestion_sources"
    assert out["git_sha"] == "deadbeef"
    assert out["contract_version"] == "3.0.0" and out["hash_version"] == 1
    assert out["completed_at_utc"] == "2026-12-02T10:30:00+00:00"
    assert out["allow_partial"] is False
    assert set(out["sources"]) == set(out["bronze_run_ids"]) == set(out["expected_units"])
    assert out["sources"]["wuzzuf"]["status"] == "completed"
    assert out["sources"]["wuzzuf"]["run_id"] == "run-wuzzuf"


def test_downstream_dag_name_is_fixed_and_the_trigger_is_disabled():
    out = build(params("full"))
    assert out["downstream_dag_id"] == "matchpoint_downstream"
    assert out["trigger_enabled"] is False


def test_payload_is_small_and_json_serializable():
    out = build(params("full"))
    assert len(json.dumps(out)) < 8000


def test_registry_declares_the_agreed_contract_values():
    assert registry.CONTRACT_VERSION == "3.0.0"
    assert registry.HASH_VERSION == 1
    assert registry.HANDOFF_SCHEMA_VERSION == 1
    assert registry.DOWNSTREAM_DAG_ID == "matchpoint_downstream"
