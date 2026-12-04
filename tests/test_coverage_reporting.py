import json
from unittest.mock import Mock
from types import SimpleNamespace
from uuid import uuid4

import pytest

from scrapers import main as cli
from scrapers.coverage_reporting import build_coverage_report
from scrapers.collection_result import CollectionStatus, StopReason


def test_pagination_counters_are_allowlisted_and_numeric():
    report = build_coverage_report(
        "wuzzuf",
        {
            "pages": 2,
            "fetched": 31,
            "pagination_anomalies": 1,
            "source_url": "https://private.invalid/path",
            "api_token": "never-report-this",
            "unsupported_programs": ["private title"],
        },
    )

    assert report == {
        "counters": {
            "pages": 2,
            "fetched": 31,
            "pagination_anomalies": 1,
        },
        "scopes": {},
        "coverage_status": "unverified",
    }
    assert "never-report-this" not in json.dumps(report)


def test_category_discovery_reports_all_nti_initiatives_and_partial_scope():
    report = build_coverage_report(
        "nti",
        {
            "discovery_pages": 3,
            "initiative_results": {
                "hire_ready": {
                    "discovered": 4,
                    "processed": 4,
                    "stop_reason": "source_exhausted",
                    "issues": [],
                },
                "upskilling": {
                    "discovered": 8,
                    "processed": 3,
                    "stop_reason": "requested_limit",
                    "issues": ["requested_limit", "sensitive detail"],
                },
                "creativa": {
                    "discovered": 2,
                    "processed": 0,
                    "stop_reason": "not_started",
                    "issues": [],
                },
            },
        },
    )

    assert set(report["scopes"]) == {
        "hire_ready", "upskilling", "creativa"
    }
    assert report["scopes"]["hire_ready"]["stop_reason"] == "source_exhausted"
    assert report["scopes"]["hire_ready"]["coverage_status"] == "exhausted_in_declared_scope"
    assert report["scopes"]["upskilling"]["stop_reason"] == "requested_limit"
    assert report["scopes"]["upskilling"]["coverage_status"] == "bounded"
    assert report["scopes"]["upskilling"]["issues"] == ["requested_limit"]
    assert report["scopes"]["creativa"]["stop_reason"] == "not_started"
    assert report["scopes"]["creativa"]["coverage_status"] == "not_started"
    assert "sensitive detail" not in json.dumps(report)


def test_endpoint_and_itida_scope_discovery_are_source_scoped():
    egyincs = build_coverage_report(
        "egyincs",
        {
            "endpoint_results": {
                "jobs": {
                    "completed": True,
                    "stop_reason": "requested_limit",
                    "accepted": 3,
                    "pages": 2,
                    "next_url": "https://private.invalid/next",
                },
                "unexpected": {"completed": True},
            },
        },
    )
    itida = build_coverage_report(
        "itida",
        {
            "scope_results": {
                "programs": {
                    "completed": True,
                    "stop_reason": "source_exhausted",
                    "accepted": 5,
                },
                "events": {
                    "completed": False,
                    "stop_reason": "source_error",
                    "accepted": 1,
                    "error": "sensitive detail",
                },
                "unexpected": {"completed": True},
            },
            "unsupported_programs": ["raw title"],
        },
    )

    assert set(egyincs["scopes"]) == {"jobs"}
    assert egyincs["scopes"]["jobs"]["pages"] == 2
    assert "next_url" not in json.dumps(egyincs)
    assert set(itida["scopes"]) == {"programs", "events"}
    assert itida["scopes"]["events"]["completed"] is False
    assert itida["scopes"]["events"]["stop_reason"] == "source_error"
    assert "sensitive detail" not in json.dumps(itida)
    assert "raw title" not in json.dumps(itida)


def test_devpost_filter_report_does_not_invent_closed_coverage():
    report = build_coverage_report(
        "devpost",
        {
            "status_results": {
                "open": {
                    "pages": 2,
                    "processed": 24,
                    "accepted": 5,
                    "unprocessed": 0,
                    "stop_reason": "source_exhausted",
                    "completed": True,
                },
                "upcoming": {
                    "pages": 1,
                    "processed": 12,
                    "accepted": 2,
                    "unprocessed": 3,
                    "stop_reason": "requested_limit",
                    "completed": False,
                },
                "closed": {"pages": 100},
            },
        },
    )

    assert set(report["scopes"]) == {"open", "upcoming"}
    assert report["scopes"]["open"]["completed"] is True
    assert report["scopes"]["upcoming"]["completed"] is False
    assert report["scopes"]["upcoming"]["stop_reason"] == "requested_limit"


