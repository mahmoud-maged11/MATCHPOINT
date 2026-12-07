# Phase 2 Active Source Scope Reconciliation

## Status

### PR #13 functional integration closure (verified 2026-12-07)

**PR #13 FUNCTIONAL INTEGRATION: MERGED AND POST-MERGE VERIFIED.** The objective was to integrate the approved six active sources and seven collection units, historical recovery separation, Airflow orchestration contracts, dbt Gold operational eligibility, backend consumers, and guarded ClickHouse publication into MAIN without merging PR #5 wholesale. PR #13 head `86b41196d09cd2748bb3951800401179efce8de8` merged as `fbad9d14468d36a99113c95bd69ff8920f616a44`. Fetched `origin/main` equals that merge commit; its parents are the previous MAIN `6b326b40e2e00eabae9cea3f96bf43ec827f1861` and the PR head. The PR head is reachable from MAIN. All 49 PR paths, including the focused backend deadline test and this acceptance record, are present in MAIN, and the PR-head tree matches the merge tree. No conflict markers were found in those paths. PR #5 remains open and unmerged at `389364ad596f08328daa3fd8cea7062085d5c550`.

Accepted validation: Infrastructure Release build exit 0; backend TRX 40 executed, 40 passed, 0 failed, 0 skipped; NULL, ordinary UTC, and year-9999 deadline mapping cases passed. Isolated PostgreSQL migrations and fixtures, dbt seed/run/test, two ClickHouse publications with PostgreSQL row-count and fingerprint reconciliation, active-release checks, missing-evidence rejection, guarded rollback, and disposable cleanup passed. The scoped credential scan found no high-confidence matches. The six apparent `NU1605` hits were a diagnostic-parser false positive: compiler `nowarn` command-line references, with no emitted `warning NU1605` or `error NU1605`. No package or warning setting was changed. GitHub reported no commit status checks; this record does not claim a CI pass.

The accepted integration has no identified unfinished mandatory requirement. The Power BI semantic model, production deployment, live Airflow task execution, and any later roadmap work remain separate; the isolated acceptance did not validate them. The earlier pending notes below document pre-acceptance checkpoints and are superseded for the PR #13 integration gates by this closure.

2026-12-06 integration acceptance update: isolated PostgreSQL/dbt/ClickHouse acceptance passed actual publication, row-count and fingerprint reconciliation for two releases, active-pointer checks, missing-evidence rejection with unchanged active pointer, guarded rollback, and operation-owned resource cleanup. This supersedes the older pending statements below. The original PR #5 branch remains unchanged. The Power BI model is not part of this scoped integration; date keys remain unchanged and the textual ISO date columns require explicit date typing in a future Power BI import.

Final backend follow-up: an isolated Release build of `MatchPoint.Infrastructure` completed with exit code 0 after restoring from the official NuGet v3 feed. The backend unit project returned exit code 0 for its prior 37 tests. A later TRX recorded 40 executed, 40 passed, zero failed, and zero not executed after adding three focused Gold deadline projection cases. The NULL, ordinary UTC deadline, and year-9999 deadline cases each had `Passed` outcomes; a focused no-restore run of their test class exited 0. The TRX-producing wrapper did not return a reliable full-run exit marker, so its 40-test exit code is not claimed. No `NU190x` vulnerability diagnostic was emitted. The source mount remained read-only and the build artifacts were disposable.

NU1605 diagnostic closure: a scoped Release build completed with exit code 0 and a temporary internal capture showed six `NU1605` string occurrences. All six were inside compiler command-line `nowarn` arguments; none matched an emitted `warning NU1605` or `error NU1605` diagnostic. Targeted NuGet restores also emitted no NU1605 diagnostic. This was a false positive: the earlier code-only diagnostic parser counted command-line references as warnings. There is no identified package downgrade, requested/resolved version conflict, or dependency-chain failure to fix. No package versions or warning settings were changed. The raw temporary capture was removed after recording this sanitized finding.

