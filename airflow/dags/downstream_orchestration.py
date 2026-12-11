"""Framework-neutral downstream orchestration primitives.

The Airflow adapter intentionally remains thin. These primitives make the
Bronze gate, protected dbt sequence, ClickHouse Loader invocation, release
verification, and backend checks independently testable without requiring an
Airflow installation or a live database in the unit-test process.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from uuid import UUID


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scrapers.storage.concurrency import (
    ConcurrencyManager,
    LockConnectionLostError,
)
from matchpoint_process_tree import (
    owned_process_creation_kwargs,
    spawn_owned_process,
    terminate_owned_process_tree,
)


SUPPORTED_DBT_TARGETS = frozenset({"dev", "test"})
ACTIVE_OPERATIONAL_CONTRACT_VERSION = "matchpoint-operational-v4"
HISTORICAL_RECOVERY_CONTRACT_VERSION = "bayt-recovery-v1"
DEFAULT_SUBPROCESS_TIMEOUT_SECONDS = 1800.0
SUBPROCESS_TERMINATION_TIMEOUT_SECONDS = 10.0
MAX_CAPTURED_OUTPUT_CHARS = 64 * 1024
REQUIRED_SOURCE_NAMES = frozenset({
    "wuzzuf",
    "egyincs",
    "nti",
    "devpost",
})
# The upstream handoff has one Bronze run per collection unit.  Egyincs is a
# single source identity with two independently persisted scopes, so source
# names alone cannot prove that the complete handoff was received.
REQUIRED_COLLECTION_UNITS = frozenset({
    ("wuzzuf", "default"),
    ("egyincs", "jobs"),
    ("egyincs", "lp_course"),
    ("nti", "default"),
    ("devpost", "default"),
})
REQUIRED_COLLECTION_UNIT_KEYS = frozenset(
    source if scope == "default" else f"{source}.{scope}"
    for source, scope in REQUIRED_COLLECTION_UNITS
)
HISTORICAL_RECOVERY_REQUIRED_UNITS = frozenset({
    ("wuzzuf", "default"),
    ("forasna", "default"),
    ("egyincs", "jobs"),
    ("egyincs", "lp_course"),
    ("itida", "default"),
    ("nti", "default"),
    ("bayt", "default"),
    ("devpost", "default"),
    ("un_volunteers", "default"),
})
HISTORICAL_RECOVERY_REQUIRED_UNIT_KEYS = frozenset(
    source if scope == "default" else f"{source}.{scope}"
    for source, scope in HISTORICAL_RECOVERY_REQUIRED_UNITS
)
REQUIRED_RELEASE_TABLE_COUNT = 20
BACKEND_RELEASE_EVIDENCE_HEADER = "X-MatchPoint-ClickHouse-Release"
DEFAULT_BACKEND_ROUTES = (
    "/api/v1/insights/overview",
    "/api/v1/insights/skills?limit=5",
    "/api/v1/insights/organizations?limit=5",
    "/api/v1/insights/categories?limit=5",
    "/api/v1/insights/locations?limit=5",
    "/api/v1/insights/trends?days=30",
    "/api/v1/insights/work-modes",
    "/api/v1/insights/sources",
    "/api/v1/data-pulse",
    "/api/v1/data-pulse/sources",
    "/api/v1/data-pulse/freshness?recent_runs=5",
)


class OrchestrationError(RuntimeError):
    """Base error for a downstream orchestration gate."""


class ConfigurationError(OrchestrationError):
    """Raised when runtime configuration is missing or unsafe."""


class BronzeReadinessError(OrchestrationError):
    """Raised when Bronze cannot safely authorize transformation."""


class CommandExecutionError(OrchestrationError):
    """Raised when a protected subprocess returns a non-zero exit code."""

    def __init__(self, command: Sequence[str], returncode: int, output: str):
        self.returncode = returncode
        self.output = output
        command_text = " ".join(str(part) for part in command)
        super().__init__(
            f"Command failed with exit code {returncode}: "
            f"{sanitize_text(command_text)}\n{output}".rstrip()
        )


class CommandTimeoutError(OrchestrationError):
    """Raised when an owned subprocess exceeds its bounded execution time."""


class CommandCancelledError(OrchestrationError):
    """Raised when cancellation requests termination of an owned subprocess."""


class PublicationOutcomeUncertain(OrchestrationError):
    """Raised when publication cannot be safely classified after a failure."""


@dataclass(frozen=True, slots=True)
class RunIdentity:
    """Correlation metadata supplied by the upstream Airflow handoff."""

    workflow_run_id: str
    git_sha: str
    bronze_run_ids: tuple[str, ...]
    contract_version: str = "3.0.0"
    hash_version: int = 1
    allow_partial: bool = False
    historical_recovery_policy: str | None = None


@dataclass(frozen=True, slots=True)
class EnvironmentConfig:
    """Non-secret downstream runtime configuration."""

    repo_root: Path
    dbt_python: Path
    dbt_runner: Path
    dbt_profiles: Path
    dbt_target: str
    expected_database: str
    loader_python: Path
    loader_script: Path
    clickhouse_host: str
    clickhouse_port: int
    clickhouse_database: str
    lock_timeout_seconds: float = 30.0
    loader_batch_size: int = 5000
    subprocess_timeout_seconds: float = DEFAULT_SUBPROCESS_TIMEOUT_SECONDS
    require_runtime_secrets: bool = True

    @classmethod
    def from_environment(cls) -> "EnvironmentConfig":
        repo_root = Path(os.environ.get("MATCHPOINT_REPO_ROOT", REPO_ROOT))
        dbt_python = Path(
            os.environ.get("MATCHPOINT_DBT_PYTHON", sys.executable)
        )

        return cls(
            repo_root=repo_root,
            dbt_python=dbt_python,
            dbt_runner=repo_root / "dbt" / "run_dbt.py",
            dbt_profiles=Path(
                os.environ.get(
                    "MATCHPOINT_DBT_PROFILES",
                    str(repo_root / "dbt"),
                )
            ),
            dbt_target=os.environ.get("DBT_TARGET", "dev"),
            expected_database=os.environ.get(
                "MATCHPOINT_EXPECTED_DATABASE",
                os.environ.get("POSTGRES_DB", "matchpoint"),
            ),
            loader_python=Path(
                os.environ.get(
                    "MATCHPOINT_LOADER_PYTHON",
                    str(dbt_python),
                )
            ),
            loader_script=repo_root / "clickhouse_loader" / "gold_loader.py",
            clickhouse_host=os.environ.get(
                "CLICKHOUSE_HOST",
                os.environ.get("CH_HOST", "localhost"),
            ),
            clickhouse_port=int(
                os.environ.get(
                    "CLICKHOUSE_PORT",
                    os.environ.get("CH_PORT", "8123"),
                )
            ),
            clickhouse_database=os.environ.get(
                "CLICKHOUSE_DB",
                os.environ.get("CH_DATABASE", "matchpoint_analytics"),
            ),
            lock_timeout_seconds=float(
                os.environ.get("MATCHPOINT_WAREHOUSE_LOCK_TIMEOUT", "30")
            ),
            loader_batch_size=int(
                os.environ.get("MATCHPOINT_LOADER_BATCH_SIZE", "5000")
            ),
            subprocess_timeout_seconds=float(
                os.environ.get(
                    "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS",
                    str(DEFAULT_SUBPROCESS_TIMEOUT_SECONDS),
                )
            ),
            require_runtime_secrets=(
                os.environ.get("MATCHPOINT_ENVIRONMENT", "").strip().lower()
                == "production"
                or os.environ.get(
                    "MATCHPOINT_REQUIRE_RUNTIME_SECRETS", "1"
                ).lower() not in {"0", "false", "off"}
            ),
        )


@dataclass(frozen=True, slots=True)
class BronzeReadiness:
    workflow_run_id: str
    bronze_run_ids: tuple[str, ...]
    source_names: tuple[str, ...]
    statuses: tuple[str, ...]
    degraded: bool


@dataclass(frozen=True, slots=True)
class PipelineResult:
    workflow_run_id: str
    release_id: str
    dbt_stages: tuple[str, ...]
    active_release: Mapping[str, str | int]
    bronze_readiness: BronzeReadiness | None = None
    historical_recovery_policy: str | None = None


CommandRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]
ProtectedCommandRunner = Callable[
    [Sequence[str], Path, Any], subprocess.CompletedProcess[str]
]
ReleaseChecker = Callable[[EnvironmentConfig], Mapping[str, str | int] | None]
BackendReleaseEvidence = Callable[[str], str | None]


_SECRET_PATTERNS = (
    re.compile(
        r"(?i)(password|passwd|secret|token|api[_-]?key|authorization)"
        r"(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"
    ),
    re.compile(r"(?i)(postgres(?:ql)?|clickhouse)://[^\s]+"),
)


def sanitize_text(value: str) -> str:
    """Redact common credential-bearing values before diagnostics are stored."""

    sanitized = value
    for pattern in _SECRET_PATTERNS:
        if "://" in pattern.pattern:
            sanitized = pattern.sub(
                lambda match: f"{match.group(1)}://[REDACTED]",
                sanitized,
            )
        else:
            sanitized = pattern.sub(
                lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]",
                sanitized,
            )
    return sanitized


def validate_run_identity(identity: RunIdentity) -> RunIdentity:
    if not isinstance(identity.workflow_run_id, str):
        raise ConfigurationError("Workflow run identity must be text")
    if not identity.workflow_run_id.strip():
        raise ConfigurationError("Workflow run identity is required")
    if len(identity.workflow_run_id) > 250:
        raise ConfigurationError("Workflow run identity is too long")
    if any(character in identity.workflow_run_id for character in "\r\n\x00"):
        raise ConfigurationError("Workflow run identity contains control characters")
    if not isinstance(identity.git_sha, str) or not re.fullmatch(
        r"[0-9a-fA-F]{7,64}",
        identity.git_sha,
    ):
        raise ConfigurationError("Git commit identity is invalid")
    if not identity.contract_version.strip():
        raise ConfigurationError("Data Contract version is required")
    if identity.hash_version <= 0:
        raise ConfigurationError("Hash version must be positive")
    if type(identity.allow_partial) is not bool:
        raise ConfigurationError("Partial-run authorization must be boolean")
    if not identity.bronze_run_ids:
        raise ConfigurationError("At least one Bronze run ID is required")

    normalized_ids = []
    for run_id in identity.bronze_run_ids:
        try:
            normalized_ids.append(str(UUID(str(run_id))))
        except (ValueError, AttributeError, TypeError) as error:
            raise ConfigurationError("Bronze run IDs must be UUIDs") from error

    if len(normalized_ids) != len(set(normalized_ids)):
        raise ConfigurationError("Duplicate Bronze run IDs are not authorized")

    if identity.historical_recovery_policy is not None:
        from historical_recovery import POLICY_ID, EXPECTED_RUNS

        if identity.historical_recovery_policy != POLICY_ID:
            raise ConfigurationError("Unknown historical recovery policy")

        if identity.allow_partial:
            raise ConfigurationError(
                "Historical recovery cannot enable general partial publication"
            )

        if identity.contract_version != "3.0.0" or identity.hash_version != 1:
            raise ConfigurationError("Historical recovery contract mismatch")

        historical_ids = {
            run_id for run_id, item in EXPECTED_RUNS.items()
            if item["status"] == "partial"
        }

        if set(normalized_ids).intersection(EXPECTED_RUNS) != historical_ids:
            raise ConfigurationError("Historical recovery run identity mismatch")
        if len(normalized_ids) != len(HISTORICAL_RECOVERY_REQUIRED_UNITS):
            raise ConfigurationError("Historical handoff requires nine collection run IDs")

    return RunIdentity(
        workflow_run_id=identity.workflow_run_id,
        git_sha=identity.git_sha,
        bronze_run_ids=tuple(normalized_ids),
        contract_version=identity.contract_version,
        hash_version=identity.hash_version,
        allow_partial=identity.allow_partial,
        historical_recovery_policy=identity.historical_recovery_policy,
    )


def validate_environment(config: EnvironmentConfig) -> EnvironmentConfig:
    if config.dbt_target not in SUPPORTED_DBT_TARGETS:
        raise ConfigurationError("Unsupported dbt target")
    if not config.expected_database.strip():
        raise ConfigurationError("Expected PostgreSQL database is required")
    if not config.clickhouse_host.strip():
        raise ConfigurationError("ClickHouse host is required")
    if not 1 <= config.clickhouse_port <= 65535:
        raise ConfigurationError("ClickHouse port is invalid")
    if not config.clickhouse_database.strip():
        raise ConfigurationError("ClickHouse database is required")
    if not math.isfinite(config.lock_timeout_seconds) or config.lock_timeout_seconds <= 0:
        raise ConfigurationError("Warehouse lock timeout must be positive")
    if config.loader_batch_size <= 0:
        raise ConfigurationError("Loader batch size must be positive")
    if (
        not math.isfinite(config.subprocess_timeout_seconds)
        or config.subprocess_timeout_seconds <= 0
    ):
        raise ConfigurationError("Subprocess timeout must be positive")

    required_paths = (
        ("repository", config.repo_root, False),
        ("dbt Python", config.dbt_python, True),
        ("dbt runner", config.dbt_runner, True),
        ("dbt profiles directory", config.dbt_profiles, False),
        ("Loader Python", config.loader_python, True),
        ("Loader script", config.loader_script, True),
    )
    for label, path, is_file in required_paths:
        exists = path.is_file() if is_file else path.is_dir()
        if not exists:
            raise ConfigurationError(f"{label} is unavailable")

    if (
        os.environ.get("MATCHPOINT_ENVIRONMENT", "").strip().lower()
        == "production"
        and not config.require_runtime_secrets
    ):
        raise ConfigurationError(
            "Production cannot disable runtime secret validation"
        )

    if config.require_runtime_secrets:
        if not any(os.environ.get(name) for name in ("PG_PASSWORD", "POSTGRES_PASSWORD")):
            raise ConfigurationError("PostgreSQL runtime secret is unavailable")
        if not any(os.environ.get(name) for name in ("CH_PASSWORD", "CLICKHOUSE_PASSWORD")):
            raise ConfigurationError("ClickHouse runtime secret is unavailable")

    return config


def build_dbt_command(config: EnvironmentConfig, stage: str) -> list[str]:
    if stage not in {"debug", "parse", "seed", "run", "test"}:
        raise ConfigurationError(f"Unsupported dbt stage: {stage}")

    command = [
        str(config.dbt_python),
        str(config.dbt_runner),
        stage,
        "--profiles-dir",
        str(config.dbt_profiles),
        "--target",
        config.dbt_target,
        "--no-use-colors",
    ]
    if stage in {"parse", "test"}:
        command.append("--warn-error")
    return command


def build_loader_command(
    config: EnvironmentConfig,
    release_id: str,
    *,
    expected_active_release: str | None = None,
    enforce_active_precondition: bool = False,
    operational_contract_version: str | None = None,
    historical_recovery_policy: str | None = None,
    fresh_run_ids: Sequence[str] = (),
    operational_run_ids: Sequence[str] = (),
) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9_]+", release_id):
        raise ConfigurationError("Release ID contains unsupported characters")
    if expected_active_release is not None and not re.fullmatch(
        r"[A-Za-z0-9_]+",
        expected_active_release,
    ):
        raise ConfigurationError("Expected active release contains unsupported characters")
    command = [
        str(config.loader_python),
        str(config.loader_script),
        "--release-id",
        release_id,
        "--batch-size",
        str(config.loader_batch_size),
    ]
    if enforce_active_precondition:
        if expected_active_release is None:
            command.append("--expect-no-active-release")
        else:
            command.extend(("--expected-active-release", expected_active_release))
    if historical_recovery_policy is not None:
        from historical_recovery import POLICY_ID
        if historical_recovery_policy != POLICY_ID:
            raise ConfigurationError("Unknown historical recovery policy")
        try:
            normalized = [str(UUID(str(value))) for value in fresh_run_ids]
        except (ValueError, TypeError, AttributeError):
            raise ConfigurationError("Invalid historical recovery run identity") from None
        if len(normalized) != 8 or len(set(normalized)) != 8:
            raise ConfigurationError("Historical recovery requires eight unique run IDs")
        if any(UUID(value).int == 0 for value in normalized):
            raise ConfigurationError("Historical recovery run identity is invalid")
        if operational_contract_version is not None or operational_run_ids:
            raise ConfigurationError("Operational evidence cannot be combined with historical recovery")
        command.extend(("--historical-recovery-policy", historical_recovery_policy))
        for value in normalized:
            command.extend(("--fresh-run-id", value))
    elif operational_contract_version is not None:
        if operational_contract_version != ACTIVE_OPERATIONAL_CONTRACT_VERSION:
            raise ConfigurationError("Unsupported operational contract version")
        if fresh_run_ids:
            raise ConfigurationError("Recovery run IDs require a historical policy")
        try:
            normalized = [str(UUID(str(value))) for value in operational_run_ids]
        except (ValueError, TypeError, AttributeError):
            raise ConfigurationError("Invalid operational run identity") from None
        if len(normalized) != len(REQUIRED_COLLECTION_UNITS) or len(set(normalized)) != len(REQUIRED_COLLECTION_UNITS):
            raise ConfigurationError("Operational contract requires five unique run IDs")
        if any(UUID(value).int == 0 for value in normalized):
            raise ConfigurationError("Operational run identity is invalid")
        command.extend(("--operational-contract-version", operational_contract_version))
        for value in normalized:
            command.extend(("--operational-run-id", value))
    elif fresh_run_ids or operational_run_ids:
        raise ConfigurationError("Run evidence requires an explicit contract version")
    return command


def release_id_for(workflow_run_id: str) -> str:
    prefix = re.sub(r"[^A-Za-z0-9_]+", "_", workflow_run_id).strip("_")
    prefix = prefix[:40] or "run"
    digest = hashlib.sha256(workflow_run_id.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


class _BoundedOutputCollector:
    def __init__(
        self,
        stream: Any,
        stream_name: str,
        limit: int = MAX_CAPTURED_OUTPUT_CHARS,
    ):
        self.stream = stream
        self.stream_name = stream_name
        self.limit = limit
        self._chunks: list[str] = []
        self._length = 0
        self._truncated = False

    def consume(self) -> None:
        try:
            while True:
                chunk = self.stream.read(4096)
                if not chunk:
                    return
                if not isinstance(chunk, str):
                    chunk = chunk.decode("utf-8", errors="replace")
                remaining = self.limit - self._length
                if remaining > 0:
                    self._chunks.append(chunk[:remaining])
                    self._length += min(len(chunk), remaining)
                if len(chunk) > remaining:
                    self._truncated = True
        except (OSError, ValueError):
            # The owning process cleanup may close a pipe while the drainer is
            # waking up. The process outcome remains authoritative.
            return

    def text(self) -> str:
        value = "".join(self._chunks)
        if self._truncated:
            return "[subprocess output truncated]\n" + value
        return value


def _start_output_drainers(process: Any) -> tuple[list[_BoundedOutputCollector], list[threading.Thread]]:
    collectors: list[_BoundedOutputCollector] = []
    threads: list[threading.Thread] = []
    for name in ("stdout", "stderr"):
        stream = getattr(process, name, None)
        if stream is None:
            continue
        collector = _BoundedOutputCollector(stream, name)
        thread = threading.Thread(
            target=collector.consume,
            name=f"matchpoint-subprocess-{name}",
            daemon=True,
        )
        collectors.append(collector)
        threads.append(thread)
        thread.start()
    return collectors, threads


def _owned_process_creation_kwargs() -> dict[str, Any]:
    return owned_process_creation_kwargs()


def _terminate_owned_process_tree(process: Any) -> None:
    terminate_owned_process_tree(process)


def _stop_owned_process(process: Any) -> None:
    _terminate_owned_process_tree(process)


def _finish_output_drainers(
    process: Any,
    collectors: Sequence[_BoundedOutputCollector],
    threads: Sequence[threading.Thread],
) -> str:
    for thread in threads:
        thread.join(timeout=1.0)
    for collector in collectors:
        stream = collector.stream
        try:
            stream.close()
        except (OSError, ValueError):
            pass
    for thread in threads:
        thread.join(timeout=0.1)
    return "\n".join(
        f"{collector.stream_name}: {collector.text()}"
        for collector in collectors
        if collector.text()
    )


def build_downstream_child_environment(
    command: Sequence[str],
) -> dict[str, str]:
    """Restrict credentials to their intended downstream subprocess."""
    common = {
        "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL",
        "LC_CTYPE", "TZ", "TMPDIR", "TEMP", "TMP",
        "SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC",
        "PATHEXT", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
        "PYTHONPATH", "PYTHONUTF8", "PYTHONIOENCODING",
        "PYTHONUNBUFFERED", "VIRTUAL_ENV",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE",
    }

    dbt = {
        "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
        "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_TEST_DB",
        "DBT_TARGET", "DBT_SCHEMA", "DBT_THREADS",
        "DBT_TARGET_PATH", "DBT_LOG_PATH", "MATCHPOINT_DBT_JIT",
        "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS",
        "PGOPTIONS",
    }

    loader = {
        "PG_HOST", "PG_PORT", "PG_DATABASE",
        "PG_USER", "PG_PASSWORD", "PG_GOLD_SCHEMA",
        "CH_HOST", "CH_PORT", "CH_DATABASE",
        "CH_USER", "CH_PASSWORD",
        "CLICKHOUSE_HOST", "CLICKHOUSE_PORT", "CLICKHOUSE_DB",
        "CLICKHOUSE_USER", "CLICKHOUSE_PASSWORD",
    }

    allowed = set(common)
    script = Path(command[1]).name if len(command) > 1 else ""

    if script == "run_dbt.py":
        allowed.update(dbt)
    elif script in {"gold_loader.py", "provision_serving_views.py"}:
        allowed.update(loader)

    environment = {
        key: value for key, value in os.environ.items()
        if key in allowed
    }

    if script == "run_dbt.py":
        environment["MATCHPOINT_ENVIRONMENT"] = os.environ.get(
            "MATCHPOINT_ENVIRONMENT", ""
        ).strip().lower()

    if script in {"gold_loader.py", "provision_serving_views.py"}:
        runtime_environment = os.environ.get(
            "MATCHPOINT_ENVIRONMENT", ""
        ).strip().lower()

        environment["MATCHPOINT_ENVIRONMENT"] = runtime_environment

        if runtime_environment == "production":
            if environment.get("PG_GOLD_SCHEMA", "gold") != "gold":
                raise ConfigurationError("Production loader requires the Gold schema")
            environment["PG_GOLD_SCHEMA"] = "gold"
            required = (
                "PG_HOST", "PG_PORT", "PG_DATABASE",
                "PG_USER", "PG_PASSWORD",
                "CH_HOST", "CH_PORT", "CH_DATABASE",
                "CH_USER", "CH_PASSWORD",
            )

            if any(not environment.get(key) for key in required):
                raise ConfigurationError(
                    "Dedicated production loader configuration is incomplete"
                )

            if (
                environment["PG_USER"] == os.environ.get("POSTGRES_USER")
                or environment["PG_PASSWORD"] == os.environ.get("POSTGRES_PASSWORD")
            ):
                raise ConfigurationError(
                    "Production loader credentials must be isolated"
                )

            environment["MATCHPOINT_PROCESS_TREE_ROOT"] = "1"
            return environment

        if "MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY" in os.environ:
            environment["MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY"] = (
                os.environ["MATCHPOINT_ALLOW_GOLD_SCHEMA_DISCOVERY"]
            )

        for target, fallback in (
            ("PG_HOST", "POSTGRES_HOST"),
            ("PG_PORT", "POSTGRES_PORT"),
            ("PG_DATABASE", "POSTGRES_DB"),
            ("PG_USER", "POSTGRES_USER"),
            ("PG_PASSWORD", "POSTGRES_PASSWORD"),
        ):
            if target not in environment and fallback in os.environ:
                environment[target] = os.environ[fallback]

    environment["MATCHPOINT_PROCESS_TREE_ROOT"] = "1"
    return environment

def _run_owned_process(
    command: Sequence[str],
    cwd: Path,
    *,
    timeout_seconds: float,
    connection: Any | None = None,
    verify_connection: Callable[[Any], None] | None = None,
    poll_interval_seconds: float = 0.5,
    cancel_event: threading.Event | None = None,
) -> subprocess.CompletedProcess[str]:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ConfigurationError("Subprocess timeout must be positive")
    if (
        not math.isfinite(poll_interval_seconds)
        or poll_interval_seconds < 0
    ):
        raise ConfigurationError("Subprocess poll interval cannot be negative")

    process = spawn_owned_process(
        list(command),
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=build_downstream_child_environment(command),
    )
    collectors, threads = _start_output_drainers(process)
    failure: BaseException | None = None
    started = time.monotonic()
    try:
        while process.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                raise CommandCancelledError(
                    "Owned subprocess cancellation requested"
                )
            if time.monotonic() - started >= timeout_seconds:
                raise CommandTimeoutError(
                    f"Owned subprocess exceeded {timeout_seconds:g} seconds"
                )
            if verify_connection is not None:
                verify_connection(connection)
            remaining = timeout_seconds - (time.monotonic() - started)
            if remaining > 0 and poll_interval_seconds > 0:
                time.sleep(min(poll_interval_seconds, remaining))
    except BaseException as error:
        failure = error
    finally:
        _stop_owned_process(process)
        output = _finish_output_drainers(process, collectors, threads)

    if failure is not None:
        if isinstance(failure, (CommandTimeoutError, CommandCancelledError)):
            if output:
                failure.args = (f"{failure.args[0]}\n{sanitize_text(output)}",)
        raise failure

    result = subprocess.CompletedProcess(
        list(command),
        process.returncode,
        next((collector.text() for collector in collectors if collector.stream_name == "stdout"), ""),
        next((collector.text() for collector in collectors if collector.stream_name == "stderr"), ""),
    )
    if result.returncode != 0:
        output = sanitize_text(
            "\n".join(part for part in (result.stdout, result.stderr) if part)
        )
        raise CommandExecutionError(command, result.returncode, output)
    return result


def run_command(
    command: Sequence[str],
    cwd: Path,
    *,
    timeout_seconds: float = DEFAULT_SUBPROCESS_TIMEOUT_SECONDS,
    cancel_event: threading.Event | None = None,
) -> subprocess.CompletedProcess[str]:
    return _run_owned_process(
        command,
        cwd,
        timeout_seconds=timeout_seconds,
        cancel_event=cancel_event,
    )


def verify_packaged_provenance(
    repo_root: Path,
    declared_git_sha: str,
) -> str:
    """Verify packaged runtime identity and source integrity."""
    import hashlib
    import json

    manifest_path = repo_root / "runtime-provenance.json"

    try:
        manifest = json.loads(
            manifest_path.read_text(encoding="utf-8")
        )

        runtime_sha = manifest["git_sha"]
        files = manifest["files"]

        if not re.fullmatch(r"[0-9a-f]{40}", runtime_sha):
            raise ValueError("Invalid runtime revision")

        if not runtime_sha.startswith(declared_git_sha.lower()):
            raise ConfigurationError(
                "Runtime Git provenance does not match handoff metadata"
            )

        if not isinstance(files, dict) or not files:
            raise ValueError("Missing runtime inventory")

        dag_root = (
            Path("/opt/airflow/dags")
            if repo_root.resolve() == Path("/opt/matchpoint").resolve()
            else repo_root / "airflow" / "dags"
        )
        roots = (
            repo_root / "scrapers",
            repo_root / "database",
            repo_root / "dbt",
            repo_root / "clickhouse_loader",
            repo_root / "clickhouse" / "contracts",
            dag_root,
        )

        allowed = {
            (repo_root / "matchpoint_process_tree.py").resolve()
        }

        for root in roots:
            for path in root.rglob("*"):
                if not path.is_file():
                    continue
                if any(
                    part in {
                        "__pycache__", "target", "logs",
                        ".pytest_cache", "dbt_packages"
                    }
                    for part in path.relative_to(root).parts
                ):
                    continue
                if path.suffix == ".pyc":
                    continue
                allowed.add(path.resolve())

        expected = {str(path) for path in allowed}

        if set(files) != expected:
            raise ValueError("Runtime inventory mismatch")

        for filename, digest in files.items():
            path = Path(filename)

            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("Invalid source digest")

            actual = hashlib.sha256(path.read_bytes()).hexdigest()

            if actual != digest:
                raise ValueError("Runtime source integrity mismatch")

    except ConfigurationError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise ConfigurationError(
            "Packaged runtime provenance could not be verified"
        ) from None

    return runtime_sha

def verify_runtime_git_provenance(
    repo_root: Path,
    declared_git_sha: str,
) -> str:
    """Verify that runtime source provenance matches declared handoff metadata.

    A syntactically valid SHA in ``dag_run.conf`` is metadata only. Runtime
    provenance is independently read from the checked-out runtime and must
    match the declared SHA (which may be a full SHA or an unambiguous prefix).
    """

    if not re.fullmatch(r"[0-9a-fA-F]{7,64}", declared_git_sha):
        raise ConfigurationError("Declared Git provenance is invalid")

    if (os.environ.get("MATCHPOINT_PACKAGED_RUNTIME") == "1" or (repo_root / "runtime-provenance.json").exists()):
        return verify_packaged_provenance(
            repo_root, declared_git_sha
        )

    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ConfigurationError("Runtime Git provenance could not be verified") from error
    runtime_sha = result.stdout.strip().lower()
    if result.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", runtime_sha):
        raise ConfigurationError("Runtime Git provenance could not be verified")
    if not runtime_sha.startswith(declared_git_sha.lower()):
        raise ConfigurationError("Runtime Git provenance does not match handoff metadata")
    return runtime_sha


def run_monitored_command(
    command: Sequence[str],
    cwd: Path,
    connection: Any,
    verify_connection: Callable[[Any], None],
    *,
    poll_interval_seconds: float = 0.5,
    timeout_seconds: float = DEFAULT_SUBPROCESS_TIMEOUT_SECONDS,
    cancel_event: threading.Event | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a command while checking the original lock session.

    This is a fail-closed monitor. It never reconnects and never treats a new
    session as ownership of the original advisory lock. Polling detects a
    lost session; it cannot remove the tiny race between the final probe and
    the loader's atomic ClickHouse pointer exchange. Callers must reconcile
    the active pointer before any retry or recovery decision.
    """

    return _run_owned_process(
        command,
        cwd,
        timeout_seconds=timeout_seconds,
        connection=connection,
        verify_connection=verify_connection,
        poll_interval_seconds=poll_interval_seconds,
        cancel_event=cancel_event,
    )


