# WS04-P00: Airflow Runtime Integration and Scoped Acceptance

## Final isolated acceptance • December 11, 2026

The isolated scheduler, API and DAG processor used the verified Airflow image and manual-only DAGs. Only the scheduler had collector egress. The final scheduler-only binding removal preserved the complete run, task and XCom fingerprint, protected container identities, runtime isolation and image provenance.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

The diagnostic image remains deployed unchanged. Scheduler-only egress and current runtime readiness passed; production-image delivery remains pending.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



Date: 2026-12-08

## 1. Objective and scope

Integrate the accepted WS01, WS02 and WS03 implementations
into the persistent MATCHPOINT runtime.

Establish protected Airflow infrastructure, dedicated execution
environments, restricted database identities and verified
runtime provenance.

This phase accepts infrastructure compatibility and connectivity.
Full collection, automatic handoff, scheduling, publication and
serving orchestration remain subsequent acceptance gates.

## 2. Initial state and provenance

- Main baseline:
  47d30ad2ccf1a6164e4e74fb216e58e3c9ecf3dc.
- Branch: feature/ws04-p00-airflow-runtime.
- Implementation commit:
  4df19eddc70fd0a12efab6ac4c5778877bf41551.
- Historical runtime recovered from 83f80be and adapted to
  current accepted contracts.
- Previously accepted workstreams were not reopened.
- Historical acceptance containers were not promoted.
- Existing persistent PostgreSQL and ClickHouse were retained
  after compatibility verification.

## 3. Architecture and runtime

Airflow uses LocalExecutor, a separate metadata PostgreSQL,
API server, DAG processor and scheduler.

The scheduler joins the existing persistent project network.

Execution environments:

- Collectors: /opt/collectors-venv/bin/python.
- dbt: /opt/dbt-venv/bin/python.
- Loader: /opt/loader-venv/bin/python.
- Repository: /opt/matchpoint.
- DAGs: /opt/airflow/dags.

Metadata storage and persistent project volumes were preserved.
The collector pool contains two slots.

Active sources: Wuzzuf, Forasna, EgyIncs, ITIDA, NTI and Devpost.
EgyIncs contains two collection units, giving seven units total.

Bayt and UN Volunteers remain excluded from active collection.
AMIDEAST remains inactive. Historical data is retained.

Operational contract: matchpoint-operational-v2.
Data contract: 3.0.0.
Content hash version: 1.
Surrogate key version: 2.

## 4. PostgreSQL backup and upgrade rehearsal

PostgreSQL 16.16 was compared with the accepted WS02 contract.

A custom-format backup was created and successfully restored
in a network-isolated rehearsal environment.

Backup size: 266707515 bytes.

Backup SHA-256:
5FB97D5171C04A276A12F40E9A78619D7379F21786613CAE9BBF8A791FEB6D47.

Separate schema and sanitized role metadata backups were retained.
Role passwords were deliberately excluded.

The restored warehouse was compared with a fresh reference
containing accepted migrations 001 through 010.

Verified contract evidence:

- 96 Bronze columns.
- 23 indexes.
- 82 constraints.
- 64 CHECK expressions with zero historical violations.
- 18 primary, foreign and unique constraints.

Historical migration numbering differed from the accepted
registry. The grant opportunity-type constraint was missing.

The accepted migration implementation resolved the mismatch.
Equivalent array-cast representations were normalized during
constraint comparison.

The isolated rehearsal passed before permanent changes.

## 5. Persistent PostgreSQL upgrade

The permanent upgrade used the accepted warehouse advisory lock,
physical Bronze table locks, transactional rollback rehearsal
and precommit integrity validation.

The legacy registry was preserved.
The accepted registry contains migrations 001 through 010.

Three restricted group roles and dedicated login identities
were provisioned for ingestion, transformation and publication.

Ownership of 49 Silver and Gold relations was aligned with
the accepted transformation role.

Actual authenticated privilege checks passed for all three
warehouse identities.

All six Bronze fingerprints remained unchanged.
Identity parity passed across 25 relation-level comparisons.

Persistent warehouse baseline:

