"""MATCHPOINT dbt execution entry point.

Disable PostgreSQL JIT by default for the warehouse workload.
The setting applies only to the launched dbt process and its
database connections.

Set MATCHPOINT_DBT_JIT=on to enable JIT when benchmarking
or evaluating larger workloads.
"""

from __future__ import annotations

import os
import math
import subprocess
import sys
from typing import Any
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
ROOT = PROJECT_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from matchpoint_process_tree import (
    spawn_owned_process,
    terminate_owned_process_tree,
)

JIT_ENV_VAR = "MATCHPOINT_DBT_JIT"

DEFAULT_JIT_MODE = "off"
DEFAULT_TIMEOUT_SECONDS = 1800.0
TERMINATION_TIMEOUT_SECONDS = 10.0


def build_environment() -> dict[str, str]:
    """Build an isolated environment for the dbt subprocess."""

    environment = os.environ.copy()

    jit_mode = environment.get(
        JIT_ENV_VAR,
        DEFAULT_JIT_MODE,
    ).strip().lower()

    if jit_mode not in {"on", "off"}:
        raise ValueError(
            f"{JIT_ENV_VAR} must be 'on' or 'off'."
        )

    existing_options = environment.get(
        "PGOPTIONS",
        "",
    ).strip()

    jit_option = f"-c jit={jit_mode}"

    environment["PGOPTIONS"] = " ".join(
        option
        for option in (existing_options, jit_option)
        if option
    )

    return environment


def build_command(arguments: list[str]) -> list[str]:
    """Build the dbt command using the current Python environment."""

    executable_name = (
        "dbt.exe" if os.name == "nt" else "dbt"
    )

    executable = (
        Path(sys.executable).parent / executable_name
    )

    if not executable.is_file():
        raise FileNotFoundError(
            "dbt executable not found in the current Python "
            "environment. Install dbt/requirements.txt first."
        )

    return [
        str(executable),
        *arguments,
    ]


def _terminate_owned_process_tree(process: Any) -> None:
    terminate_owned_process_tree(process)


def main(arguments: list[str] | None = None) -> int:
    """Execute dbt and propagate its exit code."""

    if arguments is None:
        arguments = sys.argv[1:]

    if not arguments:
        print(
            "Usage: python dbt/run_dbt.py <dbt-command> [options]",
            file=sys.stderr,
        )
        return 2

    try:
        environment = build_environment()

        command = build_command(arguments)

        timeout_seconds = float(
            environment.get(
                "MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS",
                str(DEFAULT_TIMEOUT_SECONDS),
            )
        )
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS must be positive")

        process = spawn_owned_process(
            command,
            root_boundary=environment.get("MATCHPOINT_PROCESS_TREE_ROOT") != "1",
            cwd=PROJECT_DIR,
            env=environment,
        )
        try:
            return_code = process.wait(timeout=timeout_seconds)
            _terminate_owned_process_tree(process)
            return return_code
        except subprocess.TimeoutExpired:
            _terminate_owned_process_tree(process)
            print("MATCHPOINT dbt execution timed out.", file=sys.stderr)
            return 124

    except (ValueError, OSError) as exc:
        print(
            f"MATCHPOINT dbt runner error: {exc}",
            file=sys.stderr,
        )
        return 2

    except KeyboardInterrupt:
        if "process" in locals():
            _terminate_owned_process_tree(process)
        print(
            "\nMATCHPOINT dbt execution interrupted.",
            file=sys.stderr,
        )
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