def _row_value(row: Any, name: str, index: int) -> Any:
    if isinstance(row, Mapping):
        return row[name]
    return row[index]


def verify_bronze_readiness(
    connection: Any,
    identity: RunIdentity,
    expected_database: str,
) -> BronzeReadiness:
    current_database = connection.execute(
        "SELECT current_database()"
    ).fetchone()[0]
    if current_database != expected_database:
        raise BronzeReadinessError("PostgreSQL database identity mismatch")

    running = connection.execute(
        """
        SELECT run_id::text, source_name
        FROM bronze.collection_runs
        WHERE status = 'running'
        ORDER BY run_id
        """
    ).fetchall()
    if running:
        raise BronzeReadinessError("Bronze has unfinished collection runs")

    rows = connection.execute(
        """
        SELECT
            run_id::text,
            source_name,
            collection_scope,
            status,
            finished_at,
            contract_version,
            hash_version
        FROM bronze.collection_runs
        WHERE run_id = ANY(%s)
        ORDER BY run_id
        """,
        ([UUID(run_id) for run_id in identity.bronze_run_ids],),
    ).fetchall()

    if len(rows) != len(identity.bronze_run_ids):
        raise BronzeReadinessError("Bronze run identity set is incomplete")

    found_ids = {
        str(_row_value(row, "run_id", 0))
        for row in rows
    }
    expected_ids = set(identity.bronze_run_ids)
    if found_ids != expected_ids:
        raise BronzeReadinessError("Bronze run identity set is incomplete")

    source_names = tuple(_row_value(row, "source_name", 1) for row in rows)
    collection_units = tuple(
        (
            _row_value(row, "source_name", 1),
            _row_value(row, "collection_scope", 2),
        )
        for row in rows
    )
    expected_collection_units = (
        HISTORICAL_RECOVERY_REQUIRED_UNITS
        if identity.historical_recovery_policy is not None
        else REQUIRED_COLLECTION_UNITS
    )
    if (
        set(collection_units) != expected_collection_units
        or len(collection_units) != len(expected_collection_units)
    ):
        raise BronzeReadinessError(
            "Bronze readiness does not cover every required source collection unit"
        )

    historical_partial_ids = set()

    if identity.historical_recovery_policy is not None:
        from historical_recovery import (
            POLICY_ID,
            EXPECTED_RUNS,
            HistoricalRecoveryError,
            verify_historical_snapshot,
        )

        if (
            identity.historical_recovery_policy != POLICY_ID
            or identity.allow_partial
        ):
            raise BronzeReadinessError("Invalid historical recovery policy")

        historical_partial_ids = {
            run_id for run_id, item in EXPECTED_RUNS.items()
            if item["status"] == "partial"
        }

        if set(identity.bronze_run_ids).intersection(EXPECTED_RUNS) != historical_partial_ids:
            raise BronzeReadinessError("Historical recovery run identity mismatch")

        try:
            verify_historical_snapshot(connection)
        except HistoricalRecoveryError as error:
            raise BronzeReadinessError(
                "Historical recovery evidence failed validation"
            ) from error

    statuses = []
    degraded = False
    for row in rows:
        status = _row_value(row, "status", 3)
        finished_at = _row_value(row, "finished_at", 4)
        contract_version = _row_value(row, "contract_version", 5)
        hash_version = _row_value(row, "hash_version", 6)

        if status == "partial":
            historical_exception = (
                str(_row_value(row, "run_id", 0)) in historical_partial_ids
                and _row_value(row, "source_name", 1) == "bayt"
                and _row_value(row, "collection_scope", 2) == "default"
            )

            if not identity.allow_partial and not historical_exception:
                raise BronzeReadinessError("Partial Bronze run is not authorized")

            degraded = True
        elif status != "completed":
            raise BronzeReadinessError("Bronze run is not complete")
        if not isinstance(finished_at, datetime):
            raise BronzeReadinessError("Bronze completion timestamp is invalid")
        if finished_at.tzinfo is None or finished_at.utcoffset() != timedelta(0):
            raise BronzeReadinessError("Bronze completion timestamp is not UTC")
        if contract_version != identity.contract_version:
            raise BronzeReadinessError("Bronze Contract version mismatch")
        if hash_version != identity.hash_version:
            raise BronzeReadinessError("Bronze hash version mismatch")
        statuses.append(status)

    return BronzeReadiness(
        workflow_run_id=identity.workflow_run_id,
        bronze_run_ids=identity.bronze_run_ids,
        source_names=tuple(sorted(source_names)),
        statuses=tuple(statuses),
        degraded=degraded,
    )


