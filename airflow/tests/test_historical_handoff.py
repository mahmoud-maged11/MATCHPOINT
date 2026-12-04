import copy
import sys
from pathlib import Path
from uuid import uuid5, NAMESPACE_DNS

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "dags"),
)

from downstream_orchestration import (
    ConfigurationError,
    RunIdentity,
    REQUIRED_COLLECTION_UNITS,
    validate_run_identity,
)

from historical_recovery import POLICY_ID, EXPECTED_RUNS


PARTIAL_ID = next(
    run_id
    for run_id, item in EXPECTED_RUNS.items()
    if item["status"] == "partial"
)


def make_conf():
    sources = {}

    for source, scope in sorted(REQUIRED_COLLECTION_UNITS):
        key = source if scope == "default" else f"{source}.{scope}"

        run_id = (
            PARTIAL_ID
            if source == "bayt"
            else str(uuid5(NAMESPACE_DNS, key))
        )

        sources[key] = {
            "run_id": run_id,
            "source_name": source,
            "collection_scope": scope,
            "operation": "collection",
            "status": "partial" if source == "bayt" else "completed",
            "persistence_status": "finalized",
            "contract_version": "3.0.0",
            "hash_version": 1,
        }

        if source == "bayt":
            sources[key]["coverage_status"] = "historical_partial"

    return {
        "workflow_run_id": "historical-recovery-test",
        "git_sha": "a" * 40,
        "bronze_run_ids": [
            item["run_id"] for item in sources.values()
        ],
        "contract_version": "3.0.0",
        "hash_version": 1,
        "allow_partial": False,
        "historical_recovery_policy": POLICY_ID,
        "ready_for_dbt": True,
        "all_sources_complete": False,
        "trigger_enabled": False,
        "coverage_status": "historical_partial",
        "load_strategy": "full",
        "sources": sources,
    }


def validate_conf(conf):
    from matchpoint_downstream import _identity_from_context

    from types import SimpleNamespace

    return _identity_from_context({
        "dag_run": SimpleNamespace(
            conf=conf,
            run_id="historical-recovery-test",
        )
    })



def configuration_error():
    import matchpoint_downstream
    return matchpoint_downstream.ConfigurationError


def test_explicit_historical_handoff_accepted():
    identity = validate_conf(make_conf())

    assert identity.historical_recovery_policy == POLICY_ID
    assert identity.allow_partial is False
    assert len(identity.bronze_run_ids) == 9
    assert PARTIAL_ID in identity.bronze_run_ids


@pytest.mark.parametrize("field,value", [
    ("historical_recovery_policy", None),
    ("historical_recovery_policy", "unknown"),
    ("historical_recovery_policy", True),
    ("allow_partial", True),
    ("allow_partial", None),
    ("all_sources_complete", True),
    ("all_sources_complete", None),
    ("trigger_enabled", True),
    ("trigger_enabled", None),
    ("ready_for_dbt", False),
    ("coverage_status", "complete"),
    ("load_strategy", "bounded"),
    ("contract_version", "2.0.0"),
    ("hash_version", 2),
])
def test_unsafe_handoff_rejected(field, value):
    conf = make_conf()
    conf[field] = value

    with pytest.raises(configuration_error()):
        validate_conf(conf)


@pytest.mark.parametrize("field,value", [
    ("status", "partial"),
    ("status", "failed"),
    ("persistence_status", "pending"),
    ("source_name", "bayt"),
    ("collection_scope", "unknown"),
    ("contract_version", "2.0.0"),
    ("hash_version", 2),
    ("operation", "recovery"),
])
def test_non_bayt_exception_rejected(field, value):
    conf = make_conf()
    conf["sources"]["wuzzuf"][field] = value

    with pytest.raises(configuration_error()):
        validate_conf(conf)


@pytest.mark.parametrize("field,value", [
    ("status", "completed"),
    ("status", "failed"),
    ("coverage_status", "fresh"),
    ("persistence_status", "pending"),
    ("source_name", "itida"),
    ("collection_scope", "unknown"),
])
def test_invalid_bayt_metadata_rejected(field, value):
    conf = make_conf()
    conf["sources"]["bayt"][field] = value

    with pytest.raises(configuration_error()):
        validate_conf(conf)


def test_missing_collection_unit_rejected():
    conf = make_conf()
    del conf["sources"]["nti"]

    with pytest.raises(configuration_error()):
        validate_conf(conf)


def test_duplicate_run_id_rejected():
    conf = make_conf()
    conf["bronze_run_ids"].append(PARTIAL_ID)

    with pytest.raises(configuration_error()):
        validate_conf(conf)


def test_unapproved_bayt_run_rejected():
    conf = make_conf()
    replacement = str(uuid5(NAMESPACE_DNS, "unapproved-bayt"))

    conf["bronze_run_ids"] = [
        replacement if run_id == PARTIAL_ID else run_id
        for run_id in conf["bronze_run_ids"]
    ]

    conf["sources"]["bayt"]["run_id"] = replacement

    with pytest.raises(configuration_error()):
        validate_conf(conf)


def test_normal_complete_handoff_still_accepted():
    conf = make_conf()

    replacement = str(uuid5(NAMESPACE_DNS, "fresh-bayt"))

    conf["bronze_run_ids"] = [
        replacement if run_id == PARTIAL_ID else run_id
        for run_id in conf["bronze_run_ids"]
    ]

    conf["sources"]["bayt"]["run_id"] = replacement
    conf["sources"]["bayt"]["status"] = "completed"
    conf["sources"]["bayt"].pop("coverage_status")

    conf.pop("historical_recovery_policy")
    conf.pop("coverage_status")
    conf["all_sources_complete"] = True

    identity = validate_conf(conf)

    assert identity.historical_recovery_policy is None
    assert identity.allow_partial is False