The isolated branch `integration/pr5-functional-reconciliation` is based on MAIN `6b326b40e2e00eabae9cea3f96bf43ec827f1861`. The accepted Phase 1 checkpoint and scoped Phase 2 changes are selectively applied. The source remediation candidate and PR #5 branch remain unchanged. The earlier failed acceptance attempts and their fixes are documented below; the final isolated acceptance passed.
## PR #5 Selective Functional Integration

- PR #5 remains open and unchanged at head `389364ad596f08328daa3fd8cea7062085d5c550`. No wholesale PR merge occurred.
- `PostgresInsightsRepository.cs` retains MAIN's grouped mart-bucket aggregation and adds operational eligibility filters. `dbt/Dockerfile` and `docker-compose.yml` remain byte-identical to verified MAIN.
- MAIN's SQL Server application database, PostgreSQL warehouse, frontend, and warehouse initializer topology are preserved. PR #5's PostgreSQL application-provider work remains recoverable for a separate EF migration and startup-compatibility decision.
- The six-source/seven-unit registry, historical recovery separation, publication guards, dbt eligibility, and backend consumer changes were selectively applied. Historical records, canonical IDs, saved references, and the accepted analytical release were not modified.

## Integration Validation and Remaining Gates

- The integration worktree has 46 scoped paths: 22 modifications and 24 additions. Candidate sources were transferred without content changes; the 12 Phase 1 files now match candidate bytes and line endings.
- Reused unchanged candidate results: Airflow 87 passed; ClickHouse Loader 66 passed; dbt parse passed. Those suites were not repeated because their source and test files match the previously tested candidate versions.
- Current backend API Release build passed. The NuGet audited restore completed successfully with vulnerability auditing enabled and no NU1900, NU1902, or NU1903 warnings in the sanitized result. The scoped SqlClient transitive dependency pin is System.Security.Cryptography.Pkcs 9.0.21; no unrelated dependency upgrades were made.
- Backend unit tests passed 37/37 inside the existing isolated .NET SDK 10 container. Host VSTest discovery remains blocked by Windows Application Control and is not counted as a pass.
- Isolated PostgreSQL/dbt and real ClickHouse publication acceptance remains unverified. The sanitized runner exited 1 without captured diagnostic output; operation-owned container cleanup was verified. No project database, active analytical release, or existing container/volume was changed.
- The last accepted scoped secret-pattern scan covered 46 changed text files and found zero high-confidence matches; secret files and environment values were not read. This subsequent documentation-only update was not separately scanned. Power BI operational-eligibility compatibility remains unverified.

## Delivery Disposition

The isolated database acceptance, previously accepted NuGet audit, affected Infrastructure Release build, and focused backend compatibility tests are complete. The final backend evidence and its execution limits are recorded above. PR #5 remains open and unchanged.

## Operational and Historical Contracts

The current operational contract is `matchpoint-operational-v2`: six active sources and seven collection units.

## Publication Failure Resolution and Acceptance Evidence (2026-12-06)

- The acceptance harness generated hyphenated release GUIDs, while the loader accepts alphanumeric release IDs. The isolated acceptance copy now uses 32-character GUIDs. The original temporary harness was preserved.
- The synthetic year-9999 deadline and calendar date exceeded ClickHouse Date32/DateTime64 range. The two affected columns are stored as full ISO strings, retaining ordinary and outlier dates and NULLs without truncation or clamping. UTC ISO strings retain chronological order. Fingerprint normalization remains identical to the PostgreSQL values. The backend converts the deadline ISO string to its existing DateTimeOffset DTO; its date filters use separate date keys/status fields. The Power BI semantic model is outside this branch, while the date-key relationships remain intact.
- The operational evidence predicate compared PostgreSQL UUID values with a text array, producing SQLSTATE 42883. The predicate now compares `run_id::text` with the normalized text array. Missing evidence remains rejected by the production validator.
- Exception diagnostics emit only allowlisted stage and type, bounded line and numeric code, and valid SQLSTATE. They do not print exception messages or tracebacks. Four focused loader tests passed in the verified image with `--network none`, covering date outliers, ordinary dates, NULL, serialization, chronology, fingerprint consistency, sanitized diagnostics, and the UUID query contract.
- The final isolated acceptance run passed migrations, fixtures, dbt seed/run/test (the numeric dbt test summary was not emitted), ClickHouse runtime, first publication, second publication with reconciliation, missing-evidence rejection with unchanged active release, guarded rollback with retained release activation, and disposable cleanup. No project or production database was used.
- The acceptance copy corrected a Python quoting error in its rollback helper and recognizes the sanitized missing-evidence stage while still requiring a nonzero loader exit and unchanged active pointer. The copy remains a local acceptance artifact and is not a production change.