def _load_protected_executor(repo_root: Path) -> Any:
    module_path = repo_root / "dbt" / "run_protected.py"
    spec = importlib.util.spec_from_file_location(
        "matchpoint_protected_dbt",
        module_path,
    )
    if spec is None or spec.loader is None:
        raise ConfigurationError("Protected dbt executor cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_active_release(
    config: EnvironmentConfig,
    *,
    allow_missing: bool = True,
) -> Mapping[str, str | int] | None:
    query = (
        "SELECT release_id, toString(table_count), status "
        "FROM `__active_release` LIMIT 1 FORMAT TabSeparated"
    )
    query_parameters = urllib.parse.urlencode(
        {"database": config.clickhouse_database}
    )
    request = urllib.request.Request(
        f"http://{config.clickhouse_host}:{config.clickhouse_port}/?{query_parameters}",
        data=query.encode("utf-8"),
        method="POST",
    )
    user = os.environ.get("CH_USER", os.environ.get("CLICKHOUSE_USER"))
    password = os.environ.get(
        "CH_PASSWORD",
        os.environ.get("CLICKHOUSE_PASSWORD"),
    )
    if user:
        request.add_header("X-ClickHouse-User", user)
    if password:
        request.add_header("X-ClickHouse-Key", password)

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8", errors="replace").strip()
    except urllib.error.HTTPError as error:
        if allow_missing and error.code == 404:
            return None
        raise OrchestrationError("Active-release verification failed") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise OrchestrationError("Active-release verification failed") from error

    values = body.split("\t")
    if len(values) != 3:
        raise OrchestrationError("Active-release response shape is invalid")
    release_id, table_count, status = values
    try:
        table_count_value = int(table_count)
    except ValueError as error:
        raise OrchestrationError("Active-release table count is invalid") from error

    if not release_id or table_count_value != REQUIRED_RELEASE_TABLE_COUNT or status != "published":
        raise OrchestrationError("Active-release pointer is not publishable")
    serving_request = urllib.request.Request(
        f"http://{config.clickhouse_host}:{config.clickhouse_port}/?{query_parameters}",
        data=(
            "SELECT release_id FROM `vw_active_release_info` LIMIT 1 "
            "FORMAT TabSeparated"
        ).encode("utf-8"),
        method="POST",
    )
    if user:
        serving_request.add_header("X-ClickHouse-User", user)
    if password:
        serving_request.add_header("X-ClickHouse-Key", password)
    try:
        with urllib.request.urlopen(serving_request, timeout=30) as response:
            serving_release = response.read().decode(
                "utf-8", errors="replace"
            ).strip()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as error:
        raise OrchestrationError(
            "Analytical serving readiness verification failed"
        ) from error
    verify_serving_release(release_id, serving_release)
    return {
        "release_id": release_id,
        "table_count": table_count_value,
        "status": status,
        "serving_release_id": serving_release,
    }


