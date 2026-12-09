"""Gate decision and handoff payload for `ingestion_sources` (stdlib only, unit-tested).

The gate is an explicit decision, not "the tasks finished". It either raises GateClosed (nothing may proceed) or
returns a bounded-size payload. `ready_for_dbt` inside that payload is true ONLY when the run was a complete
(full or recurring) collection of all seven active collection units. A bounded test run, or a run that selected a subset,
returns `ready_for_dbt: false` with the reasons, so it can never be mistaken for a completion signal.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from . import registry


class GateClosed(Exception):
    """The ingestion state is not clean: nothing downstream may proceed."""


def selected_units(params):
    sources = params.get("sources") or []
    endpoints = params.get("endpoints") or []
    if not isinstance(sources, (list, tuple)) or any(
        source not in registry.SOURCES for source in sources
    ):
        raise GateClosed("source selection contains a retired or unsupported source")
    valid_endpoints = {
        unit.endpoint for unit in registry.all_units() if unit.endpoint is not None
    }
    if not isinstance(endpoints, (list, tuple)) or any(
        endpoint not in valid_endpoints for endpoint in endpoints
    ):
        raise GateClosed("endpoint selection is unsupported")
    units = []
    for unit in registry.all_units():
        if unit.source.id not in sources:
            continue
        if unit.endpoint is not None and unit.endpoint not in endpoints:
            continue
        units.append(unit)
    return units


def _expected_strategy(params, unit):
    strategy = params.get("load_strategy")
    if strategy == "recurring":
        return unit.source.recurring_strategy
    return strategy


def _validate_persisted_run(*, unit, result, persisted, expected_strategy):
    if not isinstance(result, dict):
        return "collector result is not a mapping"
    if result.get("operation") != "collection":
        return "collector operation is not a collection run"
    run_id = result.get("run_id")
    try:
        normalized_run_id = str(UUID(str(run_id)))
    except (ValueError, AttributeError, TypeError):
        return "collector run ID is not a UUID"
    if result.get("status") != "completed" or result.get("persistence_status") != "finalized":
        return "collector result is not completed/finalized"
    if not isinstance(persisted, dict):
        return "persisted collection-run record is unavailable"
    if persisted.get("run_id") != normalized_run_id:
        return "persisted run ID does not match the collector result"
    if persisted.get("source_name") != unit.source.id:
        return "persisted source identity does not match the collection unit"
    expected_scope = unit.endpoint or "default"
    if persisted.get("collection_scope") != expected_scope:
        return "persisted collection scope does not match the collection unit"
    if persisted.get("status") != "completed":
        return "persisted collection run is not completed"
    if persisted.get("contract_version") != registry.CONTRACT_VERSION:
        return "persisted contract version is incompatible"
    if persisted.get("hash_version") != registry.HASH_VERSION:
        return "persisted hash version is incompatible"
    if persisted.get("load_strategy") != expected_strategy:
        return "persisted load strategy is incompatible"
    return None


def build_gate_result(*, params, results, persisted_runs, still_running, workflow_run_id, logical_date, git_sha, now=None):
    now = now or datetime.now(timezone.utc)
    problems, run_ids, sources = [], [], {}
    seen_run_ids = set()
    units = selected_units(params)
    expected_keys = {unit.key for unit in units}
    if not isinstance(results, dict) or not isinstance(persisted_runs, dict):
        raise GateClosed("collection evidence is unavailable")
    if set(results) - expected_keys or set(persisted_runs) - expected_keys:
        raise GateClosed("collection evidence contains an unexpected or retired unit")

    for unit in units:
        res = results.get(unit.key)
        run_id = res.get("run_id") if isinstance(res, dict) else None
        if isinstance(run_id, str):
            try:
                normalized_run_id = str(UUID(run_id))
            except (ValueError, AttributeError, TypeError):
                normalized_run_id = None
        else:
            normalized_run_id = None
        if normalized_run_id in seen_run_ids:
            problems.append(f"{unit.key}: duplicate persisted run ID")
            continue
        persisted = persisted_runs.get(unit.key) if isinstance(persisted_runs, dict) else None
        problem = _validate_persisted_run(
            unit=unit,
            result=res,
            persisted=persisted,
            expected_strategy=_expected_strategy(params, unit),
        )
        if problem:
            problems.append(f"{unit.key}: {problem}")
            continue
        seen_run_ids.add(normalized_run_id)
        run_ids.append(normalized_run_id)
        sources[unit.key] = {
            "status": res.get("status"),
            "persistence_status": res.get("persistence_status"),
            "run_id": normalized_run_id,
            "source_name": unit.source.id,
            "collection_scope": unit.endpoint or "default",
            "operation": res.get("operation"),
            "contract_version": persisted.get("contract_version"),
            "hash_version": persisted.get("hash_version"),
            "accepted": res.get("accepted"),
            "rejected": res.get("rejected"),
            "stop_reason": res.get("stop_reason"),
        }

    if still_running:
        problems.append(f"{len(still_running)} runs still 'running' in Bronze (would block dbt publication)")
    if problems:
        raise GateClosed("ingestion gate closed: " + "; ".join(problems))

    expected = [unit.key for unit in registry.all_units()]
    missing = [key for key in expected if key not in sources]
    strategy = params.get("load_strategy")

    reasons = []
    if strategy not in ("full", "recurring"):
        reasons.append("operational publication requires full or recurring collection strategy")

    if strategy in ("full", "recurring"):
        for key in sources:
            persisted = persisted_runs[key]
            try:
                started = datetime.fromisoformat(persisted["started_at"])
                finished = datetime.fromisoformat(persisted["finished_at"])
                valid = (
                    started.utcoffset() is not None
                    and finished.utcoffset() is not None
                    and started <= finished <= now
                    and now - started <= timedelta(hours=72)
                    and UUID(sources[key]["run_id"]).int != 0
                )
            except (KeyError, ValueError, TypeError, OverflowError):
                valid = False
            if not valid:
                reasons.append(f"{key}: invalid or expired operational evidence")
    if missing:
        reasons.append("not every source was collected in this run; missing: " + ", ".join(missing))

    return {
        "handoff_schema_version": registry.HANDOFF_SCHEMA_VERSION,
        "operational_contract_version": registry.OPERATIONAL_CONTRACT_VERSION,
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
        "trigger_enabled": not reasons,
    }
