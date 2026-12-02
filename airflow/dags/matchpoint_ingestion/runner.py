"""Wrapper around `python -m scrapers.main` for Airflow.

Why it exists: the CLI's exit code alone is ambiguous (2 = partial, but also argparse usage errors), and
its run_id is generated inside the process. We run the CLI from the isolated collectors venv, stream its
output to the task log, read the final JSON summary line, cross-check it against bronze.collection_runs,
and classify the outcome. Standard library only, so it can be unit-tested without Airflow.

Retry policy (enforced by the DAG): only a busy source lock (exit 4) is retryable, because nothing ran.
Every other non-success is final: re-running would start a brand-new logical run. Recovery of a failed
run goes through --recover-run-id and is a separate, deliberate step.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

VENV_PYTHON = os.environ.get("COLLECTORS_PYTHON", "/opt/collectors-venv/bin/python")
CODE_DIR = os.environ.get("COLLECTORS_DIR", "/opt/matchpoint")

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_RUN_ID_PATTERNS = (
    re.compile(rf"Run ID:\s*({UUID})"),
    re.compile(rf"--recover-run-id\s+({UUID})"),
)
_UUID_RE = re.compile(rf"^{UUID}$")

EXIT_PARTIAL_OR_USAGE = 2
EXIT_EXPORT_FAILED = 3
EXIT_LOCK_BUSY = 4
EXIT_ABORTED = 130


_SECRET_PATTERNS = (
    (re.compile(r"(?i)(password|passwd|pwd|secret|token|api[_-]?key|encryption[_-]?key|fingerprint[_-]?key)(\s*[=:]\s*)\S+"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)(://[^:/@\s]+:)[^@\s]+@"), r"\1[REDACTED]@"),
    (re.compile(r"\b[0-9a-fA-F]{64}\b"), "[REDACTED-HEX64]"),
)


def sanitize(text) -> str:
    """Redact credential-looking content before it reaches task logs, XCom or exception messages."""
    out = str(text)
    for pattern, repl in _SECRET_PATTERNS:
        out = pattern.sub(repl, out)
    return out


class CollectorFailure(Exception):
    """Final failure: do not retry."""


class WarehouseBusy(CollectorFailure):
    """The exclusive warehouse lock is held (dbt publication or another exclusive holder). Nothing was changed."""


class CollectorRetryable(Exception):
    """Nothing ran (source lock busy): safe to retry."""


@dataclass
class Parsed:
    run_id: Optional[str] = None
    summary: Optional[dict] = None


@dataclass
class Result:
    exit_code: int
    parsed: Parsed
    tail: list = field(default_factory=list)
    timed_out: bool = False


def build_command(source: str, mode: str, strategy: str, endpoint: Optional[str] = None,
                  max_jobs: Optional[int] = None, max_pages: Optional[int] = None,
                  bootstrap: bool = False, python: str = VENV_PYTHON) -> list:
    """Every flag is explicit: the CLI defaults (json storage, bounded 20/10) are traps."""
    if strategy not in ("bounded", "full", "incremental"):
        raise ValueError(f"unknown load strategy: {strategy}")
    if bootstrap and strategy != "incremental":
        raise ValueError("--bootstrap only applies to incremental runs")
    if strategy == "incremental" and (source != "egyincs" or endpoint is None):
        raise ValueError("incremental is supported for egyincs with an explicit endpoint only")
    cmd = [python, "-m", "scrapers.main", "--source", source, "--mode", mode,
           "--storage", "postgres", "--load-strategy", strategy]
    if endpoint is not None:
        cmd += ["--endpoint", endpoint]
    if strategy == "bounded":
        if max_jobs is None or max_pages is None:
            raise ValueError("bounded runs need max_jobs and max_pages")
        cmd += ["--max-jobs", str(int(max_jobs)), "--max-pages", str(int(max_pages))]
    if bootstrap:
        cmd.append("--bootstrap")
    return cmd


def parse_output(lines) -> Parsed:
    """Last JSON object that looks like the CLI summary wins; run_id falls back to log text."""
    parsed = Parsed()
    for line in lines:
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
            except ValueError:
                continue
            if isinstance(obj, dict) and "run_id" in obj and "status" in obj:
                parsed.summary = obj
    if parsed.summary and parsed.summary.get("run_id"):
        parsed.run_id = str(parsed.summary["run_id"])
        return parsed
    for line in lines:
        for pat in _RUN_ID_PATTERNS:
            m = pat.search(line)
            if m:
                parsed.run_id = m.group(1)
    return parsed


def classify(exit_code: int, parsed: Parsed) -> tuple:
    """Return ("success"|"retry"|"fail", reason)."""
    s = parsed.summary
    if exit_code == EXIT_LOCK_BUSY:
        return "retry", "source lock is held by another run (exit 4); nothing was collected"
    if exit_code == 0:
        if not s:
            return "fail", "exit 0 but no JSON summary line was printed"
        if s.get("status") != "completed":
            return "fail", f"exit 0 but summary status is {s.get('status')!r}"
        if s.get("persistence_status") != "finalized":
            return "fail", f"completed but persistence_status is {s.get('persistence_status')!r}"
        return "success", "completed and finalized"
    if exit_code == EXIT_PARTIAL_OR_USAGE:
        if s:
            return "fail", (f"partial run (status={s.get('status')!r}, "
                            f"stop_reason={s.get('stop_reason')!r}); incremental checkpoint may not have advanced")
        return "fail", "exit 2 without a summary: argument/usage error, no run was created"
    if exit_code == EXIT_EXPORT_FAILED:
        return "fail", "collection finished but JSON export failed (exit 3)"
    if exit_code == EXIT_ABORTED:
        return "fail", "run aborted (exit 130)"
    if exit_code < 0:
        return "fail", f"collector killed by signal {-exit_code}"
    return "fail", f"collector failed (exit {exit_code})"


def run_collector(cmd, cwd=CODE_DIR, timeout_seconds=None, emit: Callable[[str], None] = print,
                  env=None, grace_seconds=60) -> Result:
    """Run the CLI, stream output, and on timeout ask it to stop (SIGTERM) before killing it."""
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1, errors="replace")
    state = {"timed_out": False}

    def _expire():
        state["timed_out"] = True
        proc.terminate()
        try:
            proc.wait(grace_seconds)
        except subprocess.TimeoutExpired:
            proc.kill()

    timer = threading.Timer(timeout_seconds, _expire) if timeout_seconds else None
    if timer:
        timer.daemon = True
        timer.start()
    lines, tail = [], deque(maxlen=200)
    try:
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            emit(sanitize(line))
            tail.append(sanitize(line))
            if line.lstrip().startswith("{") or "Run ID" in line or "recover-run-id" in line:
                lines.append(line)
        code = proc.wait()
    finally:
        if timer:
            timer.cancel()
        if proc.poll() is None:  # Airflow killed us: do not leave the collector running
            proc.terminate()
    return Result(code, parse_output(lines), list(tail), state["timed_out"])


# ---- database lookups, executed with the collectors venv (psycopg 3) so Airflow needs no driver ----

_DB_SNIPPET = r"""
import json, os, sys
import psycopg
kind, arg1, arg2 = sys.argv[1], sys.argv[2], sys.argv[3]
with psycopg.connect(host=os.environ["POSTGRES_HOST"], port=os.environ.get("POSTGRES_PORT", "5432"),
                     dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
                     password=os.environ["POSTGRES_PASSWORD"], connect_timeout=10,
                     application_name="matchpoint_airflow") as conn:
    cur = conn.cursor()
    if kind == "run_status":
        cur.execute("SELECT status FROM bronze.collection_runs WHERE run_id = %s", (arg1,))
        row = cur.fetchone()
        print(json.dumps({"status": row[0] if row else None}))
    elif kind == "checkpoint":
        cur.execute("SELECT count(*) FROM bronze.source_checkpoints WHERE source_name = %s AND collection_scope = %s",
                    (arg1, arg2))
        print(json.dumps({"exists": cur.fetchone()[0] > 0}))
    elif kind == "running":
        cur.execute("SELECT run_id::text, source_name FROM bronze.collection_runs WHERE status = 'running'")
        print(json.dumps({"running": [list(r) for r in cur.fetchall()]}))
