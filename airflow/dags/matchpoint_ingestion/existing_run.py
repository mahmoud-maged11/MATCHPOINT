"""Read-only replay of a finalized full Jobs result through the collection task."""
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from . import gate, registry, runner


def recover(config, *, workflow_run_id, strategy, lookup=runner.run_details, now=None):
    """Use an operator-approved binding from an independently verified attempt."""
    try:
        binding = json.loads(config)
        if not isinstance(binding, dict) or set(binding) != {
            "workflow_run_id", "bronze_run_id", "attempt_started_at", "attempt_finished_at",
        }:
            raise ValueError
        if binding["workflow_run_id"] != workflow_run_id or strategy != "full":
            raise ValueError
        run_id = str(UUID(binding["bronze_run_id"]))
        if run_id != binding["bronze_run_id"] or UUID(run_id).int == 0:
            raise ValueError
        before = datetime.fromisoformat(binding["attempt_started_at"])
        after = datetime.fromisoformat(binding["attempt_finished_at"])
        row = lookup(run_id)
        if not isinstance(row, dict):
            raise ValueError
        started = datetime.fromisoformat(row["started_at"])
        finished = datetime.fromisoformat(row["finished_at"])
        now = now or datetime.now(timezone.utc)
        if (any(t.utcoffset() is None for t in (before, after, started, finished, now))
                or not before <= started <= finished <= after <= now
                or now - started > timedelta(hours=72)):
            raise ValueError
        proof = row["rejection_acceptance"]
        if not isinstance(proof, dict):
            raise ValueError
        totals = ("records_received", "records_inserted", "records_updated",
                  "records_unchanged", "records_invalid")
        traversal = ("source_fetched", "source_accepted", "source_invalid",
                     "duplicates", "unpublished")
        if (any(type(row[k]) is not int or row[k] < 0 for k in totals)
                or any(type(proof[k]) is not int or proof[k] < 0 for k in traversal)):
            raise ValueError
        accepted = sum(row[k] for k in totals[1:4])
        if proof["source_accepted"] != accepted or proof["unpublished"] != 0:
            raise ValueError
        summary = {
            "operation": "collection", "source": "egyincs", "collection_scope": "jobs",
            "load_strategy": "full", "run_id": run_id, "status": row["status"],
            "persistence_status": "finalized", "stop_reason": proof["stop_reason"],
            "rejection_policy": proof["policy"], "accepted": accepted,
            "rejected": row["records_invalid"],
            "counters": {
                "received": row["records_received"], "accepted": accepted,
                "rejected": row["records_invalid"], "invalid": proof["source_invalid"],
                "fetched": proof["source_fetched"], "source_accepted": proof["source_accepted"],
                "duplicates": proof["duplicates"], "unpublished": proof["unpublished"],
            },
        }
        unit = next(unit for unit in registry.SOURCES["egyincs"].units() if unit.endpoint == "jobs")
        if (summary["rejected"] != 1
                or runner.classify(0, runner.Parsed(run_id, summary))[0] != "success"
                or gate._validate_persisted_run(unit=unit, result=summary, persisted=row,
                                                expected_strategy="full") is not None):
            raise ValueError
    except Exception:
        raise runner.CollectorFailure("existing Jobs recovery evidence rejected") from None
    return {key: value for key, value in summary.items()
            if key not in {"source", "collection_scope", "load_strategy"}} | {
                "unit": unit.key, "warehouse_status": row["status"],
            }
