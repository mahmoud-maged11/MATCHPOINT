"""Explicit runtime selection for Airflow child processes."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Mapping


COLLECTORS_PYTHON_ENV = "COLLECTORS_PYTHON"
DEFAULT_COLLECTORS_PYTHON = "/opt/collectors-venv/bin/python"
EXPECTED_PYTHON = (3, 12)


def resolve_collectors_python(values: Mapping[str, str] | None = None) -> str:
    """Return the configured collector executable after structural validation."""

    source = os.environ if values is None else values
    value = source.get(COLLECTORS_PYTHON_ENV, DEFAULT_COLLECTORS_PYTHON)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("collector Python executable configuration is missing")
    normalized = value.strip().replace("\\", "/").rstrip("/")
    leaf = normalized.rsplit("/", 1)[-1]
    is_absolute = normalized.startswith("/") or Path(value.strip()).is_absolute()
    if not is_absolute or leaf not in {"python", "python3", "python.exe"}:
        raise ValueError("collector Python executable configuration is invalid")
    return normalized


def validate_python_version(version_info) -> bool:
    """Check the selected interpreter's reported major/minor version."""

    try:
        return (int(version_info[0]), int(version_info[1])) == EXPECTED_PYTHON
    except (IndexError, TypeError, ValueError):
        return False


def validate_collectors_python(executable: str) -> None:
    """Fail closed unless the executable exists and reports Python 3.12."""

    configured = resolve_collectors_python({COLLECTORS_PYTHON_ENV: executable})
    if not os.path.isfile(configured) or not os.access(configured, os.X_OK):
        raise ValueError("collector Python executable is unavailable")
    try:
        result = subprocess.run(
            [configured, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"],
            env={"PATH": os.environ.get("PATH", ""), "PYTHONNOUSERSITE": "1"},
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("collector Python executable could not be inspected") from exc
    if result.returncode != 0 or result.stdout.strip() != "3.12":
        raise ValueError("collector Python executable is not Python 3.12")