"""


def _db(kind: str, arg1: str = "", arg2: str = "", python: str = VENV_PYTHON) -> dict:
    out = subprocess.run([python, "-c", _DB_SNIPPET, kind, arg1, arg2], capture_output=True,
                         text=True, timeout=60)
    if out.returncode != 0:
        raise CollectorFailure(sanitize(f"warehouse lookup '{kind}' failed: {out.stderr.strip()[-300:]}"))
    return json.loads(out.stdout.strip().splitlines()[-1])


def run_status(run_id: str) -> Optional[str]:
    if not _UUID_RE.match(run_id):
        raise ValueError("run_id is not a UUID")
    return _db("run_status", run_id)["status"]


def checkpoint_exists(source: str, scope: str) -> bool:
    return bool(_db("checkpoint", source, scope)["exists"])


def running_runs() -> list:
    return _db("running")["running"]


def collect(unit_source: str, mode: str, endpoint: Optional[str], strategy: str, max_jobs: int,
            max_pages: int, bounded_timeout_minutes: int, full_timeout_minutes: int,
            emit=print, runner=run_collector, status_lookup=run_status,
            checkpoint_lookup=checkpoint_exists, allow_bootstrap: bool = False) -> dict:
    """Run one collector invocation and return a small, XCom-safe summary or raise."""
    bootstrap = False
    if strategy == "incremental":
        has_checkpoint = checkpoint_lookup(unit_source, endpoint)
        if not has_checkpoint and not allow_bootstrap:
            # --bootstrap is a FULL history load (egyincs jobs: ~8.5k listings). Never implicit.
            raise CollectorFailure(
                f"no incremental checkpoint for {unit_source}/{endpoint}: --bootstrap would be a full history "
                f"load and was not approved (nothing was collected; pass allow_bootstrap=true to approve it)")
        bootstrap = not has_checkpoint
        emit(f"incremental checkpoint {'missing: using approved --bootstrap' if bootstrap else 'found'} "
             f"for {unit_source}/{endpoint}")
    cmd = build_command(unit_source, mode, strategy, endpoint, max_jobs, max_pages, bootstrap)
    minutes = bounded_timeout_minutes if strategy == "bounded" else full_timeout_minutes
    emit("command: " + " ".join(cmd))
    res = runner(cmd, timeout_seconds=(minutes - 1) * 60, emit=emit)
    verdict, reason = classify(res.exit_code, res.parsed)
    run_id = res.parsed.run_id
    emit(f"exit={res.exit_code} run_id={run_id} verdict={verdict}: {reason}")
    if res.timed_out:
        raise CollectorFailure(f"timed out after {minutes - 1} min; run_id={run_id}; if the run stays 'running' use "
                               f"ingestion_recover (snapshot exists) or ingestion_abandon_orphans (no snapshot)")
    if verdict == "retry":
        raise CollectorRetryable(reason)
    if verdict == "fail":
        db_status = None
        if run_id:
            try:
                db_status = status_lookup(run_id)
            except Exception as exc:  # diagnostics only
                db_status = f"lookup failed: {exc}"
        raise CollectorFailure(f"{reason}; run_id={run_id}; warehouse status={db_status}")
    db_status = status_lookup(run_id)
    if db_status != "completed":
        raise CollectorFailure(f"summary says completed but bronze.collection_runs says {db_status!r}; run_id={run_id}")
    s = res.parsed.summary
    return {"unit": f"{unit_source}" + (f".{endpoint}" if endpoint else ""), "run_id": run_id,
            "status": s.get("status"), "stop_reason": s.get("stop_reason"),
            "accepted": s.get("accepted"), "rejected": s.get("rejected"),
            "persistence_status": s.get("persistence_status"), "counters": s.get("counters"),
            "warehouse_status": db_status}


def build_recovery_command(run_id: str, python: str = VENV_PYTHON) -> list:
    """`--recover-run-id` accepts only --storage postgres besides the id (main.py rejects everything else)."""
    if not _UUID_RE.match(run_id or ""):
        raise ValueError("run_id must be a UUID")
    return [python, "-m", "scrapers.main", "--recover-run-id", run_id, "--storage", "postgres"]


def recover(run_id: str, timeout_minutes: int = 30, emit=print, runner=run_collector,
            status_lookup=run_status) -> dict:
    """Resume PERSISTENCE of a run from its encrypted snapshot. Never re-collects from the source.

    Success means the run is finalized in Bronze. The exit code is not used (it mirrors the run status:
    a recovered partial run exits 2). `needs_new_collection` tells the caller the data is still incomplete.
    """
    cmd = build_recovery_command(run_id)
    emit("command: " + " ".join(cmd))
    res = runner(cmd, timeout_seconds=timeout_minutes * 60, emit=emit)
    s = res.parsed.summary
    emit(f"exit={res.exit_code} summary={'yes' if s else 'no'}")
    if res.timed_out:
        raise CollectorFailure(f"recovery timed out after {timeout_minutes} min; run_id={run_id}")
    if (not s or s.get("operation") != "recovery" or s.get("persistence_status") != "finalized"
            or str(s.get("run_id", "")).lower() != run_id.lower()):
        raise CollectorFailure(f"recovery did not finalize the run (exit {res.exit_code}); run_id={run_id}")
    db_status = status_lookup(run_id)
    if db_status != s.get("status"):
        raise CollectorFailure(f"summary status {s.get('status')!r} != warehouse status {db_status!r}; run_id={run_id}")
    return {"run_id": run_id, "status": s.get("status"), "stop_reason": s.get("stop_reason"),
            "already_finalized": s.get("already_finalized"), "snapshot_available": s.get("snapshot_available"),
            "checkpoint": s.get("checkpoint"), "warehouse_status": db_status,
            "needs_new_collection": s.get("status") != "completed",
            "ready_for_dbt": False}  # recovery is never a completion signal; only ingestion_sources.gate may emit it


# ---- orphan handling -------------------------------------------------------------------------------
# A run is an orphan when it is 'running' but its collector process is dead. The collector holds the per-run
# recovery advisory lock (pg_try_advisory_lock, session level) for the whole collection, so being able to take
# that lock proves nobody owns the run. The scan runs under the SHARED warehouse lock (ConcurrencyManager.ingestion,
# the same lock collectors take), so it cannot overlap a dbt publication that holds the exclusive lock. Without a snapshot nothing was persisted yet (the snapshot is saved
# before any accepted/rejected write), so the run can be closed as 'aborted' with received=0 through the
# collector's own finish_run. Runs WITH a snapshot are left for ingestion_recover.

ABANDON_MESSAGE = "Abandoned: collector process terminated before finalization (closed by Airflow orphan handling)"

_ORPHAN_SNIPPET = r"""
import json, os, sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import psycopg
from scrapers.main import create_orchestrator
from scrapers.storage.concurrency import ConcurrencyManager, LockUnavailableError
from scrapers.storage.recovery_lock import RecoveryAlreadyRunningError
min_age, dry, message = int(sys.argv[1]), sys.argv[2] == "1", sys.argv[3]
# Same predicate as dbt/run_protected.verify_publication_ready: persisted writes that belong to a run.
EVIDENCE = (
    "SELECT (EXISTS (SELECT 1 FROM bronze.ingestion_observations WHERE collection_run_id = %(r)s) "
    "OR EXISTS (SELECT 1 FROM bronze.source_listing_history WHERE collection_run_id = %(r)s) "
    "OR EXISTS (SELECT 1 FROM bronze.source_listings WHERE last_collection_run_id = %(r)s) "
    "OR EXISTS (SELECT 1 FROM bronze.invalid_records WHERE collection_run_id = %(r)s)) AS has_evidence"
)

