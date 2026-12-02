"""Gate decision and handoff payload for `ingestion_sources` (stdlib only, unit-tested).

The gate is an explicit decision, not "the tasks finished". It either raises GateClosed (nothing may proceed) or
returns a bounded-size payload. `ready_for_dbt` inside that payload is true ONLY when the run was a complete
(non-bounded) collection of all eight sources. A bounded test run, or a run that selected a subset of sources,
returns `ready_for_dbt: false` with the reasons, so it can never be mistaken for a completion signal.
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import registry


class GateClosed(Exception):
    """The ingestion state is not clean: nothing downstream may proceed."""


def selected_units(params):
    sources = params.get("sources") or []
    endpoints = params.get("endpoints") or []
    units = []
    for unit in registry.all_units():
        if unit.source.id not in sources:
            continue
        if unit.endpoint is not None and unit.endpoint not in endpoints:
            continue
        units.append(unit)
    return units


def build_gate_result(*, params, results, still_running, workflow_run_id, logical_date, git_sha, now=None):
    now = now or datetime.now(timezone.utc)
    problems, run_ids, sources = [], {}, {}

    for unit in selected_units(params):
        res = results.get(unit.key)
        if not res or res.get("status") != "completed" or res.get("persistence_status") != "finalized":
            problems.append(f"{unit.key}: no completed/finalized result")
            continue
        run_ids[unit.key] = res["run_id"]
        sources[unit.key] = {
            "status": res.get("status"),
            "persistence_status": res.get("persistence_status"),
            "run_id": res["run_id"],
            "accepted": res.get("accepted"),
            "rejected": res.get("rejected"),
            "stop_reason": res.get("stop_reason"),
        }

    if still_running:
        problems.append(f"runs still 'running' in Bronze (would block dbt publication): {still_running}")
    if problems:
        raise GateClosed("ingestion gate closed: " + "; ".join(problems))

    expected = [unit.key for unit in registry.all_units()]
    missing = [key for key in expected if key not in run_ids]
    strategy = params.get("load_strategy")

    reasons = []
    if strategy == "bounded":
        reasons.append("bounded run: a test collection with explicit limits, not a complete load")
    if missing:
        reasons.append("not every source was collected in this run; missing: " + ", ".join(missing))

    return {
        "handoff_schema_version": registry.HANDOFF_SCHEMA_VERSION,
        "workflow_run_id": workflow_run_id,
        "source_dag_id": registry.SOURCE_DAG_ID,
        "logical_date": str(logical_date) if logical_date else None,
        "load_strategy": strategy,
        "bronze_run_ids": run_ids,
        "sources": sources,
        "expected_units": expected,
        "all_sources_complete": not missing,
        "git_sha": git_sha,
        "contract_version": registry.CONTRACT_VERSION,
        "hash_version": registry.HASH_VERSION,
        "completed_at_utc": now.astimezone(timezone.utc).isoformat(),
        "allow_partial": False,
        "ready_for_dbt": not reasons,
        "not_ready_reasons": reasons,
        "downstream_dag_id": registry.DOWNSTREAM_DAG_ID,
        "trigger_enabled": False,
    }
