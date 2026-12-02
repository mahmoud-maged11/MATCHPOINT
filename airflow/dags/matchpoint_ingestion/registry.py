"""Source registry: one place that says how each source is collected.

Values come from config/loading_strategies.json (recurring mode, strategy, interval) and from the
collector CLI (endpoints). Timeouts are ESTIMATES (listing count x 2s request delay x safety factor),
not measurements; revisit after the first full acceptance run.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

# Handoff contract values (declared by the downstream owners; they are NOT read back from the database).
HANDOFF_SCHEMA_VERSION = 1
CONTRACT_VERSION = "3.0.0"
HASH_VERSION = 1
SOURCE_DAG_ID = "ingestion_sources"
DOWNSTREAM_DAG_ID = "matchpoint_downstream"  # agreed name; nothing in this workstream triggers it yet

POOL = "mp_collectors"
POOL_SLOTS = 2
BOUNDED_TIMEOUT_MINUTES = 20


@dataclass(frozen=True)
class Source:
    id: str
    mode: str                      # value for --mode
    recurring_strategy: str        # "full" or "incremental" (loading_strategies.json)
    interval_hours: int            # proposed cadence; the DAG is NOT scheduled yet
    full_timeout_minutes: int      # estimate for an unbounded run
    endpoints: Tuple[str, ...] = ()  # separate tasks per endpoint (egyincs only)

    def units(self):
        if self.endpoints:
            return [Unit(self, ep) for ep in self.endpoints]
        return [Unit(self, None)]


@dataclass(frozen=True)
class Unit:
    source: Source
    endpoint: Optional[str]

    @property
    def key(self) -> str:
        return self.source.id if self.endpoint is None else f"{self.source.id}.{self.endpoint}"

    @property
    def task_id(self) -> str:
        """Task id inside the source's TaskGroup (the group prefix is added by Airflow)."""
        return "collect" if self.endpoint is None else self.endpoint

    @property
    def full_task_id(self) -> str:
        return f"{self.source.id}.{self.task_id}"


SOURCES = {
    s.id: s
    for s in (
        Source("egyincs", "api", "incremental", 6, 480, endpoints=("jobs", "lp_course")),
        Source("wuzzuf", "api", "full", 24, 360),
        Source("devpost", "api", "full", 24, 120),
        Source("un_volunteers", "api", "full", 24, 120),
        Source("forasna", "live", "full", 24, 240),
        Source("bayt", "live", "full", 24, 480),
        Source("itida", "live", "full", 24, 120),
        Source("nti", "live", "full", 24, 120),
    )
}


def all_units():
    return [u for s in SOURCES.values() for u in s.units()]


# Default minimum age before a 'running' run is even considered an orphan: longest full-load timeout + 2 hours.
# Liveness is decided by the per-run recovery lock, not by age; the age only keeps routine cleanup away from runs
# that could legitimately still be collecting.
DEFAULT_ABANDON_AGE_MINUTES = max(s.full_timeout_minutes for s in SOURCES.values()) + 120