def connect():
    return psycopg.connect(host=os.environ["POSTGRES_HOST"], port=int(os.environ.get("POSTGRES_PORT", "5432")),
                           user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
                           dbname=os.environ["POSTGRES_DB"], autocommit=True, connect_timeout=5,
                           application_name="matchpoint_airflow_orphans")

def scan(o):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=min_age)
    with o.storage.transaction(read_only=True) as c:
        rows = c.execute("SELECT run_id, source_name, started_at FROM bronze.collection_runs "
                         "WHERE status = 'running' ORDER BY started_at").fetchall()
    out = []
    for r in rows:
        rid = r["run_id"]
        item = {"run_id": str(rid), "source": r["source_name"], "started_at": r["started_at"].isoformat()}
        if r["started_at"] > cutoff:
            item["action"] = "too_recent"
        elif o.snapshot_store.exists(rid):
            item["action"] = "has_snapshot_use_recover"
        else:
            try:
                with o.recovery_lock.acquire(rid):
                    cur = o.runs.get_run(rid)
                    if cur is None or cur["status"] != "running":
                        item["action"] = "already_finalized"
                    else:
                        with o.storage.transaction(read_only=True) as c:
                            persisted = c.execute(EVIDENCE, {"r": rid}).fetchone()["has_evidence"]
                        if persisted:
                            item["action"] = "has_persisted_evidence_needs_review"
                        elif dry:
                            item["action"] = "would_abort"
                        else:
                            o.runs.finish_run(run_id=rid, status="aborted", received=0, error_message=message)
                            item["action"] = "aborted"
            except RecoveryAlreadyRunningError:
                item["action"] = "owner_alive"
            except Exception as exc:
                item["action"] = "error"
                item["error"] = type(exc).__name__
        out.append(item)
    return out

