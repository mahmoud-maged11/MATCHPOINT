"""Idempotent Airflow pool provisioning for MATCHPOINT collectors."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Mapping


POOL_NAME = "mp_collectors"
POOL_SLOTS_ENV = "MATCHPOINT_COLLECTOR_POOL_SLOTS"
DEFAULT_POOL_SLOTS = 2
MAX_POOL_SLOTS = 16
POOL_DESCRIPTION = "MATCHPOINT source collector concurrency limit"

# Only Airflow process configuration required by the CLI is forwarded. In particular,
# scheduler/warehouse variables are not inherited by this administrative child.
_AIRFLOW_ENV = frozenset({
    "AIRFLOW_HOME",
    "AIRFLOW_CONFIG",
    "AIRFLOW__CORE__EXECUTOR",
    "AIRFLOW__DATABASE__SQL_ALCHEMY_CONN",
    "AIRFLOW__CORE__FERNET_KEY",
    "PATH",
    "HOME",
    "LANG",
    "LC_ALL",
    "TZ",
})


def parse_pool_slots(value: object) -> int:
    if value is None or not str(value).strip():
        raise ValueError("collector pool capacity is missing")
    try:
        slots = int(str(value).strip(), 10)
    except (TypeError, ValueError) as exc:
        raise ValueError("collector pool capacity is invalid") from exc
    if not 1 <= slots <= MAX_POOL_SLOTS:
        raise ValueError("collector pool capacity is outside the supported range")
    return slots


def build_pool_command(slots: int) -> list[str]:
    return ["airflow", "pools", "set", POOL_NAME, str(parse_pool_slots(slots)), POOL_DESCRIPTION]


def build_airflow_environment(values: Mapping[str, str] | None = None) -> dict[str, str]:
    source = os.environ if values is None else values
    return {name: str(source[name]) for name in sorted(_AIRFLOW_ENV) if source.get(name) is not None}


def provision_pool(*, values: Mapping[str, str] | None = None, run=subprocess.run) -> int:
    source = os.environ if values is None else values
    slots = parse_pool_slots(source.get(POOL_SLOTS_ENV))
    result = run(
        build_pool_command(slots),
        env=build_airflow_environment(source),
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError("collector pool provisioning failed")
    return slots


def main() -> int:
    try:
        provision_pool()
    except (RuntimeError, ValueError, OSError):
        print("collector pool provisioning failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