| Source | Scope | Operational state |
| --- | --- | --- |
| Wuzzuf | default | active |
| Forasna | default | active |
| Egyincs | jobs | active |
| Egyincs | lp_course | active |
| ITIDA | default | active |
| NTI | default | active |
| Devpost | default | active |

Bayt, UN Volunteers, and AMIDEAST are excluded from current collection and current-source eligibility. Bayt and UN Volunteers remain represented in historical source and recovery metadata. The historical recovery policy remains `bayt-20261128-recovery-v1`: its handoff contains nine historical units, including the designated partial Bayt run, while publication receives eight unique fresh-run IDs. The historical path is validated separately and cannot satisfy the seven-unit operational path.

The operational evidence gate currently rejects duplicate or malformed IDs, missing or unexpected units, retired sources, incomplete or incompatible persisted runs, and runs older than 72 hours. The 72-hour limit follows the repository's existing provisional dbt source-freshness error threshold; production acceptance still requires confirming that limit against the approved collection schedule.

## Implementation Checkpoint

- Scraper CLI choices, source configuration, and concurrency allowlists now expose the six active sources. Retired adapter files and historical source records were preserved.
- Airflow upstream was selectively recovered from committed Delivery HEAD `aa5acea0e5a848b86859f5568eeec34ed5886a80`, then adapted to the operational scope. Its active registry contains six sources and seven units, rejects retired/unknown selections and unexpected evidence, and emits schema version 2 with `matchpoint-operational-v2`. Downstream validates that schema/version before accepting operational handoffs.
- The historical Airflow handoff remains separate: it selects the nine-unit historical set only for the explicit historical policy, including the designated partial Bayt handoff record; publication still uses the accepted eight unique fresh-run evidence IDs. Historical source references do not appear in the active upstream registry.
- The loader command builder forwards one explicit contract identifier and matching evidence IDs. The ClickHouse Loader independently validates operational evidence and writes operational contract metadata to the pointer. Existing pointer readers continue using legacy release identity fields. Lock ownership is revalidated after evidence queries and before any pointer mutation; active-release preconditions and rollback checks remain in place.
- dbt retains all eight historical source definitions and adds explicit collection and current-opportunity eligibility flags plus the seven-row `active_collection_units` seed. `dim_sources` exposes the active unit count. `fct_opportunities` derives current eligibility with `EXISTS`, so the policy check cannot multiply fact rows and a canonical opportunity with both retired and active source evidence remains eligible. Historical facts and source attribution are not filtered or deleted.
- Gold active metrics and backend search/recommendation paths use operational eligibility. Source metadata endpoints list active sources. ID-based detail and saved-reference lookups remain unfiltered so historical canonical IDs continue resolving.

## Validation Evidence

- Airflow suites passed 105 tests across downstream orchestration, historical publication, historical handoff, and the first operational gate run. After schema version 2 and unexpected-evidence rejection were added, the affected downstream, historical handoff, and operational gate suites passed 87 tests. Python compilation passed for 12 affected modules.
- ClickHouse Loader suite: 66 passed, including operational evidence freshness, exact seven-unit membership, retired/unexpected evidence rejection, active-pointer preservation on stale evidence, operational pointer metadata, and lock-loss fail-closed coverage.
- Python compilation passed for the affected Airflow and loader modules through the focused test runs.
- dbt 1.9.11 / dbt-postgres 1.9.1 `dbt parse` passed using a disposable profile and target directory. The parser did not connect to PostgreSQL.
- YAML and seed static checks passed: six active source names, seven distinct units, and no retired source in the active registry.

