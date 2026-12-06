import importlib.util
import sys
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest


@pytest.fixture
def recovery():
    path = (
        Path(__file__).resolve().parents[1]
        / "dags"
        / "historical_recovery.py"
    )
    name = "_historical_publication_regression"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(name, None)


def fresh_ids():
    return [str(UUID(int=index)) for index in range(1, 9)]


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "duplicate",
        "invalid",
        "zero",
        "extra",
        "historical_partial",
        "historical_completed",
        "unsupported_policy",
    ],
)
def test_invalid_publication_identity_rejected_before_database(
    recovery, case
):
    ids = fresh_ids()
    policy = recovery.POLICY_ID

    if case == "missing":
        ids.pop()
    elif case == "duplicate":
        ids[-1] = ids[0]
    elif case == "invalid":
        ids[-1] = "not-a-uuid"
    elif case == "zero":
        ids[-1] = str(UUID(int=0))
    elif case == "extra":
        ids.append(str(UUID(int=9)))
    elif case == "historical_partial":
        ids[-1] = "cfa6466c-cb12-4b62-bbcd-3a59b38bcb1f"
    elif case == "historical_completed":
        ids[-1] = "646e51ed-2d9f-4881-be39-ca43e3f3df19"
    elif case == "unsupported_policy":
        policy = "unapproved-recovery-policy"

    connection = Mock()

    with pytest.raises(recovery.HistoricalRecoveryError):
        recovery.verify_recovery_publication(
            connection,
            policy_id=policy,
            fresh_run_ids=ids,
        )

    assert not connection.mock_calls


def test_unknown_fresh_runs_rejected(recovery, monkeypatch):
    connection = Mock()
    query = Mock(side_effect=[(0,), []])

    monkeypatch.setattr(
        recovery, "_historical_query", query
    )

    historical_check = Mock()

    monkeypatch.setattr(
        recovery,
        "verify_historical_snapshot",
        historical_check,
    )

    with pytest.raises(recovery.HistoricalRecoveryError):
        recovery.verify_recovery_publication(
            connection,
            policy_id=recovery.POLICY_ID,
            fresh_run_ids=fresh_ids(),
        )

    assert query.call_count == 2
    historical_check.assert_not_called()


def valid_fresh_rows():
    from datetime import datetime, timezone

    units = [
        ("wuzzuf", "default"),
        ("forasna", "default"),
        ("egyincs", "jobs"),
        ("egyincs", "lp_course"),
        ("itida", "default"),
        ("nti", "default"),
        ("devpost", "default"),
        ("un_volunteers", "default"),
    ]

    return [
        (
            run_id,
            source,
            scope,
            "completed",
            datetime(2026, 12, 4, tzinfo=timezone.utc),
            "3.0.0",
            1,
            "full",
        )
        for run_id, (source, scope)
        in zip(fresh_ids(), units)
    ]


def mock_publication_evidence(recovery, monkeypatch, rows):
    query = Mock(side_effect=[(0,), rows])

    snapshot = Mock(return_value={
        "policy_id": recovery.POLICY_ID,
        "source_name": "bayt",
        "coverage_status": "historical_partial",
        "fresh_collection_complete": False,
        "historical_listing_count": 5133,
        "historical_run_ids": [
            "cfa6466c-cb12-4b62-bbcd-3a59b38bcb1f",
            "646e51ed-2d9f-4881-be39-ca43e3f3df19",
        ],
        "automatic_trigger_allowed": False,
    })

    monkeypatch.setattr(
        recovery, "_historical_query", query
    )

    monkeypatch.setattr(
        recovery, "verify_historical_snapshot", snapshot
    )

    return query, snapshot


def test_valid_publication_coverage(recovery, monkeypatch):
    connection = Mock()

    query, snapshot = mock_publication_evidence(
        recovery, monkeypatch, valid_fresh_rows()
    )

    result = recovery.verify_recovery_publication(
        connection,
        policy_id=recovery.POLICY_ID,
        fresh_run_ids=fresh_ids(),
    )

    assert result == {
        "coverage_status": "historical_partial",
        "historical_recovery_policy": recovery.POLICY_ID,
        "fresh_collection_units": 8,
        "expected_collection_units": 9,
        "historical_listing_count": 5133,
        "all_sources_complete": False,
    }

    assert query.call_count == 2
    snapshot.assert_called_once_with(connection)


@pytest.mark.parametrize(
    "column,value",
    [
        (1, "bayt"),
        (2, "invalid_scope"),
        (3, "partial"),
        (3, "failed"),
        (4, None),
        (5, "invalid_contract"),
        (6, 999),
        (7, "bounded"),
    ],
)
def test_invalid_persisted_fresh_evidence(
    recovery, monkeypatch, column, value
):
    rows = valid_fresh_rows()

    changed = list(rows[0])
    changed[column] = value
    rows[0] = tuple(changed)

    query, snapshot = mock_publication_evidence(
        recovery, monkeypatch, rows
    )

    with pytest.raises(recovery.HistoricalRecoveryError):
        recovery.verify_recovery_publication(
            Mock(),
            policy_id=recovery.POLICY_ID,
            fresh_run_ids=fresh_ids(),
        )

    assert query.call_count == 2
    snapshot.assert_not_called()


def test_running_collection_blocks_publication(
    recovery, monkeypatch
):
    query = Mock(return_value=(1,))
    snapshot = Mock()

    monkeypatch.setattr(
        recovery, "_historical_query", query
    )

    monkeypatch.setattr(
        recovery, "verify_historical_snapshot", snapshot
    )

    with pytest.raises(recovery.HistoricalRecoveryError):
        recovery.verify_recovery_publication(
            Mock(),
            policy_id=recovery.POLICY_ID,
            fresh_run_ids=fresh_ids(),
        )

    assert query.call_count == 1
    snapshot.assert_not_called()