def verify_serving_release(active_release: str, serving_release: str) -> None:
    """Fail closed when Power BI's current serving marker is not active."""
    if not active_release or serving_release != active_release:
        raise OrchestrationError(
            "Analytical serving release does not match active release"
        )


def reconcile_uncertain_publication(
    config: EnvironmentConfig,
    expected_release_id: str,
    release_checker: ReleaseChecker,
    cause: BaseException,
) -> Mapping[str, str | int]:
    """Classify an uncertain loader outcome without retrying or overwriting."""

    try:
        active_release = release_checker(config)
    except Exception as error:
        raise PublicationOutcomeUncertain(
            "Publication outcome is uncertain and active-release reconciliation failed"
        ) from error

    if active_release is not None and active_release.get("release_id") == expected_release_id:
        return active_release

    raise PublicationOutcomeUncertain(
        "Publication outcome is uncertain; active release differs, so no retry "
        "or rollback was performed"
    ) from cause


def _response_release_evidence(response: Any) -> str:
    """Read one server-derived release identifier from an analytical response."""

    headers = getattr(response, "headers", None)
    if headers is None:
        raise OrchestrationError(
            "Backend response did not provide release-aware evidence"
        )

    get_all = getattr(headers, "get_all", None)
    if callable(get_all):
        values = get_all(BACKEND_RELEASE_EVIDENCE_HEADER) or []
    else:
        value = headers.get(BACKEND_RELEASE_EVIDENCE_HEADER)
        values = [] if value is None else [value]

    normalized = [value.strip() for value in values if isinstance(value, str)]
    if (
        len(normalized) != 1
        or not re.fullmatch(r"[A-Za-z0-9_]+", normalized[0])
    ):
        raise OrchestrationError(
            "Backend response release evidence is missing or ambiguous"
        )
    return normalized[0]


