# MATCHPOINT

*Your Next Opportunity Starts Here.*

## Project Overview

For the accepted collection-to-serving topology, startup dependencies, storage and consumer integration requirements, see the [Docker runtime guide](docs/engineering/DOCKER_RUNTIME_GUIDE.md).

MATCHPOINT is an opportunity discovery and recommendation
platform for students, graduates and job seekers in Egypt.

Project objectives include opportunity discovery, personalized
recommendations, skill-gap analysis, saved opportunities,
application tracking and market insights.

## Current Acceptance Checkpoint

Date: 2026-12-08.

| Workstream | Status |
|---|---|
| Data Collection | 5/5 phases accepted within documented scope |
| PostgreSQL and dbt | 4/4 phases accepted within documented scope |
| ClickHouse | Current publication acceptance pending |
| Airflow | Integrated runtime acceptance pending |
| Backend and frontend | Integrated acceptance pending |
| Power BI and cloud | Final acceptance pending |

## Active Collection Scope

| Source | Collection unit |
|---|---|
| Wuzzuf | Jobs |
| Forasna | Jobs |
| Egyincs | Jobs |
| Egyincs | Courses |
| ITIDA | Programs and events |
| NTI | Training |
| Devpost | Hackathons |

Six active sources and seven collection units.

Bayt and UN Volunteers are excluded from active collection
and current opportunity eligibility. Historical records remain
supported.

## Architecture

    Active sources
        -> Python collectors and validation
        -> PostgreSQL Bronze
        -> dbt Silver
        -> dbt Gold
            -> ASP.NET Core API -> React
            -> ClickHouse analytical releases
                -> Analytics consumers / Power BI

Airflow coordinates collection, transformation and publication
quality gates. Current integrated execution remains pending.

## Technology Stack

| Component | Technology |
|---|---|
| Collection | Python, Requests, Beautiful Soup, Pydantic |
| Warehouse | PostgreSQL 16 |
| Transformation | SQL, dbt |
| Orchestration | Apache Airflow |
| Analytical serving | ClickHouse 25.8 configuration |
| Backend | ASP.NET Core |
| Frontend | React, Vite |
| Visualization | Power BI |
| Infrastructure | Docker, Git, GitHub |

## Verified Warehouse Baseline

- Data contract 3.0.0; content hash version 1.
- Ten version-tracked database migrations.
- Six Bronze tables.
- Six dbt seeds and 44 models.
- Twenty Gold tables.
- 508 dbt tests passed at WS02-P02.
- WS02-P03 verified Gold idempotency and historical eligibility.
- Surrogate key version 2.

Production-scale collection, downstream identity continuity
and fresh-clone end-to-end execution remain unverified.

## Getting Started

Prerequisites: Git, Docker Compose and Python 3.12.

    git clone https://github.com/mahmoud-maged11/MATCHPOINT.git
    cd MATCHPOINT

Create local environment configuration:

    Copy-Item .env.example .env

Configure credentials securely before starting services.

    docker compose config --quiet
    docker compose up -d
    docker compose ps

Use an isolated development environment. Do not expose
database credentials or commit environment files.

The version-tracked warehouse bootstrap handles database
initialization. Do not manually replay migrations against
an initialized database.

Complete fresh-clone execution remains an acceptance gate.

## Collector Development

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r scrapers/requirements.txt
    .\.venv\Scripts\python.exe -m scrapers.main --help

Persistent execution requires an authorized database target,
explicit run identity and applicable runtime configuration.

Never execute acceptance fixtures against production databases.

## Documentation

- [Acceptance ledger](docs/engineering/PHASE_ACCEPTANCE_LEDGER.md)
- [Compatibility matrix](docs/engineering/COMPATIBILITY_MATRIX.md)
- [Known issues](docs/engineering/KNOWN_ISSUES_INDEX.md)
- [Acceptance policy](docs/engineering/SECTION_21_LIVE_ACCEPTANCE_POLICY.md)
- [Data contract](docs/data_contract.md)
- [Architecture decisions](docs/architecture_decisions.md)
- [dbt execution interface](dbt/docs/dbt_execution_interface.md)
- [Downstream handoff](dbt/docs/handoff_andrew_airflow_clickhouse.md)

## Team Responsibilities

| Member | Responsibility |
|---|---|
| Mahmoud | Collection, ingestion and backend |
| Momen | Warehouse, dbt and data quality |
| Andrew | Airflow and ClickHouse |
| Ramadan | Analytics and Power BI |
| Abdel Rahman | React frontend |

## Development and Delivery

Implement and validate phase-scoped changes, perform security
review, update engineering documentation, commit, push and
merge through reviewed pull requests. Verify main after merge.

Respect source access policies, rate limits and privacy.
Do not infer closure from absence in a bounded collection run.

Historical documentation is retained in Git at commit
2da564892825e214bf1ac8c0106efd9e9ce26cfd.
