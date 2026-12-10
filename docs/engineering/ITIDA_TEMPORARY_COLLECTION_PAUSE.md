# Temporary ITIDA collection pause ? operational v4

Approved active coverage: Wuzzuf, EgyIncs Jobs, EgyIncs Courses, NTI, Devpost.
Operational contract matchpoint-operational-v4 requires exactly five unique,
completed, fresh (72-hour SQL ceiling), compatible and finalized Bronze runs.
Migration 014 adds verify_operational_runs_v4; earlier verifiers remain intact.
No historical run is promoted or edited. The source configuration disables ITIDA
live requests; its CLI/storage identity is retained for historical compatibility.

ITIDA remains is_current_opportunity_eligible=true and is_analytics_eligible=true,
with is_active_collection=false and zero active collection units. Record-level
quality, lifecycle, deduplication, original timestamps and provenance remain intact.
The authority seed, canonical models and serving source dimension retain ITIDA.
The new pointer reports operational v4 and five required active units; it does not
claim ITIDA was freshly collected. The serving check requires retained ITIDA rows.

Backend correction is separate commit 6ed1bf5: analytical source insights use
is_analytics_eligible; collection-health/freshness endpoints remain active-only.
It matches refreshed origin/main at edit time. Older backend worktrees contain
older divergent implementations and must not overwrite this one-predicate patch.
Three direct policy tests passed. Compilation and authenticated endpoint checks
remain required in integrated runtime acceptance; static tests do not establish
full backend compatibility. API schemas/authentication/authorization are unchanged.

Focused coverage tests: 168 passed initially; two remaining six-unit expectations
were corrected, including explicit disabled-ITIDA and retained-identity assertions.
Both affected tests then passed. No source requests were made in test execution.

Reactivate only after the pagination transport problem is resolved and a complete
ITIDA run is independently accepted. Reactivation requires a new versioned live
coverage contract, registry/config/seeds/SQL verifier/publication alignment and
regression validation. Never relabel historic partial runs as completed or fresh.
Power BI application work is excluded. Final operational acceptance remains pending.