## Recovery Inventory

| Component | Original committed reference | Decision | Adaptation and validation | Remaining dependency/blocker |
| --- | --- | --- | --- | --- |
| Upstream Airflow DAG | Delivery HEAD `aa5acea0e5a848b86859f5568eeec34ed5886a80`, `airflow/dags/ingestion_sources.py`, blob `6de6536fc52c5d05549812b2cf0d844b371a3da6` | RECOVER + ADAPT | Six active sources; parameterized source list comes from the adapted registry; syntax compiled | Airflow SDK/runtime DAG parse not available in the disposable environment |
| Airflow gate and registry | Same Delivery HEAD; `matchpoint_ingestion/gate.py` blob `c26bfefe9c1be5fc55e5aae566625f7b2b58e6d8`; `registry.py` blob `32042c0518a105016cad53c9b61293ab6b4f518a` | RECOVER + ADAPT | Retired sources removed from active routing; 7-unit readiness; explicit v2 handoff; unexpected evidence rejected; focused tests passed | Real Airflow task execution remains unverified |
| Airflow runner/runtime | Same Delivery HEAD; `runner.py` blob `25cdf67b6dcb6a789f5d2a3d2006bf2fb37f06dc`; `runtime.py` blob `b5656d8ea08a44ddd6ba721cfd61db34b1d5654d` | RECOVER | Direct imports compile; existing candidate `scrapers/main.py` and concurrency changes are preserved | No collection or database execution performed by design |
| Recovery lock | Same Delivery HEAD; `scrapers/storage/recovery_lock.py` blob `10b7e6a28841c722f09f3e79e2efac8aa8408d8a`; same blob also exists on `origin/feature/airflow-ingestion` | RECOVER | Required direct runner import; syntax compiled | Runtime lock behavior not exercised against a database |
| Process-tree helper | Delivery HEAD blob `f15e70ce5f5df13f1537900952a848293c5c95ad` | REUSE | Already present in candidate with the same tracked blob; no duplicate transfer | None for current upstream import closure |
| Collection concurrency and scraper router | Candidate Phase 1/MAIN-derived files, with active-scope edits retained | REUSE + ADAPT | Existing concurrency/router contract is preserved and the recovered runner calls its public API; active registry parity tested | Collection runtime not exercised |
| Power BI semantic model | `origin/feature/powerbi-analytics` commit `c30e0fe27d3ce41c1e21bcca037fbb2b1469d22f`, based on merge-base `bf07e40083da9d3ce38d33b9b08d9807f1d58df3`; absent from current MAIN, Delivery HEAD, and candidate | DEFER / UNVERIFIED | No retired-source literals were found in the committed semantic model, but the relevant `vw_dim_sources`, `vw_fct_opportunities`, and executive KPI definitions do not expose the new operational eligibility flags | Cannot prove Power BI operational metrics exclude retired records; requires review against a supported current view contract before selective recovery |

## Data and Release Preservation

The dbt models retain source listings, facts, bridge rows, canonical IDs, and source lineage. Eligibility is computed as a boolean on the existing one-row-per-canonical-opportunity fact; no join fanout is introduced. Backend ID-based detail and saved-reference reads remain available for historical opportunities. The currently accepted analytical release was not activated or modified.

## Remaining Acceptance Work