def test_un_volunteers_incomplete_pagination_is_not_reported_as_exhausted():
    report = build_coverage_report(
        "un_volunteers",
        {
            "listing_pages": 2,
            "processed": 18,
            "unprocessed": 7,
            "last_reported_total": 25,
            "stop_reason": "requested_limit",
            "source_total_raw_records": 9999,
        },
    )

    assert report["counters"]["unprocessed"] == 7
    assert report["counters"]["last_reported_total"] == 25
    assert report["counters"]["stop_reason"] == "requested_limit"
    assert report["coverage_status"] == "bounded"
    assert "source_total_raw_records" not in json.dumps(report)


@pytest.mark.parametrize(
    "arguments",
    [
        ["--source", "wuzzuf", "--coverage-report", "--storage", "postgres"],
        ["--source", "wuzzuf", "--coverage-report", "--storage", "both"],
        ["--source", "wuzzuf", "--coverage-report", "--output", "coverage.json"],
    ],
)
def test_coverage_report_forbids_persistent_storage_and_record_export(arguments):
    parser = cli.build_parser()

    with pytest.raises(SystemExit) as error:
        args = parser.parse_args(arguments)
        cli.validate_arguments(parser, args)

    assert error.value.code == 2


def test_recovery_cannot_request_collection_coverage_report():
    parser = cli.build_parser()

    with pytest.raises(SystemExit) as error:
        args = parser.parse_args([
            "--recover-run-id", str(uuid4()),
            "--coverage-report",
        ])
        cli.validate_arguments(parser, args)

    assert error.value.code == 2


def test_summary_emits_coverage_only_when_requested(capsys):
    cli.print_summary(
        run_id=uuid4(),
        source="wuzzuf",
        status="completed",
        stop_reason="requested_limit",
        accepted=3,
        rejected=0,
        coverage={
            "counters": {"pages": 1},
            "scopes": {},
            "coverage_status": "unverified",
        },
    )

    summary = json.loads(capsys.readouterr().out)
    assert summary["coverage"] == {
        "counters": {"pages": 1},
        "scopes": {},
        "coverage_status": "unverified",
    }


def test_live_cli_coverage_flag_emits_sanitized_report(
    monkeypatch, capsys
):
    scraper = SimpleNamespace(
        stats={
            "initiative_results": {
                "hire_ready": {
                    "discovered": 4,
                    "processed": 4,
                    "stop_reason": "source_exhausted",
                    "issues": [],
                },
                "upskilling": {
                    "discovered": 9,
                    "processed": 2,
                    "stop_reason": "requested_limit",
                    "issues": ["requested_limit"],
                },
                "creativa": {
                    "discovered": 0,
                    "processed": 0,
                    "stop_reason": "not_started",
                    "issues": [],
                },
            },
            "private_exception": "credential-like diagnostic",
        },
        run_with_result=Mock(
            return_value=SimpleNamespace(
                status=CollectionStatus.COMPLETED,
                stop_reason=StopReason.REQUESTED_LIMIT,
                opportunities=(),
                invalid_records=(),
                accepted_count=3,
                rejected_count=0,
            )
        ),
    )
    monkeypatch.setattr(cli, "create_scraper", lambda *args: scraper)
    from scrapers import guarded_cli
    monkeypatch.setattr(
        guarded_cli,
        "execute_guarded",
        lambda source, endpoint, operation: operation(),
    )

    exit_code = cli.main([
        "--source", "nti",
        "--coverage-report",
        "--max-jobs", "3",
        "--max-pages", "2",
    ])

    output = capsys.readouterr().out
    summary = json.loads(output)
    assert exit_code == 0
    assert summary["coverage"]["limits"] == {
        "max_jobs": 3,
        "max_pages": 2,
        "page_size": 20,
        "mode": "live",
    }
    assert summary["coverage"]["scopes"]["upskilling"]["stop_reason"] == "requested_limit"
    assert summary["coverage"]["coverage_status"] == "bounded"
    assert summary["coverage"]["scopes"]["creativa"]["coverage_status"] == "not_started"
    assert "credential-like diagnostic" not in output
