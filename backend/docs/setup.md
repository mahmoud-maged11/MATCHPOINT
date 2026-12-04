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
- `JWT_SECRET_KEY` (at least 32 characters)
- `BACKEND_PORT` (default `8000` or `8080`)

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

All unit and integration tests run against isolated in-memory databases and stubs — they never modify your PostgreSQL Warehouse.
