# MATCHPOINT Backend — Local & Docker Setup Guide

## Prerequisites

- .NET 10 SDK or Docker Desktop
- Existing PostgreSQL 16 service
- `dotnet-ef` when applying migrations locally

## Configuration

Copy `.env.example` to `.env` and provide PostgreSQL and JWT values through the environment. Never commit a credential-bearing file. Backend variables include `BACKEND_APPLICATION_DB`, `BACKEND_APPLICATION_USER`, `BACKEND_APPLICATION_PASSWORD`, `BACKEND_WAREHOUSE_USER`, `BACKEND_WAREHOUSE_PASSWORD`, the `ConnectionStrings__*` variables, and the `Jwt__*` variables.

The application and warehouse credentials are separate least-privilege PostgreSQL roles. The application role writes only to `app`; the warehouse role reads the required Silver/Gold tables. The original `matchpoint` warehouse is not an application migration target.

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

Apply EF Core migrations only to an isolated application database:

```powershell
dotnet ef database update --project src/MatchPoint.Infrastructure --startup-project src/MatchPoint.Api
```

## Tests

```powershell
cd backend
dotnet test MatchPoint.slnx
powershell -ExecutionPolicy Bypass -File tests/api_acceptance/Invoke-ApiAcceptance.ps1
```

The API acceptance runner requires an isolated acceptance database and roles. It verifies real Gold data and does not authorize mutation of the warehouse. The verified isolated run produced 44/44 passes. See [the acceptance report](acceptance-test-report.md).