- Source listings: 22202.
- Canonical opportunities: 22164.
- Gold tables: 20.
- Eligible canonical opportunities: 16974.
- Ineligible canonical opportunities: 5190.
- Eligible active opportunities: 6631.

No historical backfill was performed.
Historical identities, checkpoints and records were preserved.

## 6. Actual persistent dbt execution

The accepted dbt implementation executed against the persistent
warehouse using the restricted transformation identity.

Verified dbt Core: 1.12.7.
Verified PostgreSQL adapter: 1.11.0.

Actual results:

- Targeted supported_sources seed upgrade: 1/1.
- Seeds: 6/6.
- Models: 44/44.
- Tests: 508/508.

Invocation identifiers:

- Seed upgrade: 71ee282b-06c4-405a-be99-42bb889cea13.
- Seed: fa640fe8-6e19-4945-8520-8f52479c2157.
- Run: 94d3f984-d03d-44d6-959e-bf2f2e961164.
- Test: 2b6e5518-c757-4184-bc43-0ed0a4ff598b.

Execution artifacts are retained in the external engineering
evidence directory for WS04-P00.

This establishes persistent warehouse compatibility.
It was not an Airflow-orchestrated transformation run.

## 7. Persistent ClickHouse compatibility

ClickHouse 25.8.33.6 was verified against accepted WS03
runtime requirements.

The intended analytical database uses the Atomic engine.

A dedicated publication identity was provisioned with scoped
SELECT, INSERT, CREATE TABLE and DROP TABLE privileges.

Actual authenticated probes verified:

- Target database connectivity.
- Table creation and insertion.
- Atomic EXCHANGE.
- RENAME.
- DROP and cleanup.
- Denial of historical database access.

Historical analytical databases were preserved.
The target database was empty after probe cleanup.

No operational analytical release was published.

## 8. Implementation inventory

Eleven files were introduced or modified:

- airflow/.env.example
- airflow/Dockerfile
- airflow/Dockerfile.dockerignore
- airflow/build_runtime_provenance.py
- airflow/docker-compose.yml
- airflow/dags/.airflowignore
- airflow/dags/ingestion_sources.py
- airflow/dags/downstream_orchestration.py
- airflow/dags/matchpoint_downstream.py
- airflow/dags/matchpoint_ingestion/pool.py
- airflow/tests/test_runtime_security.py

Dedicated execution environments separate collector, dbt
and loader dependencies.

Production subprocess environments use explicit allowlists.

Production publication requires dedicated PostgreSQL and
ClickHouse settings. Legacy credential fallback is rejected.

The downstream orchestration connection uses transformation
credentials rather than publication credentials.

The dbt subprocess timeout and JIT configuration are preserved.

Upstream collection and handoff generation verify runtime
provenance. Packaged production execution requires a valid
source manifest without fallback to local Git.

## 9. Runtime provenance and image protection

The final image was built from a Git archive of the exact
implementation commit.

Image tag:
matchpoint-airflow:ws04-p00-4df19eddc70f

Image identity:
sha256:1fe97bb6dd4cd61cde30aa9e00fcbcdf2dc502f97b8a7d8c6671eb51352ae3c9

The OCI revision label matches the implementation commit.

The packaged manifest records SHA-256 source fingerprints.
Runtime inventory and file digests are verified.

Application source and DAG files are read-only to the
non-root execution identity.

Designated dbt runtime output directories remain writable.

Private environment files and Git metadata were excluded
from the build context.

Base image: apache/airflow:3.3.2-python3.12.

## 10. Problems, causes and resolutions

### Historical warehouse contract mismatch

Cause: historical migration numbering and the missing grant
constraint differed from the accepted warehouse contract.

Resolution: isolated restore rehearsal, contract comparison,
accepted migration reconciliation and protected upgrade.

### Runtime identity separation

Cause: historical configuration did not provide the required
separation between ingestion, transformation and publication.

Resolution: dedicated restricted identities and explicit
subprocess credential allowlists.

### Runtime packaging

Cause: recovered Airflow packaging lacked required current
downstream assets and dependencies.

Resolution: package accepted dbt, loader, database contracts,
DAGs and process-tree dependencies.

### Runtime provenance

Cause: Git-only verification could not establish source
integrity inside an image without Git metadata.