def verify_operational_evidence(config, identity, conf, connection):
    if identity.historical_recovery_policy is not None:
        return

    current_database = connection.execute(
        "SELECT current_database()"
    ).fetchone()[0]

    if current_database != config.expected_database:
        raise ConfigurationError("Warehouse identity mismatch")

    rows = connection.execute(
        """
        SELECT run_id::text, source_name, collection_scope,
               status, started_at, finished_at,
               contract_version, hash_version,
               metadata ->> 'load_strategy'
        FROM bronze.collection_runs
        WHERE run_id = ANY(%s)
        """,
        ([UUID(run_id) for run_id in identity.bronze_run_ids],),
    ).fetchall()

    if len(rows) != len(REQUIRED_COLLECTION_UNITS):
        raise ConfigurationError("Incomplete operational evidence")

    expected = {
        item["run_id"]: (item["source_name"], item["collection_scope"])
        for item in conf["sources"].values()
    }

    now = datetime.now(timezone.utc)
    observed = set()

    for row in rows:
        rid, source, scope, status, started, finished, contract, version, strategy = row

        valid = (
            rid not in observed
            and expected.get(rid) == (source, scope)
            and status == "completed"
            and isinstance(started, datetime)
            and isinstance(finished, datetime)
            and started.utcoffset() is not None
            and finished.utcoffset() is not None
            and started <= finished <= now
            and now - started <= timedelta(hours=72)
            and contract == identity.contract_version
            and version == identity.hash_version
            and strategy == (
                "incremental"
                if conf.get("load_strategy") == "recurring"
                and source == "egyincs"
                else "full"
            )
        )

        if not valid:
            raise ConfigurationError("Incompatible operational Bronze evidence")

        observed.add(rid)

    if observed != set(expected):
        raise ConfigurationError("Operational evidence identity mismatch")


