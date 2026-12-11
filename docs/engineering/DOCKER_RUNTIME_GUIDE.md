# MATCHPOINT Docker runtime guide

## Verified isolated architecture

The accepted stack runs two manual-only Airflow DAGs using LocalExecutor. Collection executes inside the scheduler using `/opt/collectors-venv/bin/python`. The API server and DAG processor use the Airflow interpreter. The scheduler joins the Airflow internal network, the warehouse internal network and the collector-egress bridge. Each of the other seven containers has one network. Closure inspected all eight and found zero published host ports. A container name on a private network is not a Desktop or cloud gateway address.

| Component | Verified dependencies and state |
|---|---|
| Airflow scheduler, API server, DAG processor | Airflow metadata PostgreSQL. All three share /opt/airflow/logs. Scheduler also mounts /opt/airflow/localappdata, /opt/airflow/locks and /opt/airflow/snapshots. |
| Airflow metadata PostgreSQL | Dedicated data volume at /var/lib/postgresql/data. Stores DAG/task states and XCom. Separate from Bronze/Gold. |
| Warehouse PostgreSQL | Data volume at /var/lib/postgresql/data and repository database assets at /opt/matchpoint/database. Holds Bronze, checkpoints and dbt Gold. Accepted database mp_airflow_v3_1b984359495b. |
| ClickHouse | Data volume at /var/lib/clickhouse. Immutable release tables, active pointer and release-pinned serving views. Accepted database mp_airflow_v3_4a0fb968caaf. |
| SQL Server | Persistent application data at /var/opt/mssql. Required by the backend’s application database configuration. |
| Backend | Stateless container on the warehouse network. Reads published analytics with its dedicated ClickHouse reader. |
| Frontend and Power BI | Integration consumers outside the eight-container acceptance boundary. Browser deployment, gateway reachability and refresh remain unverified. |

## Startup and integration sequence

1. For an isolated deployment, first identify the intended Compose project, database identities, volumes, network boundaries and secret provider. Preserve the existing volume sources and mounts. Do not use a fresh-project bootstrap against accepted volumes. Store configuration fingerprints privately without retaining resolved secrets in logs.
2. Bring up the scoped warehouse PostgreSQL, ClickHouse, SQL Server and separate metadata PostgreSQL with existing storage. Verify health, database identity, migrations, runtime roles and mounts before application startup. Use distinct service accounts for collection, dbt, publication, and backend reads.
3. Resolve the original ordered Compose chain, including its environment files. Compare the resolved model against the approved baseline before applying an override. Use immutable image IDs. The accepted Airflow image is `matchpoint-airflow:publication-recovery-bff9025960d9` with local config ID `sha256:b74708aeacf8f74fea1d1537119046ec800c6229f4f2fcc7d5a7af4e5857dfbe`. The accepted backend image is `matchpoint-backend:pulse-cb226df8a96d9619`. Preserve manual-only scheduling and keep temporary Jobs and publication bindings unset.
4. Start the Airflow API, DAG processor and scheduler against the existing metadata store. Check health, imports, schedules, source-code provenance and internal routing. Start the backend after its three database dependencies are reachable. Container startup alone does not authorize a new DAG run.
5. The ingestion DAG persists the five required units and validates finalized runs, scope, freshness and counters before handoff. The downstream DAG verifies the handoff, protects dbt work under the warehouse lock and publishes validated Gold to ClickHouse. The loader verifies table content and activates a single release. Serving aliases must resolve to that release. Backend acceptance consumes the active release across eleven routes. The accepted operation is complete.
6. A frontend deployment needs an approved route to the API, browser-origin and authentication configuration, and `VITE_API_BASE_URL` set at build time as appropriate. Verify these with the frontend owner. A Power BI gateway needs private connectivity, connector compatibility and an independently authorized reader. The existing isolated network exposes neither service to the public.

## Configuration inventory

| Purpose | Names used by the runtime or Compose |
|---|---|
| Acceptance identity and storage | OPERATION_ID, OPERATION_OWNER, REPO_ROOT, WAREHOUSE_DB, WAREHOUSE_NETWORK, PG_VOLUME_NAME, CH_VOLUME_NAME, SQL_VOLUME_NAME |
| Airflow orchestration | MATCHPOINT_GIT_SHA, MATCHPOINT_INGESTION_MANUAL_ONLY, MATCHPOINT_EXPECTED_DATABASE, MATCHPOINT_BACKEND_BASE_URL |
| dbt and warehouse | POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, DBT_TARGET, DBT_SCHEMA |
| Publication | PG_HOST, PG_PORT, PG_DATABASE, PG_USER, PG_PASSWORD, PG_GOLD_SCHEMA, CH_HOST, CH_PORT, CH_DATABASE, CH_USER, CH_PASSWORD |
| API | ConnectionStrings__ApplicationDatabase, ConnectionStrings__WarehouseDatabase, ClickHouse__Enabled, ClickHouse__Host, ClickHouse__Port, ClickHouse__Database, ClickHouse__Username, ClickHouse__Password |
| Consumer | VITE_API_BASE_URL. Gateway configuration is managed outside this stack. |

The reference definitions are [Airflow Compose](../../airflow/docker-compose.yml) and the locally reviewed acceptance overlay chain. Environment files, database credentials, JWT material, encryption keys and resolved Compose output belong outside Git. Acceptance credentials previously exposed in diagnostics remain restricted pending coordinated rotation. A production deployment requires separate secrets, backup/restore testing, TLS, ingress, observability and scheduling decisions. No production rollout or disaster-recovery exercise was certified here.
