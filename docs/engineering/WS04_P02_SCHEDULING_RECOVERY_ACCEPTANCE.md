# WS04-P02: Scheduling, Recovery and Upstream Acceptance

## Final isolated acceptance • December 11, 2026

The existing manual ingestion run ended success with all eight task instances successful. Jobs recovery returned genuine XCom through the original task, and Courses completed within the same DAG run. The gate and handoff succeeded with all five units. Prior failed attempts and partial Bronze evidence remain historical. The early Jobs deployment’s three missing baseline artifacts remain unverified.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

New local script validation passed four mocked Docker scenarios: initial trigger exactly once, monitoring restart with zero triggers, failed run with zero triggers, and uncertain checkpoint with zero triggers. Every scenario produced six phase summaries with all eight statuses. These are orchestration unit tests, not live recovery acceptance. Windows PowerShell 5.1 parser validation passed.

Manual-only acceptance scheduling remains enabled; production schedule is unchanged. The user-run script uses a persistent checkpoint and deterministic run identity, resumes monitoring, and never automatically retriggers failures. Actual recovery scenarios remain pending.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



### Objective and architecture

Integrate deterministic upstream-to-downstream triggering,
recovery protection and operational readiness validation.

### Implementation

The upstream DAG verifies persisted collection evidence
before preparing the downstream handoff.

Operational publication requires:
- Six distinct active collection units across five sources (Wuzzuf,
  EgyIncs Jobs, EgyIncs Courses / lp_course, ITIDA, NTI and Devpost).
- Full collection strategy and completed finalized runs.
- Matching source, scope, contract and hash identities.
- Valid timezone-aware timestamps and freshness within 72 hours.
- No partial or historical-recovery substitution.

The downstream DAG run identifier is derived from the sorted
Bronze run identifiers using SHA-256.

Triggering preserves native configuration objects, disables
run reset and skips duplicate run identifiers.

The historical recovery contract remains separate.

### Validation and limitations

Actual Airflow Task SDK trigger contract checks passed.
Actual isolated Airflow metadata integration verified duplicate
run rejection and distinct run creation.

The packaged DAG import and trigger contract passed.

These checks establish trigger compatibility and deduplication,
not successful execution of the complete scheduled pipeline.

Both DAG schedules remain disabled. Periodic scheduling
requires an explicit operational scheduling decision.
No scheduler was started for the current collection operation.

### Remaining work

Complete all six live collection units, verify automatic
handoff through the actual scheduler, validate recovery and
confirm the downstream terminal result.

### Shared provenance and governance

- Integrated main baseline: 33080fcc83391405c57ba3c64b92bda011f0aaf2.
- Candidate implementation: 8e55a3502acc48dd2de2ffdd81b2a500173d911e.
- Candidate branch: fix/airflow-operational-handoff.
- Historical protected executor: ef6a66b, recovered from 3d9e35f.
- Security foundations: 6d1e73c and 20c6446.
- Active scope: six sources, seven collection units.
- Final integration candidate scope: five active sources and six operational collection units; Forasna remains historical-only.
- Data contract: 3.0.0; content hash version: 1.
- Historical nine-unit recovery contract remains preserved.
- Permanent data, historical checkpoints and releases were not
  modified during the current isolated acceptance operation.
- Credentials and private configuration must never be documented.
- Final security review, delivery and post-merge verification remain pending.

### Current Section 21 status

| Criterion | Status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_SCOPED (212 combined focused tests) |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PASSED_EXISTING_STARTUP_ONLY |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

### December 9 execution checkpoint

### PR #45 continuation

The approved private Scheduler environment file is absent. No candidate
Scheduler run could be configured or started. Both DAGs remain paused, and no
collection was triggered. Runtime acceptance remains blocked pending the
existing acceptance provisioner restoring the restricted environment.

The running candidate acceptance scheduler was not configured with downstream
warehouse or backend target variables. Both DAGs remain paused, zero import
errors were reported, and no runs were started. The scheduler's current image
does not contain this branch's source revision. Do not infer execution from
the earlier packaged startup evidence. Runtime and operational acceptance
remain pending scoped acceptance credentials and a candidate image.

### Fresh isolated Scheduler provisioning assessment

The supported runtime interface is `airflow/docker-compose.yml` with a
private `--env-file`; `airflow/.env.example` documents the input names. The
file must contain fresh Airflow metadata/authentication secrets (`AF_DB_PASSWORD`,
`AF_FERNET_KEY`, `AF_JWT_SECRET`, `AF_API_SECRET_KEY`,
`AF_SIMPLE_AUTH_MANAGER_USERS`); acceptance-only PostgreSQL targets
(`WAREHOUSE_HOST`, `WAREHOUSE_PORT`, `WAREHOUSE_DB`) and restricted identities
for ingestion, dbt, and loader (`INGEST_*`, `DBT_*`, `LOADER_*`); restricted
ClickHouse target and publication identity (`CH_*`); the rejection and
snapshot keys; `MATCHPOINT_BACKEND_BASE_URL`; acceptance `ENV_ID`, isolated
`WAREHOUSE_NETWORK`, and the candidate `AIRFLOW_IMAGE`/`GIT_SHA`. Compose
rejects unset required inputs. The template's sample identity, auth user, and
network/database defaults point at the production runtime or use unsafe
example values and must not be used for acceptance. The backend URL is now
passed only to the scheduler, where the downstream DAG performs its
release-evidence checks.

History contains an older `airflow/scripts/af.ps1` operator wrapper, but it
requires an already-created environment file and hardcodes a different
acceptance target. It is not a compatible credential provisioner. The new
`tools/acceptance/New-AirflowAcceptanceRuntime.ps1` is the minimal replacement
for this scope: it discovers the unique internally labeled acceptance
network and matching PostgreSQL, ClickHouse and Backend containers without
printing their labels or names; requires matching acceptance operation labels,
loopback-only host port bindings, and database names under `mp_airflow_v3_`; checks
the packaged image revision; generates fresh Airflow-only secrets; and writes
the private Compose file with user-only ACLs. It does not create or alter
database objects. New Airflow DAGs are paused at creation. `-Start` creates a
separate Compose project and metadata volume but never triggers a DAG.

The exact external input still required to run it is the four existing
restricted login passwords (ingestion, dbt, loader, and ClickHouse publisher),
entered through its secure PowerShell prompts. The two isolated database names,
candidate image tag, and its 40-character revision are non-secret parameters.
The helper refuses missing/mismatched target labels or a candidate image whose
revision does not match. Do not reuse any existing credential from container
metadata or production configuration.

Until the four restricted passwords and matching candidate image are available
to the local secure helper, no scheduler-driven downstream run can be started
safely. Existing collection evidence remains subject to the real freshness
and six-unit gate; ingestion DAGs stay paused and collection is not triggered.

### Disposable runtime checkpoint, 2026-12-10

Fresh restricted accounts resolved the credential prerequisite. The downstream DAG registered with zero import errors. The six-unit evidence requirement still blocks a valid Scheduler run, so scheduling and recovery acceptance remain pending.
