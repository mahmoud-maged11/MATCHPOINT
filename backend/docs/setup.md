# MATCHPOINT Backend — Local & Docker Setup Guide

## 1. Prerequisites

- [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0) (`10.0.x`)
- Docker & Docker Compose
- `dotnet-ef` CLI (`dotnet tool install --global dotnet-ef`)

## 2. Environment Configuration

Copy the root `.env.example` to `.env` in `MATCHPOINT-main/` and set your local passwords and JWT secret:

```bash
cp .env.example .env
```

Required variables:
- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- `SQLSERVER_PORT`, `SQLSERVER_DB`, `SQLSERVER_SA_PASSWORD`
- `JWT_SECRET_KEY` (at least 32 UTF-8 bytes; supply through the process environment or a secret manager, never commit it)
- `BACKEND_PORT` (default `8000` or `8080`)

For local `dotnet run`, configure `ConnectionStrings__ApplicationDatabase`,
`ConnectionStrings__WarehouseDatabase`, and `Jwt__SecretKey` in the process
environment or .NET user secrets. Development settings intentionally contain no
database credentials or JWT signing key. The API fails at startup when the JWT
key is absent/too short or token lifetimes, issuer, or audience are invalid.

## 3. Running with Docker Compose

From `MATCHPOINT-main/`:

```bash
docker compose up -d postgres sqlserver
```

Restore your PostgreSQL Data Warehouse backup into the `postgres` container, then apply EF Core migrations to SQL Server:

```bash
cd backend
dotnet ef database update --project src/MatchPoint.Infrastructure --startup-project src/MatchPoint.Api
```

Start the Backend API container:

```bash
cd ..
docker compose up -d --build backend
```

Swagger UI will be available at `http://localhost:<BACKEND_PORT>/swagger`.

## 4. Running Locally (dotnet run)

```bash
cd backend
dotnet run --project src/MatchPoint.Api
```

## 5. Running Tests

```bash
cd backend
dotnet test MatchPoint.slnx
```

The default unit and integration test suite uses isolated EF Core InMemory databases and read-only warehouse stubs. It does not verify SQL Server provider behavior or migrations. To run SQL Server integration acceptance, use a dedicated, disposable SQL Server test instance and the guarded procedure in `tests/acceptance/Invoke-WS06P00-SqlServerAcceptance.ps1`. Never target `MatchPointApp` or another permanent database.