- Execute the new dbt singular and generic tests against an isolated disposable PostgreSQL database. This has not been done; no project database was used.
- Compile and run backend repository tests. The execution environment does not have the .NET SDK, so those tests remain unverified.
- Validate the generated Gold schema against the ClickHouse pointer and consumer contracts in an isolated environment, including legacy pointer behavior on a real supported ClickHouse version.
- Execute the new dbt singular and generic tests against an isolated disposable PostgreSQL database. dbt parse is verified, but no disposable PostgreSQL instance was available; no project database was used.
- Compile and run backend repository tests. The .NET SDK is unavailable, so those tests remain unverified.
- Resolve Power BI consumer compatibility: the only located model is an unaccepted feature-branch artifact based on an older common base and has no explicit operational eligibility fields. Do not copy it wholesale.
- Airflow syntax and pure gate logic are verified, but Airflow SDK runtime DAG parsing and task execution were unavailable in the disposable environment.
- Confirm the provisional 72-hour evidence age threshold against the approved schedule and complete engineering acceptance before Git delivery or release activation.

## Cumulative Diff Review

The current candidate differs from the earlier stated tally of 32 files (+906/−109). The verified current state is **29 tracked modified files** (+689/−182) plus **12 untracked files** (41 status entries total). The branch remains `remediation/active-source-scope` at Phase 1 checkpoint `738217b80741f66ec45123abc7da783968915792`; there are zero staged paths.

| Scope | Files | Necessity classification |
| --- | --- | --- |
| Airflow downstream contracts | `airflow/dags/downstream_orchestration.py`, `airflow/dags/historical_recovery.py`, `airflow/dags/matchpoint_downstream.py`, `airflow/tests/test_downstream_orchestration.py`, `airflow/tests/test_historical_handoff.py` | Required: explicit operational and historical validation, protected command construction, and regression coverage |
| Recovered Airflow upstream | `airflow/dags/ingestion_sources.py`, `airflow/dags/matchpoint_ingestion/__init__.py`, `gate.py`, `registry.py`, `runner.py`, `runtime.py`, `airflow/tests/test_ingestion_operational_contract.py` | Required: committed dependency closure adapted to six active sources/seven units with versioned readiness and focused tests |
| Scraper routing and lock dependency | `scrapers/main.py`, `scrapers/source_config.py`, `scrapers/storage/concurrency.py`, `scrapers/storage/recovery_lock.py` | Required: remove retired sources from active routing while preserving historical adapters and the recovered runner’s direct lock dependency |
| ClickHouse publication guard | `clickhouse_loader/gold_loader.py`, `clickhouse_loader/test_gold_loader.py` | Required: independent evidence validation, lock revalidation, pointer safety, and regression coverage |
| Backend operational eligibility | `backend/src/MatchPoint.Infrastructure/Repositories/PostgresDataPulseRepository.cs`, `PostgresInsightsRepository.cs`, `WarehouseOpportunityRepository.cs` | Required by source/search API contract; test/compile acceptance remains blocked by unavailable .NET SDK |
| dbt source/fact/mart contract | `dbt/models/gold/dimensions/dim_categories.sql`, `dim_locations.sql`, `dim_organizations.sql`, `dim_skills.sql`, `dim_sources.sql`, `dbt/models/gold/facts/fct_opportunities.sql`, `dbt/models/gold/gold_schema.yml`, `dbt/models/gold/marts/mart_opportunities_by_category.sql`, `mart_opportunities_by_employment_type.sql`, `mart_opportunities_by_location.sql`, `mart_opportunities_by_source.sql`, `mart_opportunities_by_work_mode.sql`, `mart_skill_demand.sql`, `dbt/seeds/seeds_schema.yml`, `dbt/seeds/supported_sources.csv`, `dbt/seeds/active_collection_units.csv`, `dbt/tests/assert_gold_no_double_counting_in_marts.sql`, `assert_active_source_scope.sql`, `assert_fct_operational_eligibility_consistent.sql` | Required: encode seven units, retain history, avoid fact fanout, and assert source/aggregation contracts; dbt parse passed, data tests await isolated PostgreSQL |
| Engineering record | `docs/engineering/PHASE_2_ACTIVE_SCOPE_RECONCILIATION.md` | Required: provenance inventory, verified evidence, and outstanding acceptance work |

### Line Ending and Security Checks

