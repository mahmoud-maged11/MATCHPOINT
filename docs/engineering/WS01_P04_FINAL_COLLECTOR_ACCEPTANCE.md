# WS01-P04 - Data Integrity, Bronze Integration and Final Collector Acceptance

## 1. Objective and scope

Complete the collector workstream under the reduced Live Beta roadmap:
65 phases across ten workstreams. P04 consolidates the former P04/P05 scope.

Preserve accepted P00-P03 implementations and evidence.
Do not perform historical backfills, advanced recovery redesign,
fuzzy entity resolution, stress testing or unsupported incremental collection.

## 2. Provenance

Base main: b7beb31093bb10f99d6f378828ccae4058c85844.
P03 implementation: 0c04e704a4ca3d9fd921e14f50d09b9522dacff4.
P03 merged through PR18 and verified on main.

Branch: feature/ws01-p04-final-collector-acceptance.

Historical persistence behavior was reviewed from delivery/phase2.
Existing Bronze storage, identity, content hashing, history, rejection
and checkpoint mechanisms were retained rather than replaced.

## 3. Requirement disposition

| Requirement | Disposition |
|---|---|
| Source identity and content hashing | ALREADY_IMPLEMENTED_AND_ACCEPTED |
| Validation and rejection contracts | ALREADY_IMPLEMENTED_AND_ACCEPTED |
| Incremental checkpoint and recovery | ALREADY_IMPLEMENTED_AND_ACCEPTED |
| History and duplicate prevention | IMPLEMENTED_REQUIRES_COMPATIBILITY_VALIDATION |
| Stale observation protection | RECOVERABLE_FROM_HISTORY |
| Null versus empty array persistence | GENUINELY_MISSING |
| Bronze live integration | IMPLEMENTED_REQUIRES_COMPATIBILITY_VALIDATION |
| Downstream publication protection | IMPLEMENTED_REQUIRES_COMPATIBILITY_VALIDATION |
| Advanced recovery and historical backfills | OUT_OF_SCOPE |

Applicable compatibility checks and scoped missing work were completed.

## 4. Architecture and implementation

Collector -> normalized Opportunity -> Bronze transaction ->
source listing, history, ingestion observation and collection-run evidence.

Downstream consumers use the existing Bronze contract.
Contract version remains 3.0.0 and hash version remains 1.

Modified scrapers/storage/bronze.py:

- Preserve SQL NULL for absent work_modes, employment_types,
  categories and required_skills.
- Preserve explicit empty JSONB arrays.
- Add an atomic ON CONFLICT freshness predicate.
- Reject older observations and equal-timestamp conflicting content.
- Allow newer observations and equal-timestamp identical content.
- Reject the entire transaction when the freshness predicate fails.
- Preserve checkpoint CAS and existing rollback behavior.

No database migration, hash redesign or public contract change.

The historical stale/conflicted observation-ledger design was not restored
in full. The scoped implementation uses conservative transactional rejection.

## 5. Problems and root causes

### Null array corruption

Confirmed: Bronze converted absent arrays to empty arrays using
fallback expressions. This contradicted existing hashing and dbt semantics.

Resolution: distinguish None from explicit empty lists during serialization.

### Stale observations

Confirmed: unconditional conflict updates could overwrite newer listing
content with older observations.

Resolution: atomic database-level freshness predicate and fail-closed rollback.

### NTI live collection

Initial live attempts failed with ConnectionError during robots retrieval.
DNS, TCP and HTTP connectivity subsequently passed from Windows and Docker.
The existing collector correctly handled the robots HTTP 404 response.
Discovery succeeded across 34 listing pages: 6 HireReady, 8 Upskilling,
20 CREATIVA.

The precise cause of the intermittent connection failure was not established.
No source-policy bypass or collector modification was introduced.
The final bounded NTI collection and Bronze persistence passed.

### Acceptance runtime

Playwright driver startup failed with exit 127.
Diagnostics confirmed missing libatomic.so.1 on Debian 13, x86_64, glibc.

A separate acceptance image installed libatomic1 and Chromium dependencies.
Driver startup, browser launch and rendering passed.

This was an independent runtime issue, not the cause of NTI failure.
NTI uses Requests and BeautifulSoup rather than Playwright.
Production image compatibility remains a downstream runtime responsibility.

## 6. Technologies and runtime

- Windows 11 and PowerShell 5.1 host.
- Python 3.12.16 in the acceptance container.
- Debian 13, x86_64, glibc.
- Playwright 1.65.2.
- Requests, BeautifulSoup, lxml and psycopg2.
- PostgreSQL, Docker, pytest, Git and GitHub.
- Existing dbt models and Airflow ingestion gate.

Acceptance image: matchpoint-ws01p04-acceptance:local.
Base image: matchpoint-ws01p03-acceptance:local.

