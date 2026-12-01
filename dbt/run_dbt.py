"""MATCHPOINT dbt execution entry point.

Disable PostgreSQL JIT by default for the warehouse workload.
The setting applies only to the launched dbt process and its
database connections.

Set MATCHPOINT_DBT_JIT=on to enable JIT when benchmarking
or evaluating larger workloads.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import Any
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent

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


def _linux_descendants(root_pid: int) -> list[int]:
    descendants: list[int] = []
    pending = [root_pid]
    while pending:
        parent_pid = pending.pop()
        children_file = Path(f"/proc/{parent_pid}/task/{parent_pid}/children")
        try:
            children = [int(value) for value in children_file.read_text().split()]
        except (FileNotFoundError, PermissionError, ValueError, OSError):
            children = []
        descendants.extend(children)
        pending.extend(children)
    return descendants


def _terminate_owned_process_tree(process: Any) -> None:
    """Terminate only the dbt child process tree owned by this wrapper."""

    if process.poll() is not None:
        return
    pid = getattr(process, "pid", None)
    if isinstance(pid, int) and pid > 0 and os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=TERMINATION_TIMEOUT_SECONDS,
            check=False,
        )
    elif isinstance(pid, int) and pid > 0:
        if os.environ.get("MATCHPOINT_PROCESS_TREE_ROOT") != "1":
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        else:
            for child_pid in reversed(_linux_descendants(pid)):
                try:
                    os.kill(child_pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    else:
        process.terminate()
    try:
        process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        if isinstance(pid, int) and pid > 0 and os.name != "nt":
            if os.environ.get("MATCHPOINT_PROCESS_TREE_ROOT") != "1":
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                for child_pid in reversed(_linux_descendants(pid)):
                    try:
                        os.kill(child_pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        elif isinstance(pid, int) and pid > 0 and os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=TERMINATION_TIMEOUT_SECONDS,
                check=False,
            )
        else:
            process.kill()
        process.wait(timeout=TERMINATION_TIMEOUT_SECONDS)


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
        if timeout_seconds <= 0:
            raise ValueError("MATCHPOINT_SUBPROCESS_TIMEOUT_SECONDS must be positive")

        process_kwargs = {
            "creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        } if os.name == "nt" else {
            "start_new_session": environment.get("MATCHPOINT_PROCESS_TREE_ROOT") != "1",
        }
        process = subprocess.Popen(
            command,
            cwd=PROJECT_DIR,
            env=environment,
            **process_kwargs,
        )
        try:
            return process.wait(timeout=timeout_seconds)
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
