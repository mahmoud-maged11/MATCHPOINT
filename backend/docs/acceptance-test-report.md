# Backend Acceptance Test Report

Executed on 30 November 2026 against the ASP.NET Core 10 container `matchpoint_backend_acceptance`, backed by PostgreSQL 16 databases `matchpoint_app_acceptance` (OLTP) and `matchpoint_backend_acceptance` (warehouse).

| Check | Result |
|---|---|
| Container working directory | `/app` |
| Container command | `dotnet MatchPoint.Api.dll` |
| Application database | `matchpoint_app_acceptance`, runtime role separate from migration role |
| Warehouse database | `matchpoint_backend_acceptance`, read-only warehouse role |
| `GET /health` | HTTP 200, `healthy` |
| `GET /health/data-freshness` | HTTP 200 |
| API acceptance runner | 44/44 passed |
| Gold opportunity rows observed through acceptance role | 22,164 |
| Original `matchpoint` database | Not used as an API target; preserved |
| Database isolation regression | PASS: application-to-warehouse, warehouse-to-application, and both-role access to original warehouse denied |

The runner creates a synthetic user and exercises authentication, protected-route denial, profile and skill operations, taxonomy, warehouse-backed opportunities, filters, sources, matching, skill gap, recommendations, saved-opportunity lifecycle, insights, data pulse, refresh, logout, refresh-token revocation, and concurrent refresh rotation (exactly one success and one unauthorized result). Tokens, passwords, and email values are not written to the report.

Machine-readable evidence is written to the ignored local file `.runtime/api-acceptance-report.json`.

Airflow, ClickHouse publication, Power BI, React integration, persistent Python ingestion, and production deployment remain pending final integration by their owners. Application and warehouse backup/restore procedures are separate responsibilities.