Resolution: immutable source packaging and mandatory
manifest verification for packaged execution.

### API authentication configuration

Cause: SimpleAuthManager configuration did not match the
installed parser's username:role representation.

Resolution: correct the representation without disabling
authentication.

### Rejected approaches

- Promoting historical acceptance containers.
- Creating a parallel permanent warehouse.
- Copying acceptance fixture data into persistent storage.
- Disabling provenance or publication guards.
- Performing an unnecessary historical backfill.
- Treating container health as complete pipeline acceptance.

## 11. Final regression and runtime acceptance

Source-level regression:

- Existing Airflow regression: 113/113 passed.
- Runtime security regression: 27/27 passed.
- Combined result: 140/140 passed.

Final image acceptance: 19/19 passed.

Image checks covered source integrity, non-root execution,
read-only source, writable dbt output directories,
dependency imports, Chromium execution and DAG parsing.

DAG inventory:

- ingestion_sources: eight tasks.
- matchpoint_downstream: four tasks.
- Import errors: zero.

Permanent deployment:

- API server, DAG processor and scheduler: 3/3 healthy.
- Exact image identity: 3/3.
- Metadata container preserved.
- Both DAGs remain paused.

Actual scheduler integration: 9/9 passed.

Scheduler checks:

- Runtime provenance.
- Production environment identity.
- dbt credential isolation.
- Loader credential isolation.
- Distinct PostgreSQL identities.
- Ingestion PostgreSQL connectivity.
- Transformation PostgreSQL connectivity.
- Loader PostgreSQL connectivity.
- ClickHouse publication connectivity.

Temporary runtime probe files were removed.

## 12. Reproducibility

Archive the implementation revision:

    git archive --format=tar --output=runtime.tar 4df19eddc70fd0a12efab6ac4c5778877bf41551

Extract into a new runtime-source directory.

Build from the extracted archive:

    docker build --build-arg MATCHPOINT_BUILD_GIT_SHA=4df19eddc70fd0a12efab6ac4c5778877bf41551 -f runtime-source/airflow/Dockerfile -t matchpoint-airflow:ws04-p00-4df19eddc70f runtime-source

Run the regression from the repository root with the repository
and airflow/dags included in PYTHONPATH:

    python -m pytest airflow/tests -q

Observed combined regression result: 140 passed, zero failures.

Configure the ignored private Airflow environment using
the example template and provisioned restricted identities.

Validate Compose:

    docker compose --env-file airflow/.env -f airflow/docker-compose.yml -p airflow config --quiet

Confirm no active DAG runs before recreating execution services.
Preserve metadata and persistent project volumes.

The recorded image identity establishes actual build provenance.
Byte-identical future dependency resolution is not certified.

## 13. Security and data integrity

- No private credential values were printed or committed.
- Secret-bearing example fields are empty.
- Private environment configuration remains ignored.
- Historical records, identities and checkpoints were preserved.
- Existing publication guards were retained.
- Restricted database access was verified.
- Packaged runtime integrity verification is mandatory.
- No full collection or operational release was triggered.

The scheduler holds configured runtime credentials.
Subprocess allowlists reduce credential propagation but are
not independent operating-system trust boundaries.

## 14. Remaining limitations and handoff

- Full collection coverage remains unverified.
- Operational collection limits require resolution.
- Automatic upstream-to-downstream handoff remains pending.
- Daily scheduled execution remains pending.
- Airflow-orchestrated dbt and protected publication are pending.
- Production serving-view lifecycle remains pending.
- Integrated live pipeline acceptance remains pending.
- Full transitive dependency reproducibility is not certified.
- Exact consolidated roadmap titles and total require verification.

Scoped infrastructure acceptance does not establish completion
of WS04, WS05 or the complete MATCHPOINT pipeline.

Backend, Frontend, Power BI and Azure are outside the immediate
runtime acceptance scope.

## 15. Section 21 acceptance status

| Criterion | Status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_140_OF_140 |
| INTEGRATION_TEST_STATUS | PASSED_SCOPED |
| RUNTIME_VALIDATION_STATUS | PASSED_FINAL_IMAGE |
| LIVE_EXECUTION_STATUS | PASSED_PERSISTENT_RUNTIME_SCOPED |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | PENDING_PUSH_PR |

