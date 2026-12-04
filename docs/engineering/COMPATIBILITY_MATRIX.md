# Compatibility Matrix

As of 2026-12-04. Runtime facts are labeled separately from pinned declarations.

| Component/tool | Declared or image version | Verified runtime evidence | Environment | Status |
|---|---|---|---|---|
| Airflow | Image `apache/airflow:3.3.2-python3.12` | Airflow 3.3.2, Python 3.12.14; isolated scheduler parsed the production DAG | Airflow container | Verified |
| Collector | Requirements pin Python packages; intended Python 3.12 | Python 3.12.14, pytest 9.2.0; dedicated `/opt/collectors-venv`; focused coverage and seven-source completeness set: 230 passed, 0 failed | Collector venv in `matchpoint-phase2-airflow:runtime-v3` | Runtime verified |
| dbt Core / adapter | 1.12.7 / 1.11.0 | No current runtime version recheck | Dedicated dbt venv | Declared, runtime unverified |
| ClickHouse Loader | clickhouse-connect 0.15.1 | Python 3.12.14, `matchpoint-phase2-airflow:runtime-v3`, `/opt/loader-venv`; 57 unittest cases passed from current read-only mounted source | Loader venv | Runtime verified; client version pin declared |
| Collector test suite | pytest pin in `scrapers/requirements.txt` | Python 3.12.14, pytest 9.2.0, `/opt/collectors-venv`; four focused files: 103 passed, 16 skipped offline | Collector venv | Verified |
| PostgreSQL | Compose service image PostgreSQL 16; runtime version not rechecked here | Existing isolated service and Collector connection used | Database service | Declared |
| ClickHouse | Existing isolated service; exact image version not rechecked | Previously verified active release and 20-table parity evidence | Database service | Historical acceptance evidence |
| .NET / ASP.NET Core | Target `net10.0`; package versions in project files | Runtime version not rechecked here | Backend container | Declared |
| PowerShell | Host shell | PowerShell 5.1.26100.9818; explicit argument arrays used for Docker | Windows host | Verified |
| Git | Repository worktree | Branch `delivery/phase2`, checkpoint `83f80be` | Windows host | Verified |
| Docker | Existing image `matchpoint-phase2-airflow:runtime-v3` | Docker CLI 29.8.0; disposable offline Collector test container with current read-only source mounts | Host/container platform | Verified |
| Frontend tooling | No package manifest found in current checkout | Not verified | Host | Unverified/not identified |

Do not infer compatibility from declared pins alone. Update runtime evidence after a relevant, authorized check.
