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

## Isolated runtime preparation evidence

Coverage commit: bcefb4495c7221409a5a4ebe4b79ecd3b4cda2f1.
Airflow image: matchpoint-airflow:coverage-v4-bcefb4495c72.
Backend compiled successfully into matchpoint-backend:coverage-v4-bcefb4495c72.
Compilation used NuGet package restore after the offline restore failed; no
collection source was contacted. The separate backend predicate commit remains
6ed1bf5bd713cb8d0019608c386f4e8363c85d35.

Scoped security review covered 19 files with automated credential/output-pattern
checks and manual review of SQL definer/search-path/grants and unchanged record
eligibility paths. No findings; this is not full SAST.

Migration 014 applied only to the guarded isolated warehouse. Three invalid
SQL evidence cases were rejected. Fingerprints of every Bronze table were
unchanged across the migration. No historical status or timestamp was modified.
Runtime Bronze baseline is 13,500 listings and 15 collection runs.

Both Compose diff checks passed before recreation. Only the three Airflow
services and compiled isolated backend were replaced. All four database container
identities, networks, mount sources/destinations/permissions and port bindings
matched the saved eight-container baseline. Airflow provenance, healthy services,
manual-only scheduling and zero active runs passed.

A dedicated isolated ClickHouse SELECT-only account was provisioned with readonly=1.
Its credential file was secured before writing and is retained privately for safe
resume. Existing accounts were not altered. Actual deployed backend connectivity
was confirmed through query metadata under that account after enabling the existing
ClickHouse:Enabled configuration switch. Analytical/publication fingerprints were
unchanged. The isolated analytical database has zero tables before first publication;
its endpoint currently returns HTTP 500 for the missing release. This is not accepted
endpoint behavior after publication: the downstream DAG must verify successful,
release-pinned analytical endpoint responses after the full user-run pipeline.
No operational acceptance, source freshness or live execution is claimed here.