Live evidence includes actual persistent dbt execution,
database privilege probes, permanent Airflow deployment
and authenticated scheduler connections.

No complete live DAG execution is certified.

## 16. Git delivery

Implementation commit:
4df19eddc70fd0a12efab6ac4c5778877bf41551.

Documentation commit, remote push, compatibility review,
pull request merge and post-merge verification remain pending.

## Integrated Acceptance Update - 2026-12-09

### PR #45 runtime acceptance continuation

Reused the prior 212-test result and existing packaged-image provenance
verification; no successful tests were repeated. The documented ignored
Scheduler environment file is absent, and the running Scheduler has no
downstream warehouse/backend targets. No run was initiated. PR #45 is open;
GitHub integration update was rejected with HTTP 403, so PR metadata could not
be changed. Runtime execution and operational acceptance remain not accepted.

### December 9 final integration checkpoint

The local integration candidate at `6465fa5e400a73b8ee587ad2a8911687000abbd7`
is based on cached `origin/main` commit `0c793192283588ba92ce7290619f1b206d14dd8f`.
The direct local ancestry check and final `origin/main` fetch passed; the
fetched main remained the candidate's common ancestor. GitHub push and PR
operations remain pending.

Existing Airflow acceptance services passed read-only startup checks: zero DAG
import errors; `ingestion_sources` and `matchpoint_downstream` are paused; no
run was started. The scheduler is running the previously accepted packaged
image, not this source candidate. No rebuild or service restart was performed.
The scheduler had no downstream host, database, or backend target variables.
The scheduler was temporarily attached to the isolated downstream acceptance
network; the DAG processor was not attached. Remove that attachment after the
acceptance session.

Docker source-mounted regression on `matchpoint-airflow:final-test-v3` passed
212 focused Airflow orchestration, security, operational-contract,
provenance-fixture, and loader tests. The existing packaged image manifest
verified successfully, but that image predates the local candidate and does
not certify candidate image provenance.

Full runtime acceptance is not claimed. The downstream environment requires
approved scoped credentials to be provisioned through the acceptance
provisioner. No values were copied from Docker metadata or guessed. Fresh
collection was not triggered. Serving cutover now fails closed because current
Power BI integration does not pin one release across independent queries.

| Criterion | Current status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED_SCOPED |
| UNIT_TEST_STATUS | PASSED_SCOPED |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PASSED_EXISTING_STARTUP_ONLY |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

### Disposable runtime checkpoint, 2026-12-10

The disposable Scheduler, API and metadata database reached healthy status. The DAG processor registered `matchpoint_downstream` with zero import errors. Both Docker networks were internal. Runtime validation passed for isolated startup and target identity. Live execution and operational acceptance remain pending.

### Candidate runtime integration

Airflow 3.3.2 with Python 3.12 separates collector, dbt and
ClickHouse loader execution environments.

The exact candidate image was built from a Git archive of
the implementation revision. Packaged provenance, DAG import,
trigger contract, security gate, migration gate and bootstrap
verification passed.

Image: matchpoint-airflow:handoff-8e55a3502acc.

Both DAGs imported successfully: ingestion_sources and
matchpoint_downstream. Task counts were 10 and 4.

The previous deployed scheduler remains stopped.
The new candidate has not replaced the permanent deployment.

### Remaining acceptance

Final deployment, actual scheduler execution and integrated
runtime verification remain pending. Historical scoped
infrastructure acceptance is retained without certifying
the new candidate as permanently deployed.

### Shared provenance and governance

- Integrated main baseline: 33080fcc83391405c57ba3c64b92bda011f0aaf2.
- Candidate implementation: 8e55a3502acc48dd2de2ffdd81b2a500173d911e.
- Candidate branch: fix/airflow-operational-handoff.
- Historical protected executor: ef6a66b, recovered from 3d9e35f.
- Security foundations: 6d1e73c and 20c6446.
- Active scope: six sources, seven collection units.
- Final integration candidate source policy: five active sources and six collection units; Forasna is historical-only.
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
