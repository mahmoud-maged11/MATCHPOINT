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
import uuid
import os
import re
import subprocess
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

from .runtime import DEFAULT_COLLECTORS_PYTHON, resolve_collectors_python, validate_collectors_python

VENV_PYTHON = DEFAULT_COLLECTORS_PYTHON
CODE_DIR = os.environ.get("COLLECTORS_DIR", "/opt/matchpoint")

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_RUN_ID_PATTERNS = (
    re.compile(rf"Run ID:\s*({UUID})"),
    re.compile(rf"--recover-run-id\s+({UUID})"),
)
_UUID_RE = re.compile(rf"^{UUID}$")

_COMMON_ENV = frozenset({"PATH", "HOME", "LANG", "LC_ALL", "TZ", "LOCALAPPDATA"})
_COLLECTOR_ENV = _COMMON_ENV | frozenset({
    "PLAYWRIGHT_BROWSERS_PATH",
    "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
    "REJECTION_FINGERPRINT_KEY", "SNAPSHOT_ENCRYPTION_KEY", "SNAPSHOT_DIRECTORY", "MATCHPOINT_LOCK_DIR",
    "MATCHPOINT_COLLECTION_RUN_ID",
})
_DATABASE_ENV = frozenset({
    "PATH", "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
})
_ORPHAN_ENV = _COMMON_ENV | frozenset({
    "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
    "SNAPSHOT_ENCRYPTION_KEY", "SNAPSHOT_DIRECTORY", "MATCHPOINT_LOCK_DIR",
})
_REQUIRED_ENV = {
    "collector": frozenset({
        "POSTGRES_HOST", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
        "REJECTION_FINGERPRINT_KEY", "SNAPSHOT_ENCRYPTION_KEY", "MATCHPOINT_LOCK_DIR",
    }),
    "database": frozenset({"POSTGRES_HOST", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"}),
    "orphan": frozenset({
        "POSTGRES_HOST", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
        "SNAPSHOT_ENCRYPTION_KEY", "MATCHPOINT_LOCK_DIR",
    }),
}
_ENV_ALLOWLISTS = {"collector": _COLLECTOR_ENV, "database": _DATABASE_ENV, "orphan": _ORPHAN_ENV}

EXIT_PARTIAL_OR_USAGE = 2
EXIT_EXPORT_FAILED = 3
EXIT_LOCK_BUSY = 4
EXIT_ABORTED = 130


_SAFE_STATUSES = frozenset({"completed", "partial", "failed", "aborted", "running"})
_SAFE_OPERATIONS = frozenset({"collection", "recovery"})
_SAFE_PERSISTENCE = frozenset({"finalized", "pending", "not_requested"})
_SAFE_STOP_REASONS = frozenset({
    "source_exhausted", "requested_limit", "input_exhausted", "source_error",
    "parsing_error", "interrupted", "unknown", "repeated_page", "unsupported_record",
})
_SAFE_COUNTERS = frozenset({"records_inserted", "records_rejected", "received", "accepted", "rejected", "fetched", "invalid", "pages", "source_accepted", "duplicates", "unpublished"})


def build_child_environment(operation: str, values=None) -> dict:
    """Return only the explicitly required environment for one child operation."""
    if operation not in _ENV_ALLOWLISTS:
        raise CollectorFailure("unsupported child operation")
    source = dict(os.environ if values is None else values)

    # Keep ingestion credentials separate from transformation credentials.
    ingest_user = source.get("INGEST_USER")
    ingest_password = source.get("INGEST_PASSWORD")

    if ingest_user is not None or ingest_password is not None:
        if not ingest_user or not ingest_password:
            raise CollectorFailure("incomplete ingestion database configuration")

        source["POSTGRES_USER"] = ingest_user
        source["POSTGRES_PASSWORD"] = ingest_password
    allowed = _ENV_ALLOWLISTS[operation]
    missing = sorted(name for name in _REQUIRED_ENV[operation] if not source.get(name))
    if missing:
        raise CollectorFailure(
            f"required {operation} configuration is unavailable: {', '.join(missing)}"
        )
    return {name: str(source[name]) for name in sorted(allowed) if source.get(name) is not None}


def _safe_summary(value):
    if not isinstance(value, dict):
        return None
    run_id = value.get("run_id")
    status = value.get("status")
    if not isinstance(run_id, str) or not _UUID_RE.fullmatch(run_id) or status not in _SAFE_STATUSES:
        return None
    safe = {"run_id": run_id, "status": status}
    operation = value.get("operation")
    if operation in _SAFE_OPERATIONS:
        safe["operation"] = operation
    persistence = value.get("persistence_status")
    if persistence in _SAFE_PERSISTENCE:
        safe["persistence_status"] = persistence
    stop_reason = value.get("stop_reason")
    if stop_reason in _SAFE_STOP_REASONS:
        safe["stop_reason"] = stop_reason
    for key, allowed in (("source", frozenset({"egyincs"})),
                         ("collection_scope", frozenset({"jobs"})),
                         ("load_strategy", frozenset({"full"})),
                         ("rejection_policy", frozenset({"egyincs-isolated-opportunity-type-v1"}))):
        if value.get(key) in allowed:
            safe[key] = value[key]
    for key in ("accepted", "rejected", "already_finalized", "snapshot_available"):
        candidate = value.get(key)
        if (type(candidate) is int and candidate >= 0) or type(candidate) is bool:
            safe[key] = candidate
    counters = value.get("counters")
    if isinstance(counters, dict):
        safe["counters"] = {
            key: item for key, item in counters.items()
            if key in _SAFE_COUNTERS and type(item) is int and item >= 0
        }
    return safe


def _safe_event(code: str, **metadata) -> str:
    allowed = {"event", "code", "run_id", "status", "operation", "persistence_status", "action", "count", "stop_reason", "stage", "exception_type", "connection_category", "page", "pages", "fetched", "accepted", "invalid", "duplicates", "unpublished"}
    event = {"event": "airflow_ingestion", "code": code}
    for key, value in metadata.items():
        if key in allowed and isinstance(value, (str, int, bool)) and not isinstance(value, float):
            if key == "stage" and value not in {"robots", "programs", "program_detail", "events", "event_detail", "event_listing_get", "event_page_post", "robots_get", "listing_get", "response_json", "pagination_metadata", "record_mapping", "company_get", "other"}:
                continue
            if key == "exception_type" and value not in {"HTTPError", "ConnectionError", "ConnectTimeout", "ReadTimeout", "Timeout", "SSLError", "ChunkedEncodingError", "ContentDecodingError", "TooManyRedirects", "RequestException", "PermissionError", "ValueError", "TypeError", "KeyError", "RuntimeError", "other"}:
                continue
            if key == "connection_category" and value not in {"connection_error", "connection_establishment", "connection_interrupted", "connect_timeout", "read_timeout", "timeout", "http_status", "tls_error", "request_error", "not_request_error", "not_connection"}:
                continue
            if key in {"count", "page", "pages", "fetched", "accepted", "invalid", "duplicates", "unpublished"} and (type(value) is not int or value < 0):
                continue
            event[key] = value
    return json.dumps(event, sort_keys=True)


def sanitize(text) -> str:
    """Compatibility helper that never forwards arbitrary diagnostic content."""
    del text
    return _safe_event("subprocess_output_suppressed")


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
                  bootstrap: bool = False, python: Optional[str] = None,
                  run_id: Optional[str] = None) -> list:
    """Every flag is explicit: the CLI defaults (json storage, bounded 20/10) are traps."""
    python = resolve_collectors_python() if python is None else resolve_collectors_python({"COLLECTORS_PYTHON": python})
    if strategy not in ("bounded", "full", "incremental"):
        raise ValueError(f"unknown load strategy: {strategy}")
    if bootstrap and strategy != "incremental":
        raise ValueError("--bootstrap only applies to incremental runs")
    if strategy == "incremental" and (source != "egyincs" or endpoint is None):
        raise ValueError("incremental is supported for egyincs with an explicit endpoint only")
    run_id = str(uuid.uuid4()) if run_id is None else str(run_id)
    try:
        run_id = str(uuid.UUID(run_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("run_id must be a UUID") from exc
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
    """Parse only the allowlisted collector summary fields; discard arbitrary output."""
    parsed = Parsed()
    for line in lines:
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
            except ValueError:
                continue
            safe = _safe_summary(obj)
            if safe is not None:
                parsed.summary = safe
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
        allowed_isolated_rejection = (
            s.get("operation") == "collection"
            and s.get("run_id") == parsed.run_id
            and s.get("source") == "egyincs"
            and s.get("collection_scope") == "jobs"
            and s.get("load_strategy") == "full"
            and s.get("status") == "completed"
            and s.get("stop_reason") == "source_exhausted"
            and s.get("rejected") == 1
            and s.get("rejection_policy") == "egyincs-isolated-opportunity-type-v1"
            and s.get("persistence_status") == "finalized"
            and s.get("accepted", -1) >= 0
            and s.get("rejected") == 1
            and s.get("counters", {}).get("received", 0) > 0
            and s.get("counters", {}).get("invalid") == 1
            and s.get("counters", {}).get("rejected") == 1
            and s.get("counters", {}).get("received") == s.get("counters", {}).get("accepted", -1) + 1
            and s.get("counters", {}).get("accepted") == s.get("accepted")
            and s.get("counters", {}).get("source_accepted", -1) + 1
                + s.get("counters", {}).get("duplicates", -1)
                + s.get("counters", {}).get("unpublished", -1)
                == s.get("counters", {}).get("fetched", -2)
            and 1 / s.get("counters", {}).get("fetched", 1) <= 0.001
        )
        if s.get("status") != "completed" or (s.get("rejected", 0) and not allowed_isolated_rejection):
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



def _safe_source_diagnostic(line):
    """Accept only explicitly approved source diagnostic events."""
    prefix = "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id="
    allowed = frozenset({
        "listing_request_failure",
        "duplicate_api_id",
        "company_request_terminal_failure",
        "company_request_deferred",
        "pagination_overlap",
        "egyincs_http_failure",
        "egyincs_request_failure",
        "egyincs_invalid_record",
        "itida_collection_failure",
    })

    parts = line.strip().split(" | ")

    for part in parts:
        if not part.startswith(prefix):
            continue

        rule = part[len(prefix):]

        if rule in allowed:
            return rule

    return None


def _safe_itida_failure_event(line):
    if "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id=itida_collection_failure" not in line:
        return None
    fields = {}
    for part in line.strip().split(" | ")[1:]:
        key, separator, value = part.partition("=")
        if separator and key in {"stage", "exception_type", "connection_category"}:
            fields[key] = value
    if "stage" not in fields or "exception_type" not in fields:
        return None
    event = json.loads(_safe_event("itida_collection_failure", **fields))
    if not {"event", "code", "stage", "exception_type"}.issubset(event):
        return None
    return json.dumps(event, sort_keys=True)


def _safe_egyincs_failure_event(line):
    if "MATCHPOINT_SOURCE_DIAGNOSTIC rule_id=egyincs_request_failure" not in line:
        return None
    fields = {}
    numeric = {"page", "pages", "fetched", "accepted", "invalid", "duplicates", "unpublished"}
    for part in line.strip().split(" | ")[1:]:
        key, separator, value = part.partition("=")
        if not separator:
            continue
        if key in numeric and value.isascii() and value.isdigit() and len(value) <= 12:
            fields[key] = int(value)
        elif key in {"stage", "exception_type", "connection_category"}:
            fields[key] = value
    event = json.loads(_safe_event("egyincs_request_failure", **fields))
    required = {"event", "code", "stage", "page", "exception_type", "connection_category"}
    if not required.issubset(event) or event["code"] != "egyincs_request_failure":
        return None
    return json.dumps(event, sort_keys=True)


def run_collector(cmd, cwd=CODE_DIR, timeout_seconds=None, emit: Callable[[str], None] = print,
                  env=None, grace_seconds=60, run_id=None) -> Result:
    """Run the CLI with an explicit environment and structured, allowlisted diagnostics."""
    validate_collectors_python(cmd[0])
    child_env = build_child_environment("collector", env)
    if run_id is not None:
        child_env["MATCHPOINT_COLLECTION_RUN_ID"] = str(uuid.UUID(str(run_id)))
    proc = subprocess.Popen(cmd, cwd=cwd, env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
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
            diagnostic = _safe_source_diagnostic(line)
            if diagnostic is not None:
                if diagnostic == "egyincs_request_failure":
                    event = _safe_egyincs_failure_event(line)
                    if event is not None:
                        emit(event)
                        tail.append(event)
                    continue
                if diagnostic == "itida_collection_failure":
                    event = _safe_itida_failure_event(line)
                    if event is not None:
                        emit(event)
                        tail.append(event)
                    continue
                event = _safe_event(
                    "source_diagnostic",
                    action=diagnostic,
                )
                emit(event)
                tail.append(event)

                if diagnostic in {
                    "egyincs_http_failure", "egyincs_invalid_record"
                }:
                    for part in line.strip().split(" | "):
                        if part in {
                            "operation=company", "operation=listing",
                            "reason=opportunity_type", "reason=title",
                            "reason=source_url", "reason=source_id",
                            "reason=other_validation",
                        }:
                            emit(_safe_event("source_detail", action=part))
                        elif part.startswith("http_status="):
                            value = part.partition("=")[2]
                            if value.isascii() and value.isdigit() and len(value) <= 3:
                                status = int(value)
                                if status == 0 or 100 <= status <= 599:
                                    emit(_safe_event("source_http_status", count=status))
                        elif part.startswith("page="):
                            value = part.partition("=")[2]
                            if value.isascii() and value.isdigit() and len(value) <= 9:
                                emit(_safe_event("source_page", count=int(value)))

            if line.lstrip().startswith("{"):
                lines.append(line)
                safe = parse_output((line,)).summary
                if safe is not None:
                    event = _safe_event(
                        "collector_summary",
                        run_id=safe["run_id"],
                        status=safe["status"],
                        operation=safe.get("operation", ""),
                        persistence_status=safe.get("persistence_status", ""),
                        stop_reason=safe.get("stop_reason", "unknown"),
                    )
                    emit(event)
                    tail.append(event)
            for pat in _RUN_ID_PATTERNS:
                match = pat.search(line)
                if match:
                    lines.append(line)
                    event = _safe_event("collector_run_id_seen", run_id=match.group(1))
                    emit(event)
                    tail.append(event)
                    break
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
    cur.execute("SET TRANSACTION READ ONLY")
    if kind == "run_status":
        cur.execute("SELECT status FROM bronze.collection_runs WHERE run_id = %s", (arg1,))
        row = cur.fetchone()
        print(json.dumps({"status": row[0] if row else None}))
    elif kind == "run_details":
        cur.execute("SELECT r.run_id::text, r.source_name, r.collection_scope, r.status, r.contract_version, r.hash_version, "
                    "r.metadata ->> 'load_strategy' AS load_strategy, r.started_at, r.finished_at, "
                    "r.records_received, r.records_inserted, r.records_updated, r.records_unchanged, r.records_invalid, "
                    "r.metadata -> 'rejection_acceptance' AS rejection_acceptance, "
                    "(SELECT COUNT(*) FROM bronze.ingestion_observations o WHERE o.collection_run_id=r.run_id) AS observed_count, "
                    "(SELECT COUNT(*) FROM bronze.invalid_records i WHERE i.collection_run_id=r.run_id) AS rejected_count, "
                    "(SELECT COUNT(*) FROM bronze.invalid_records i WHERE i.collection_run_id=r.run_id AND i.record_payload->>'rejection_reason'='opportunity_type') AS opportunity_type_rejections "
                    "FROM bronze.collection_runs r WHERE r.run_id = %s",
                    (arg1,))
        row = cur.fetchone()
        print(json.dumps({
            "run_id": row[0], "source_name": row[1], "collection_scope": row[2],
            "status": row[3], "contract_version": row[4], "hash_version": row[5],
            "load_strategy": row[6],
            "started_at": row[7].isoformat() if row[7] else None,
            "finished_at": row[8].isoformat() if row[8] else None,
            "records_received": row[9], "records_inserted": row[10],
            "records_updated": row[11], "records_unchanged": row[12],
            "records_invalid": row[13], "rejection_acceptance": row[14],
            "observed_count": row[15], "rejected_count": row[16],
            "opportunity_type_rejections": row[17],
        } if row else None))
    elif kind == "checkpoint":
        cur.execute("SELECT count(*) FROM bronze.source_checkpoints WHERE source_name = %s AND collection_scope = %s",
                    (arg1, arg2))
        print(json.dumps({"exists": cur.fetchone()[0] > 0}))
    elif kind == "running":
        cur.execute("SELECT run_id::text, source_name FROM bronze.collection_runs WHERE status = 'running'")
        print(json.dumps({"running": [list(r) for r in cur.fetchall()]}))
"""


def _db(kind: str, arg1: str = "", arg2: str = "", python: Optional[str] = None) -> dict:
    python = resolve_collectors_python() if python is None else resolve_collectors_python({"COLLECTORS_PYTHON": python})
    out = subprocess.run([python, "-c", _DB_SNIPPET, kind, arg1, arg2], capture_output=True,
                         text=True, timeout=60, env=build_child_environment("database"))
    if out.returncode != 0:
        raise CollectorFailure(f"warehouse lookup failed for operation {kind!r} (exit {out.returncode})")
    try:
        value = json.loads(out.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError, TypeError) as error:
        raise CollectorFailure("warehouse lookup returned invalid structured metadata") from error
    if not isinstance(value, dict):
        raise CollectorFailure("warehouse lookup returned invalid structured metadata")
    return value


def run_status(run_id: str) -> Optional[str]:
    if not _UUID_RE.match(run_id):
        raise ValueError("run_id is not a UUID")
    return _db("run_status", run_id)["status"]


def run_details(run_id: str) -> Optional[dict]:
    if not _UUID_RE.match(run_id):
        raise ValueError("run_id is not a UUID")
    return _db("run_details", run_id)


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
        emit(_safe_event("checkpoint_checked", action="bootstrap_approved" if bootstrap else "checkpoint_found"))
    collection_run_id = str(uuid.uuid4())
    cmd = build_command(unit_source, mode, strategy, endpoint, max_jobs, max_pages, bootstrap,
                        run_id=collection_run_id)
    minutes = bounded_timeout_minutes if strategy == "bounded" else full_timeout_minutes
    emit(_safe_event("collector_started", operation="collection"))
    res = runner(cmd, timeout_seconds=(minutes - 1) * 60, emit=emit, run_id=collection_run_id)
    verdict, reason = classify(res.exit_code, res.parsed)
    run_id = res.parsed.run_id
    emit(_safe_event("collector_finished", run_id=run_id or "", status=verdict))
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
            except Exception:  # diagnostics are deliberately fail-closed
                db_status = "lookup_failed"
        raise CollectorFailure(f"{reason}; run_id={run_id}; warehouse status={db_status}")
    db_status = status_lookup(run_id)
    if db_status != "completed":
        raise CollectorFailure(f"summary says completed but bronze.collection_runs says {db_status!r}; run_id={run_id}")
    s = res.parsed.summary
    return {"unit": f"{unit_source}" + (f".{endpoint}" if endpoint else ""), "run_id": run_id,
            "operation": "collection",
            "status": s.get("status"), "stop_reason": s.get("stop_reason"),
            "accepted": s.get("accepted"), "rejected": s.get("rejected"),
            "persistence_status": s.get("persistence_status"), "counters": s.get("counters"),
            "rejection_policy": s.get("rejection_policy"),
            "warehouse_status": db_status}


def build_recovery_command(run_id: str, python: Optional[str] = None) -> list:
    """`--recover-run-id` accepts only --storage postgres besides the id (main.py rejects everything else)."""
    python = resolve_collectors_python() if python is None else resolve_collectors_python({"COLLECTORS_PYTHON": python})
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
    emit(_safe_event("recovery_started", run_id=run_id, operation="recovery"))
    res = runner(cmd, timeout_seconds=timeout_minutes * 60, emit=emit)
    s = res.parsed.summary
    emit(_safe_event("recovery_finished", run_id=run_id, status=s.get("status", "") if s else ""))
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


def _run_orphan_snippet(min_age_minutes: int, dry_run: bool, python: Optional[str] = None,
                        cwd: str = CODE_DIR) -> subprocess.CompletedProcess:
    python = resolve_collectors_python() if python is None else resolve_collectors_python({"COLLECTORS_PYTHON": python})
    return subprocess.run([python, "-c", _ORPHAN_SNIPPET, str(int(min_age_minutes)), "1" if dry_run else "0",
                           ABANDON_MESSAGE], cwd=cwd, capture_output=True, text=True, timeout=300,
                          env=build_child_environment("orphan"))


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
    raw_items = payload.get("orphans")
    if not isinstance(raw_items, list):
        raise CollectorFailure("orphan scan returned invalid structured metadata")
    items = []
    allowed_actions = {"too_recent", "has_snapshot_use_recover", "already_finalized", "has_persisted_evidence_needs_review",
                       "would_abort", "aborted", "owner_alive", "error"}
    for item in raw_items:
        if not isinstance(item, dict) or not _UUID_RE.fullmatch(str(item.get("run_id", ""))):
            raise CollectorFailure("orphan scan returned invalid run metadata")
        action = item.get("action")
        if action not in allowed_actions:
            raise CollectorFailure("orphan scan returned an unsupported action")
        items.append({"run_id": str(item["run_id"]), "action": action})
    counts = {}
    for it in items:
        counts[it["action"]] = counts.get(it["action"], 0) + 1
        emit(_safe_event("orphan_action", action=it["action"], run_id=it["run_id"]))
    if counts.get("error"):
        raise CollectorFailure("orphan handling hit an error; inspect the bounded task status")
    return {"dry_run": dry_run, "min_age_minutes": min_age_minutes, "counts": counts, "runs": items,
            "warehouse_lock": payload.get("warehouse_lock"),
            "ready_for_dbt": False}  # cleanup is never a completion signal; only ingestion_sources.gate may emit it