o = create_orchestrator(SimpleNamespace(postgres_host=None, postgres_db=None))
manager = ConcurrencyManager(connect, timeout=0)
try:
    with manager.ingestion():  # shared warehouse lock, like the collectors; fails fast if dbt holds it exclusively
        out = scan(o)
except LockUnavailableError:
    print(json.dumps({"orphans": [], "warehouse_lock": "unavailable"}))
    sys.exit(0)
print(json.dumps({"orphans": out, "warehouse_lock": "shared"}))
"""


def _run_orphan_snippet(min_age_minutes: int, dry_run: bool, python: str = VENV_PYTHON,
                        cwd: str = CODE_DIR) -> subprocess.CompletedProcess:
    return subprocess.run([python, "-c", _ORPHAN_SNIPPET, str(int(min_age_minutes)), "1" if dry_run else "0",
                           ABANDON_MESSAGE], cwd=cwd, capture_output=True, text=True, timeout=300)


def abandon_orphans(min_age_minutes: int = 60, dry_run: bool = True, emit=print, run=_run_orphan_snippet) -> dict:
    if min_age_minutes < 0:
        raise ValueError("min_age_minutes must be >= 0")
    proc = run(min_age_minutes, dry_run)
    payload = None
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith('{"orphans"'):
            payload = json.loads(line)
    if proc.returncode != 0 or payload is None:
        raise CollectorFailure(sanitize(f"orphan scan failed (exit {proc.returncode}): {proc.stderr.strip()[-300:]}"))
    if payload.get("warehouse_lock") == "unavailable":
        raise WarehouseBusy("warehouse exclusive lock is held (dbt publication or another exclusive holder); "
                            "no run was changed, retry after it finishes")
    items = payload["orphans"]
    counts = {}
    for it in items:
        counts[it["action"]] = counts.get(it["action"], 0) + 1
        emit(f"{it['run_id']} {it['source']} -> {it['action']}")
    if counts.get("error"):
        raise CollectorFailure(f"orphan handling hit errors: {[i for i in items if i['action'] == 'error']}")
    return {"dry_run": dry_run, "min_age_minutes": min_age_minutes, "counts": counts, "runs": items,
            "warehouse_lock": payload.get("warehouse_lock"),
            "ready_for_dbt": False}  # cleanup is never a completion signal; only ingestion_sources.gate may emit it