def execute_protected_lifecycle(
    config: EnvironmentConfig,
    identity: RunIdentity,
    connection_factory: Callable[[], Any],
    *,
    command_runner: CommandRunner = run_command,
    protected_command_runner: ProtectedCommandRunner | None = None,
    release_checker: ReleaseChecker = verify_active_release,
    operational_handoff: Mapping[str, Any] | None = None,
    verify_existing_gold: Callable[[Any], None] | None = None,
    provision_recovery_serving: Callable[[Any, str], None] | None = None,
) -> PipelineResult:
    if (verify_existing_gold is None) != (provision_recovery_serving is None):
        raise ConfigurationError("Publication recovery requires Gold and serving verification")
    config = validate_environment(config)
    identity = validate_run_identity(identity)
    protected = _load_protected_executor(config.repo_root)
    manager = ConcurrencyManager(
        connection_factory,
        timeout=config.lock_timeout_seconds,
    )
    release_id = release_id_for(identity.workflow_run_id)
    expected_active = release_checker(config)
    if verify_existing_gold is not None and (
        identity.historical_recovery_policy is not None or expected_active is not None
    ):
        raise ConfigurationError("Publication-only recovery requires an empty active pointer and operational evidence")
    expected_active_id = (
        expected_active.get("release_id")
        if expected_active is not None
        else None
    )
    executed_stages: list[str] = []
    active_release: Mapping[str, str | int] | None = None
    loader_started = False
    bronze_readiness: BronzeReadiness | None = None

    def publication_gate(connection: Any) -> None:
        nonlocal bronze_readiness

        bronze_readiness = verify_bronze_readiness(
            connection, identity, config.expected_database
        )
        if identity.historical_recovery_policy is None:
            if operational_handoff is None:
                raise ConfigurationError("Operational handoff evidence is required")
            verify_operational_evidence(
                config, identity, operational_handoff, connection
            )

        if identity.historical_recovery_policy is not None:
            if bronze_readiness is None or not bronze_readiness.degraded:
                raise BronzeReadinessError(
                    "Historical recovery coverage evidence is missing"
                )

    def run_stage(stage: str, connection: Any) -> int:
        from downstream_security import verify_runtime_identity, load_gold_contract

        verify_runtime_identity(
            build_downstream_child_environment(
                build_dbt_command(config, stage)
            ),
            config.expected_database,
            "transformation",
            expected_gold=load_gold_contract(config.repo_root),
            allow_bootstrap=stage in {"seed", "run"},
        )
        if command_runner is run_command:
            run_monitored_command(
                build_dbt_command(config, stage),
                config.repo_root,
                connection,
                protected.verify_session,
                timeout_seconds=config.subprocess_timeout_seconds,
            )
        else:
            command_runner(build_dbt_command(config, stage), config.repo_root)
        executed_stages.append(stage)
        return 0

    def publish_after_dbt(connection: Any) -> None:
        nonlocal active_release, loader_started
        protected.verify_session(connection)
        publication_gate(connection)

        if identity.historical_recovery_policy is not None:
            if bronze_readiness is None or not bronze_readiness.degraded:
                raise BronzeReadinessError(
                    "Historical publication requires verified degraded coverage"
                )

        from historical_recovery import EXPECTED_RUNS

        historical_partial_ids = {
            run_id for run_id, item in EXPECTED_RUNS.items()
            if item["status"] == "partial"
        }
        historical_fresh_run_ids = (
            [
                str(UUID(str(run_id)))
                for run_id in identity.bronze_run_ids
                if str(UUID(str(run_id))) not in historical_partial_ids
            ]
            if identity.historical_recovery_policy is not None
            else []
        )
        loader_command = build_loader_command(
            config,
            release_id,
            expected_active_release=expected_active_id,
            enforce_active_precondition=True,
            historical_recovery_policy=identity.historical_recovery_policy,
            fresh_run_ids=historical_fresh_run_ids,
            operational_contract_version=(
                None if identity.historical_recovery_policy is not None
                else ACTIVE_OPERATIONAL_CONTRACT_VERSION
            ),
            operational_run_ids=(
                () if identity.historical_recovery_policy is not None
                else identity.bronze_run_ids
            ),
        )
        from downstream_security import verify_runtime_identity, load_gold_contract

        verify_runtime_identity(
            build_downstream_child_environment(loader_command),
            config.expected_database,
            "loader",
            expected_gold=load_gold_contract(config.repo_root),
        )

        loader_started = True

        try:
            if protected_command_runner is None:
                run_monitored_command(
                    loader_command,
                    config.repo_root,
                    connection,
                    protected.verify_session,
                    timeout_seconds=config.subprocess_timeout_seconds,
                )
            else:
                protected_command_runner(
                    loader_command,
                    config.repo_root,
                    connection,
                )
            protected.verify_session(connection)
            if provision_recovery_serving is not None:
                provision_recovery_serving(connection, release_id)
            active_release = release_checker(config)
        except (
            LockConnectionLostError,
            CommandExecutionError,
            CommandTimeoutError,
            CommandCancelledError,
        ) as error:
            active_release = reconcile_uncertain_publication(
                config,
                release_id,
                release_checker,
                error,
            )
        if active_release is None:
            raise OrchestrationError("Loader completed without an active release")
        if active_release.get("release_id") != release_id:
            raise OrchestrationError("Loader release does not match active pointer")

    try:
        if verify_existing_gold is None:
            protected.execute_protected(
                manager,
                run_stage,
                publication_gate=publication_gate,
                after_stages=publish_after_dbt,
            )
        else:
            with manager.warehouse() as connection:
                protected.verify_session(connection)
                publication_gate(connection)
                verify_existing_gold(connection)
                protected.verify_session(connection)
                publish_after_dbt(connection)
                protected.verify_session(connection)
    except LockConnectionLostError as error:
        if not loader_started:
            raise
        active_release = reconcile_uncertain_publication(
            config,
            release_id,
            release_checker,
            error,
        )

    if active_release is None:
        raise OrchestrationError("Protected lifecycle returned without publication")
    return PipelineResult(workflow_run_id=identity.workflow_run_id, release_id=release_id, dbt_stages=tuple(executed_stages), active_release=active_release, bronze_readiness=bronze_readiness, historical_recovery_policy=identity.historical_recovery_policy)


