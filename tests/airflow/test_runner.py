"""Unit tests for airflow/dags/matchpoint_ingestion (stdlib only: no Airflow, no database)."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "airflow" / "dags"))

from matchpoint_ingestion import registry, runner  # noqa: E402

RID = "9503ad95-d48b-4f7a-aa07-a9a703e617d5"
OK = {"run_id": RID, "source": "un_volunteers", "status": "completed", "stop_reason": "requested_limit",
      "accepted": 5, "rejected": 0, "persistence_status": "finalized", "counters": {"records_inserted": 5}}


def lines(summary=None, extra=()):
    out = [f"2026 | INFO | x | Scraper started | Run ID: {RID}", *extra]
    if summary is not None:
        out.append(json.dumps(summary))
    return out


def test_registry_matches_the_eight_sources_and_units():
    assert set(registry.SOURCES) == {"egyincs", "wuzzuf", "devpost", "un_volunteers",
                                     "forasna", "bayt", "itida", "nti"}
    keys = [u.key for u in registry.all_units()]
    assert len(keys) == len(set(keys)) == 9
    assert "egyincs.jobs" in keys and "egyincs.lp_course" in keys
    assert registry.SOURCES["wuzzuf"].mode == "api"  # html default would need --html-path


def test_bounded_command_is_fully_explicit():
    cmd = runner.build_command("un_volunteers", "api", "bounded", None, 5, 1)
    assert cmd[1:] == ["-m", "scrapers.main", "--source", "un_volunteers", "--mode", "api",
                       "--storage", "postgres", "--load-strategy", "bounded", "--max-jobs", "5", "--max-pages", "1"]


def test_full_command_has_no_limits():
    cmd = runner.build_command("bayt", "live", "full")
    assert "--max-jobs" not in cmd and cmd[cmd.index("--load-strategy") + 1] == "full"
    assert cmd[cmd.index("--storage") + 1] == "postgres"


def test_incremental_rules():
    cmd = runner.build_command("egyincs", "api", "incremental", "lp_course", bootstrap=True)
    assert "--bootstrap" in cmd and cmd[cmd.index("--endpoint") + 1] == "lp_course"
    with pytest.raises(ValueError):
        runner.build_command("wuzzuf", "api", "incremental", "jobs")
    with pytest.raises(ValueError):
        runner.build_command("egyincs", "api", "incremental", None)
    with pytest.raises(ValueError):
        runner.build_command("egyincs", "api", "full", "jobs", bootstrap=True)
    with pytest.raises(ValueError):
        runner.build_command("bayt", "live", "bounded")


def test_parse_prefers_summary_then_log_run_id():
    p = runner.parse_output(lines(OK))
    assert p.summary["status"] == "completed" and p.run_id == RID
    p = runner.parse_output(lines(None))
    assert p.summary is None and p.run_id == RID
    p = runner.parse_output(["{not json}", '{"unrelated": 1}'])
    assert p.summary is None and p.run_id is None


@pytest.mark.parametrize("code,summary,verdict", [
    (0, OK, "success"),
    (0, None, "fail"),
    (0, {**OK, "persistence_status": "pending"}, "fail"),
    (0, {**OK, "status": "partial"}, "fail"),
    (2, {**OK, "status": "partial"}, "fail"),
    (2, None, "fail"),
    (3, OK, "fail"),
    (1, None, "fail"),
    (130, None, "fail"),
    (-15, None, "fail"),
    (4, None, "retry"),
])
def test_classification(code, summary, verdict):
    assert runner.classify(code, runner.Parsed(RID if summary else None, summary))[0] == verdict


def test_exit_2_messages_differ_for_partial_and_usage():
    assert "usage" in runner.classify(2, runner.Parsed(None, None))[1]
    assert "partial" in runner.classify(2, runner.Parsed(RID, {**OK, "status": "partial"}))[1]


def fake(code, summary=None, timed_out=False):
    def _run(cmd, timeout_seconds=None, emit=print):
        return runner.Result(code, runner.parse_output(lines(summary)), [], timed_out)
    return _run


def call(run, status="completed", strategy="bounded", ckpt=True, endpoint=None, source="un_volunteers",
         allow_bootstrap=False):
    return runner.collect(source, "api", endpoint, strategy, 5, 1, 20, 120, emit=lambda s: None,
                          runner=run, status_lookup=lambda r: status, checkpoint_lookup=lambda s, e: ckpt,
                          allow_bootstrap=allow_bootstrap)


def test_collect_success_returns_small_summary():
    out = call(fake(0, OK))
    assert out["run_id"] == RID and out["accepted"] == 5 and out["warehouse_status"] == "completed"


def test_collect_cross_checks_the_warehouse():
    with pytest.raises(runner.CollectorFailure, match="collection_runs"):
        call(fake(0, OK), status="running")


def test_lock_busy_is_the_only_retryable_outcome():
    with pytest.raises(runner.CollectorRetryable):
        call(fake(4))
    for code, summary in ((1, None), (2, {**OK, "status": "partial"}), (130, None)):
        with pytest.raises(runner.CollectorFailure):
            call(fake(code, summary), status="partial")


def test_timeout_is_a_final_failure_with_the_run_id():
    with pytest.raises(runner.CollectorFailure, match=RID):
        call(fake(-15, None, timed_out=True), status="running")


def test_incremental_bootstraps_only_without_checkpoint():
    seen = []

    def run(cmd, timeout_seconds=None, emit=print):
        seen.append(cmd)
        return runner.Result(0, runner.parse_output(lines({**OK, "source": "egyincs"})), [])

    call(run, strategy="incremental", ckpt=False, endpoint="jobs", source="egyincs", allow_bootstrap=True)
    call(run, strategy="incremental", ckpt=True, endpoint="lp_course", source="egyincs")
    assert "--bootstrap" in seen[0] and "--bootstrap" not in seen[1]


def test_run_collector_streams_and_parses_a_real_subprocess(tmp_path):
    script = tmp_path / "fake_cli.py"
    script.write_text("import json,sys\n"
                      f"print('Scraper started | Run ID: {RID}')\n"
                      f"print(json.dumps({json.dumps(OK)}))\n")
    got = []
    res = runner.run_collector([sys.executable, str(script)], cwd=str(tmp_path), emit=got.append)
    assert res.exit_code == 0 and res.parsed.run_id == RID and len(got) == 2


def test_run_collector_timeout_terminates_the_child(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import time\nprint('Run ID: " + RID + "', flush=True)\ntime.sleep(60)\n")
    res = runner.run_collector([sys.executable, str(script)], cwd=str(tmp_path), timeout_seconds=1,
                               emit=lambda s: None, grace_seconds=5)
    assert res.timed_out and res.exit_code != 0 and res.parsed.run_id == RID


def rec_run(code, summary, timed_out=False):
    def _run(cmd, timeout_seconds=None, emit=print):
        return runner.Result(code, runner.parse_output([json.dumps(summary)] if summary else []), [], timed_out)
    return _run


REC = {"run_id": RID, "source": "un_volunteers", "operation": "recovery", "status": "completed",
       "stop_reason": "requested_limit", "persistence_status": "finalized", "already_finalized": True,
       "snapshot_available": True}


def test_recovery_command_accepts_only_run_id_and_postgres():
    cmd = runner.build_recovery_command(RID)
    assert cmd[1:] == ["-m", "scrapers.main", "--recover-run-id", RID, "--storage", "postgres"]
    with pytest.raises(ValueError):
        runner.build_recovery_command("not-a-uuid")


def test_recovery_success_ignores_exit_code_but_flags_incomplete_data():
    out = runner.recover(RID, emit=lambda s: None, runner=rec_run(0, REC), status_lookup=lambda r: "completed")
    assert out["needs_new_collection"] is False and out["already_finalized"] is True
    partial = {**REC, "status": "partial"}
    out = runner.recover(RID, emit=lambda s: None, runner=rec_run(2, partial), status_lookup=lambda r: "partial")
    assert out["needs_new_collection"] is True


@pytest.mark.parametrize("code,summary,db", [
    (1, None, "running"),                                   # CLI crashed
    (0, {**REC, "operation": "collection"}, "completed"),   # wrong operation
    (0, {**REC, "persistence_status": "not_requested"}, "completed"),
    (0, {**REC, "run_id": "00000000-0000-0000-0000-000000000000"}, "completed"),
    (0, REC, "partial"),                                    # warehouse disagrees
])
def test_recovery_failures(code, summary, db):
    with pytest.raises(runner.CollectorFailure):
        runner.recover(RID, emit=lambda s: None, runner=rec_run(code, summary), status_lookup=lambda r: db)


def test_recovery_timeout_is_failure():
    with pytest.raises(runner.CollectorFailure, match="timed out"):
        runner.recover(RID, emit=lambda s: None, runner=rec_run(-15, None, True), status_lookup=lambda r: "running")


def fake_scan(items, code=0, err=""):
    out = json.dumps({"orphans": items})

    def _run(min_age, dry):
        class P:
            returncode, stdout, stderr = code, "noise\n" + out + "\n", err
        return P
    return _run


def test_abandon_summarizes_actions():
    items = [{"run_id": RID, "source": "x", "started_at": "t", "action": "would_abort"},
             {"run_id": RID, "source": "y", "started_at": "t", "action": "owner_alive"}]
    out = runner.abandon_orphans(0, True, emit=lambda s: None, run=fake_scan(items))
    assert out["counts"] == {"would_abort": 1, "owner_alive": 1} and out["dry_run"] is True


def test_abandon_fails_on_errors_or_bad_exit():
    bad = [{"run_id": RID, "source": "x", "started_at": "t", "action": "error", "error": "ValueError"}]
    with pytest.raises(runner.CollectorFailure):
        runner.abandon_orphans(0, False, emit=lambda s: None, run=fake_scan(bad))
    with pytest.raises(runner.CollectorFailure):
        runner.abandon_orphans(0, False, emit=lambda s: None, run=fake_scan([], code=1, err="boom"))
    with pytest.raises(ValueError):
        runner.abandon_orphans(-1)


def test_sanitize_redacts_credentials():
    raw = ("connect failed host=db password=hunter2secret user=u; postgresql://u:topsecret@h/db; "
           "key " + "a" * 64 + " SNAPSHOT_ENCRYPTION_KEY=abc123")
    out = runner.sanitize(raw)
    assert "hunter2secret" not in out and "topsecret" not in out and "a" * 64 not in out and "abc123" not in out
    assert "host=db" in out  # non-secret diagnostics stay readable


def test_streamed_collector_output_is_sanitized(tmp_path):
    script = tmp_path / "leaky.py"
    script.write_text("print('POSTGRES_PASSWORD=supersecretvalue')\nprint('Run ID: " + RID + "')\n")
    got = []
    res = runner.run_collector([sys.executable, str(script)], cwd=str(tmp_path), emit=got.append)
    assert all("supersecretvalue" not in line for line in got + res.tail)


def test_recovery_and_cleanup_never_signal_completion():
    out = runner.recover(RID, emit=lambda s: None, runner=rec_run(0, REC), status_lookup=lambda r: "completed")
    assert out["ready_for_dbt"] is False
    items = [{"run_id": RID, "source": "x", "started_at": "t", "action": "aborted"}]
    assert runner.abandon_orphans(0, False, emit=lambda s: None, run=fake_scan(items))["ready_for_dbt"] is False


def test_default_abandon_age_exceeds_the_longest_source_timeout():
    assert registry.DEFAULT_ABANDON_AGE_MINUTES > max(s.full_timeout_minutes for s in registry.SOURCES.values())


def test_orphan_snippet_never_finalizes_as_completed_and_keeps_history():
    src = runner._ORPHAN_SNIPPET
    assert 'status="aborted"' in src and '"completed"' not in src.split("finish_run")[1]
    assert "DELETE" not in src.upper() and "UPDATE bronze" not in src  # status change only via finish_run


def test_orphan_snippet_is_valid_python_and_guards_in_the_right_order():
    src = runner._ORPHAN_SNIPPET
    compile(src, "snippet", "exec")
    order = ["snapshot_store.exists", "recovery_lock.acquire(", 'cur["status"] != "running"',
             '["has_evidence"]', "finish_run("]
    positions = [src.index(t) for t in order]
    assert positions == sorted(positions), dict(zip(order, positions))
    # the whole scan (hence every finish_run) runs inside the shared warehouse lock
    assert src.index("with manager.ingestion():") < src.index("out = scan(o)")
    assert src.index("def scan(o):") < src.index("with manager.ingestion():")


def test_orphan_snippet_takes_the_shared_warehouse_lock_and_fails_closed():
    src = runner._ORPHAN_SNIPPET
    assert "ConcurrencyManager(connect, timeout=0)" in src and "LockUnavailableError" in src
    assert "autocommit=True" in src  # ConcurrencyManager requires an autocommit connection
    assert ".warehouse(" not in src  # never the exclusive lock: that belongs to dbt


def test_orphan_snippet_uses_the_same_evidence_predicate_as_the_dbt_gate():
    src = runner._ORPHAN_SNIPPET
    for table in ("ingestion_observations", "source_listing_history", "source_listings", "invalid_records"):
        assert f"bronze.{table}" in src
    assert "has_persisted_evidence_needs_review" in src


def test_abandon_raises_warehouse_busy_when_the_exclusive_lock_is_held():
    def _run(min_age, dry):
        class P:
            returncode, stdout, stderr = 0, '{"orphans": [], "warehouse_lock": "unavailable"}\n', ""
        return P
    with pytest.raises(runner.WarehouseBusy):
        runner.abandon_orphans(0, False, emit=lambda s: None, run=_run)
    assert issubclass(runner.WarehouseBusy, runner.CollectorFailure)


def test_missing_checkpoint_never_bootstraps_without_explicit_approval():
    ran = []

    def run(cmd, timeout_seconds=None, emit=print):
        ran.append(cmd)
        return runner.Result(0, runner.parse_output(lines({**OK, "source": "egyincs"})), [])

    with pytest.raises(runner.CollectorFailure, match="full history"):
        call(run, strategy="incremental", ckpt=False, endpoint="jobs", source="egyincs")
    assert ran == []  # the collector was never started


def test_existing_checkpoint_never_adds_bootstrap_even_when_approved():
    seen = []

    def run(cmd, timeout_seconds=None, emit=print):
        seen.append(cmd)
        return runner.Result(0, runner.parse_output(lines({**OK, "source": "egyincs"})), [])

    call(run, strategy="incremental", ckpt=True, endpoint="lp_course", source="egyincs", allow_bootstrap=True)
    assert "--bootstrap" not in seen[0]


def test_timeout_message_points_to_the_real_recovery_dags():
    with pytest.raises(runner.CollectorFailure, match="ingestion_abandon_orphans"):
        call(fake(-15, None, timed_out=True), status="running")
