# MATCHPOINT Backend MVP (.NET 10)

ASP.NET Core 10 Web API exposing the MATCHPOINT Data Warehouse (PostgreSQL Gold layer) and managing user accounts, career profiles, saved opportunities, explainable recommendations, market insights, and pipeline freshness.

## Architecture

- **`MatchPoint.Domain`** — Entities, Data Contract v3.0.0 enums, domain exceptions.
- **`MatchPoint.Application`** — DTOs, repository/service interfaces, FluentValidation validators, deterministic `MatchScoringEngine`.
- **`MatchPoint.Infrastructure`** —
  - **PostgreSQL (`ApplicationDbContext`, EF Core 10):** application tables in the `app` schema (ASP.NET Core Identity), profiles, preferences, skills, saved opportunities, and refresh tokens.
  - **PostgreSQL (`Npgsql` + `Dapper`, strictly read-only):** `WarehouseOpportunityRepository`, `WarehouseTaxonomyRepository`, `PostgresInsightsRepository`, `PostgresDataPulseRepository`, `WarehouseHealthService` over the approved Silver/Gold warehouse tables.
- **`MatchPoint.Api`** — REST controllers (`/api/v1/*`), JWT Bearer auth, fixed-window rate limiting, centralized exception middleware, Swagger/OpenAPI, health checks.
- **`tests/`** — `MatchPoint.UnitTests` and `MatchPoint.IntegrationTests` (xUnit + `WebApplicationFactory`).

## Quick Links

- [Setup & Docker Guide](docs/setup.md)
- [Frontend API Contract](docs/api-contract.md)
- [HTTP Test Collection](requests.http)