def verify_backend_analytical_consumption(
    base_url: str,
    routes: Sequence[str] = DEFAULT_BACKEND_ROUTES,
    *,
    expected_release_id: str | None = None,
    release_checker: Callable[[], Mapping[str, str | int] | None] | None = None,
    backend_release_evidence: BackendReleaseEvidence | None = None,
) -> tuple[str, ...]:
    if expected_release_id is not None and release_checker is None:
        raise ConfigurationError(
            "A release checker is required when verifying intended release consumption"
        )
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ConfigurationError("Backend base URL is invalid")
    normalized_base = base_url.rstrip("/")

    verified = []
    for route in routes:
        if not route.startswith("/") or "?" in route and "#" in route:
            raise ConfigurationError("Backend route is invalid")
        request = urllib.request.Request(
            normalized_base + route,
            headers={"Accept": "application/json"},
        )
        if release_checker is not None:
            active_before = release_checker()
            if (
                active_before is None
                or active_before.get("release_id") != expected_release_id
            ):
                raise OrchestrationError(
                    "Active release changed before backend consumption check"
                )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status != 200:
                    raise OrchestrationError("Backend analytical endpoint failed")
                payload = json.loads(
                    response.read().decode("utf-8", errors="replace")
                )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise OrchestrationError("Backend analytical endpoint failed") from error
        if payload.get("success") is not True or "data" not in payload:
            raise OrchestrationError("Backend analytical response contract failed")
        if expected_release_id is not None:
            try:
                observed_release_id = (
                    backend_release_evidence(route)
                    if backend_release_evidence is not None
                    else _response_release_evidence(response)
                )
            except OrchestrationError:
                raise
            except Exception as error:
                raise OrchestrationError(
                    "Backend release-aware evidence could not be collected"
                ) from error
            if observed_release_id != expected_release_id:
                raise OrchestrationError(
                    "Backend request did not provide the intended release evidence"
                )
        if release_checker is not None:
            active_after = release_checker()
            if (
                active_after is None
                or active_after.get("release_id") != expected_release_id
            ):
                raise OrchestrationError(
                    "Active release changed during backend consumption check"
                )
        verified.append(route)
    return tuple(verified)
