# MATCHPOINT Backend — Local & Docker Setup Guide

## Prerequisites

- .NET 10 SDK or Docker Desktop
- Existing PostgreSQL 16 service
- `dotnet-ef` when applying migrations locally

## Configuration

Copy `.env.example` to `.env` and provide PostgreSQL and JWT values through the environment. Never commit a credential-bearing file. Backend variables include `BACKEND_APPLICATION_DB`, `BACKEND_APPLICATION_USER`, `BACKEND_APPLICATION_PASSWORD`, `BACKEND_WAREHOUSE_USER`, `BACKEND_WAREHOUSE_PASSWORD`, the `ConnectionStrings__*` variables, and the `Jwt__*` variables.

The application and warehouse are independent PostgreSQL databases. `matchpoint_app` is OLTP application storage; `matchpoint` is the existing Bronze/Silver/Gold warehouse. Runtime and migration identities should be separate: the API role writes only to `app`, while the migration role owns schema changes. The warehouse role reads the required Silver/Gold tables and never writes warehouse data. The original `matchpoint` warehouse is not an application migration target.

## Docker

The supported runtime is ASP.NET Core 10. The backend container mounts `backend/publish` at `/app` and starts with `dotnet MatchPoint.Api.dll`. Do not start or modify unrelated SQL Server containers.

```powershell
docker compose up -d postgres
docker compose up -d --build backend
```

Swagger is available at `http://localhost:<BACKEND_PORT>/swagger`. Health endpoints are `/health` and `/health/data-freshness`.

## Local run

```powershell
cd backend
dotnet run --project src/MatchPoint.Api
```

Create the application database independently, then apply EF Core migrations using the migration identity. Never point this command at `matchpoint`:

```powershell
dotnet ef database update --project src/MatchPoint.Infrastructure --startup-project src/MatchPoint.Api
```

Back up and restore the databases separately. Application backups contain only users, profiles, preferences, saved opportunities, and authentication state; warehouse backups contain Bronze/Silver/Gold data and are owned by the warehouse workflow. Do not restore a warehouse backup over the application database or vice versa.

## Tests

```powershell
cd backend
dotnet test MatchPoint.slnx
powershell -ExecutionPolicy Bypass -File tests/api_acceptance/Invoke-ApiAcceptance.ps1
```

The API acceptance runner uses `matchpoint_app_acceptance` for OLTP state and the existing `matchpoint_backend_acceptance` for warehouse reads. The database isolation regression is `tests/api_acceptance/Verify-DatabaseIsolation.ps1`; it verifies runtime privileges, warehouse read-only access, and denied cross-database access. The verified isolated API run produced 44/44 passes. See [the acceptance report](acceptance-test-report.md).