- `git diff --check` completed with exit code 0 and empty stdout. Git emitted a stderr warning that LF in `airflow/dags/downstream_orchestration.py` will be converted to CRLF on a later Git touch. `core.autocrlf=true`; checked paths have no explicit `text`/`eol` attributes. Byte comparison found zero tracked files whose complete modification is only an EOL change. No files or Git configuration were changed during this diagnosis.
- The completed scoped heuristic scan covered 39 changed `.py`, `.cs`, `.sql`, `.md`, and `.csv` files, excluding environment/profile/credential/key files and other configuration formats. It found zero high-confidence secret patterns and zero credential-like review strings, and emitted no values. This is not equivalent to a full secret scanner; `gitleaks` was unavailable and excluded configuration/secret-bearing files were not read.
- A targeted frontend source scan found no Bayt, UN Volunteers, or AMIDEAST literals. No frontend source change was required. No release, database, or production runtime was modified.

## Acceptance Harness Follow-up — 2026-12-06

- The synthetic Bronze fixtures contain an unchanged safety guard requiring `current_database()` to match `%test%`. The previous isolated harness used the database name `matchpoint`, which correctly caused the fixture to abort. The harness now uses a unique `matchpoint_test_<operation-id>` database and propagates that name through PostgreSQL initialization, readiness checks, migrations, fixtures, the dbt profile, loader environment, and verification queries.
- Before migrations and fixtures, the harness verifies the current database identity, the operation label on its private network and PostgreSQL container, the container's network attachment and running state, and that the network is internal. PostgreSQL data remains on operation-scoped tmpfs; candidate source mounts remain read-only. These new checks are syntax/configuration validated but still require live isolated acceptance.
- Confirmed PowerShell native-argument defect: an unparenthesized concatenation inside an array literal, such as `'label='+$operationId`, was emitted as separate array elements. Docker received a split label and an unintended positional argument. All seven operation-label array expressions are now parenthesized. The prevention rule is to parenthesize expressions inside PowerShell array literals and assert the actual serialized argument count and token boundaries immediately before process startup.
- The prior PostgreSQL startup attempt did not retain native stderr, so its exact Docker response is unavailable. The same confirmed malformed label construction affected that invocation. Shared process handling now retains exit status, stdout/stderr lengths, and sanitized native diagnostics; startup rejection, process invocation, and PostgreSQL readiness failures are reported separately.
- Focused PowerShell syntax and argument/configuration checks pass. No Docker command or database was run during this update. Full PostgreSQL, dbt, and ClickHouse acceptance remains pending; no release was activated and no project database or volume was accessed.

## dbt CLI Option Ordering — Verified 2026-12-06

- The cached dbt runtime's `seed --help`, `run --help`, and `test --help` invocations each exited successfully and expose the project, profiles, and target path options on their respective subcommands.
- The previous harness placed `--project-dir` and related command options before the subcommand; the seed command rejected that ordering with `No such option '--project-dir'`. The harness now keeps the accepted global `--no-use-colors` option before the subcommand and appends `seed`, `run`, or `test` before the project, profiles, target, and log options.
- Focused command-construction and PowerShell syntax checks are required before rerun. The database acceptance run after this correction remains pending; no image was rebuilt or dependency upgraded.

## ClickHouse Loader Runtime Reuse — 2026-12-06

- The harness now keeps `matchpoint-dbt:1.0` for dbt seed/run/test only. Loader publication, active-pointer reads, rollback checks, and the import probe use the cached `matchpoint-phase1:tests` runtime, reusing the previously accepted successful `psycopg2` and `clickhouse_connect` import evidence rather than installing dependencies or building an image.
- A read-only local image listing confirmed the `matchpoint-phase1:tests` tag is cached. Image metadata inspection did not start or change images. The acceptance invocations remain `--pull=never`, disposable, operation-labeled, and attached to the isolated internal network; candidate mounts remain read-only and credentials stay in child-process/container environment blocks.
- This correction is syntax and command-selection validated. The full loader publication, reconciliation, rejection, and rollback acceptance gates remain pending manual harness execution; no release was activated and no project database was modified.