Image build procedure:

    FROM matchpoint-ws01p03-acceptance:local
    USER root
    RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && python -m playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*

The acceptance image is local; production deployment is not certified.

## 7. Validation and reproducibility

### Regression

Existing full regression: 984 passed and 11 subtests passed.
Additional publication regression: 7 passed.
Combined evidence: 991 passed and 11 subtests across separate executions.

Run from repository root in an isolated test runtime:

    python -m pytest -q tests airflow/tests clickhouse_loader

Additional focused regression:

    python -m pytest -q airflow/tests/test_ws01_p04_publication_guard.py

### PostgreSQL integration

Eight migrations applied to a dedicated acceptance database.
Six Bronze tables verified.

The migration registry was not revalidated in this phase.

Real PostgreSQL checks passed for:

- Initial insert and identity uniqueness.
- Null versus empty required-skills persistence.
- Unchanged refresh and history preservation.
- Content updates and content reversion.
- Stale completed and partial observation rejection.
- Equal-timestamp conflict rejection.
- Equal-timestamp identical content acceptance.
- Duplicate observation and history protection.
- Transaction rollback and batch atomicity.
- First-seen and last-seen consistency.
- Observation integrity.

Permanent focused harness:

    python -m tools.ws01p04_pg_integrity

The harness was executed successfully using the isolated acceptance database
mp_p04_accept and role mp_accept, with no external network access.

Provision the isolated database and migrations before execution.
Supply connection configuration securely through the existing environment
contract. Verify container ownership, internal network and database identity.
The harness writes synthetic fixtures; never target production.

All four array serializers were corrected. Direct null/empty PostgreSQL
transition evidence specifically covers required_skills.

### Live collection

Each active unit executed through the real collector CLI with PostgreSQL
storage, bounded strategy, max-jobs 2 and max-pages 2.

| Unit | Inserted | Invalid | Run status |
|---|---:|---:|---|
| Wuzzuf | 2 | 0 | partial |
| Forasna | 2 | 0 | partial |
| EgyIncs jobs | 2 | 0 | partial |
| EgyIncs lp_course | 2 | 0 | partial |
| ITIDA | 2 | 0 | partial |
| Devpost | 2 | 0 | partial |
| NTI | 2 | 0 | partial |
| Total | 14 | 0 | 7 bounded runs |

All seven units passed scoped live Bronze persistence.
The partial status reflects bounded execution, not full source exhaustion.

Reproduction command pattern:

    python -m scrapers.main --source SOURCE --mode MODE --storage postgres --load-strategy bounded --max-jobs 2 --max-pages 2

Use the registry mode for each source, explicit EgyIncs endpoint,
a unique authoritative run UUID and securely provisioned rejection
fingerprint configuration.

### Downstream compatibility

Real PostgreSQL partial-run records were passed to the existing gate.
All seven partial units were rejected.
The gate also rejected simulated completed collector summaries when
the persisted records remained partial.

An in-memory completed bounded control returned ready_for_dbt=false
and trigger_enabled=false.

Existing dbt models were statically verified to distinguish missing,
confirmed_empty and populated array states.

No full Airflow DAG, dbt transformation or ClickHouse publication executed.
The full downstream runtime belongs to its respective workstreams.

## 8. Security and data integrity

Dedicated acceptance database and isolated internal Docker network.
No published database ports.
Temporary external access was restricted to live collection runners.
Repository mounted read-only during container execution.
No accepted production data, releases or historical checkpoints modified.
No full historical bootstrap performed.
Diagnostics were restricted to sanitized types, statuses and counts.

Initial targeted source security scan returned zero candidates.
Final staged security review remains a Git delivery gate.

## 9. Limitations and deferred work

- Full historical source coverage and exhaustion are not certified.
- Intermittent NTI connectivity remains an operational risk.
- Production Playwright dependency provisioning requires runtime review.
- Stable rejection fingerprint provisioning remains a deployment task.
- Advanced orphan recovery and historical recovery CLI compatibility
  require Airflow workstream review.
- Airflow driver dependencies and full orchestration acceptance remain pending.
- Full dbt and ClickHouse operational acceptance remain pending.
- Retired sources remain outside active collection scope.

## 10. Section 21 acceptance

| Status | Result |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED |
| INTEGRATION_TEST_STATUS | PASSED_SCOPED |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED |
| LIVE_EXECUTION_STATUS | PASSED_BOUNDED |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | MERGED_PR_19 |

Git delivery requires final security review, scoped commit, push,
compatible PR merge and post-merge verification.

## 11. Workstream closure

WS01 implementation and scoped operational acceptance are complete.
PR19 merged and verified on main at 2cb9a1c0f65c5f1291bdd539e9f57a58b5c8e392.
Proceed to the Data Warehouse workstream after Git closure.
