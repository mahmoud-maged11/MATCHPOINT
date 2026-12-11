# Backend Integration Handover Report

## Operational result

The isolated backend served all eleven configured analytical routes against active release `manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded` in ClickHouse database `mp_airflow_v3_4a0fb968caaf`. Airflow verified HTTP 200, the JSON response envelope (success true and a data field) and the matching `X-MatchPoint-ClickHouse-Release` response header for each request. It checked the active pointer before and after consumption. The genuine backend task returned the eleven routes and pipeline completion returned completed. The final downstream DAG had four successful task instances.

| Route under /api/v1 | Parameters exercised | Accepted behavior |
|---|---|---|
| insights/overview | none | Market overview |
| insights/skills | limit=5 | Skill demand |
| insights/organizations | limit=5 | Organization aggregates |
| insights/categories | limit=5 | Category aggregates |
| insights/locations | limit=5 | Location aggregates |
| insights/trends | days=30 | Time-windowed trends |
| insights/work-modes | none | Work-mode breakdown |
| insights/sources | none | Analytics-eligible source history |
| data-pulse | none | Collection and warehouse indicators |
| data-pulse/sources | none | Four active source rows |
| data-pulse/freshness | recent_runs=5 | Recent run and freshness summary |

## Contracts and changes to retain

The backend resolves exactly one published pointer with 20 tables, pins the release in request context, and queries release-qualified immutable tables. The release header establishes consumption by the successful analytical request. SQL Server retains application data. PostgreSQL supplies warehouse connectivity under its scoped role. ClickHouse supplies analytical results through a dedicated read-only account. Preserve service authentication, authorization and public DTOs. The successful analytical route matrix does not certify unrelated application endpoints.

Commit `6ed1bf5` changed the analytical source endpoint to use is_analytics_eligible. Operational monitoring retains is_active_collection. ITIDA remains available historically with 245 listings and no required live unit. Forasna remains analytics eligible with zero listings. All eight registry entries remain. The canonical fact contains 14,143 opportunities and the listing fact contains 14,181 listings. Source attribution, field-level schemas and the complete source distribution are in the [serving catalog](POWER_BI_INTEGRATION_HANDOVER.md).

The previous source-pulse query attempted a session-setting change during a SELECT. ClickHouse returned code 164 under the dedicated account. The fixed query retains the left join, active filter and deterministic argMax ordering. A nullable right-hand projection preserves missing status and actual empty strings. Two focused .NET tests passed. The live account regression exercised an unmatched source, an empty status and a timestamp tie. The API returned four rows with the intended release header. [Source-pulse engineering evidence](BACKEND_INTEGRATION_HANDOVER_SOURCE_PULSE.md)

## Deployment and integration

Accepted backend image `matchpoint-backend:pulse-cb226df8a96d9619` adds only the rebuilt Infrastructure assembly to `matchpoint-backend:coverage-v4-bcefb4495c72`. The image-only Compose diff, environment, mounts, port bindings, network and protected service identities passed. The backend has one private network, no host-published port and no mounted persistent storage. It depends on database services for state.

Configure `ClickHouse__Enabled`, `ClickHouse__Host`, `ClickHouse__Port`, `ClickHouse__Database`, `ClickHouse__Username` and `ClickHouse__Password` through the approved secret/configuration mechanism. Keep the application and warehouse connection settings separate. Preserve the read-only profile and grant scope. Do not add per-query settings that require greater privileges. Build the final release artifact from integrated source and verify the same active release and eleven-route contract before promotion. The accepted isolated overlay alone does not certify a future main-branch build. [Docker runtime guide](DOCKER_RUNTIME_GUIDE.md)

## Evidence boundaries and pending ownership

The publication baseline was explicitly accepted from a current verified Gold snapshot. Its content continuity back to dbt completion remains unproven. Scope excludes browser integration, application auth workflows, Power BI refresh and production deployment. Isolated credentials exposed in earlier diagnostics remain under a deferred rotation decision. Restrict diagnostic access, use fresh production credentials, and schedule coordinated service rotation separately. The two accepted DAG runs and release should be retained as integration evidence. No republish is needed for backend handoff.
