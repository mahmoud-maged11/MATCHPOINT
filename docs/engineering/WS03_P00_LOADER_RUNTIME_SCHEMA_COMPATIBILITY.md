# WS03-P00 - ClickHouse Loader Runtime and Schema Compatibility

Date: 2026-12-08

## 1. Objective and scope

Validate the existing PostgreSQL-to-ClickHouse Gold loader,
its dependencies, physical schemas and bounded data roundtrip.
Preserve accepted warehouse data and production releases.

## 2. Initial state and provenance

Baseline main:
7e6000a82c64946c6ddda839bd4467acacc04166

Branch: feature/ws03-p00-loader-runtime

Historical recovery candidates included delivery/phase2,
feature/clickhouse-integration and downstream orchestration work.

The current main loader contains newer schema restrictions,
unsupported-type guards, publication protection and sanitized
exception handling. Historical implementations were inspected
without replacing the current loader wholesale.

The accepted WS02-P03 warehouse was reused as the read-only
source. No dbt rebuild or source collection was required.

## 3. Architecture and contracts

PostgreSQL Gold -> loader conversion -> ClickHouse MergeTree
tables -> analytical consumers.

The validated warehouse contract contains 20 Gold tables
and 284 columns.

The existing loader preserves supported UUID, integer,
boolean, decimal, string, date and timestamp mappings.
JSON values use the existing serialized string contract.
Sorting keys follow the existing non-nullable key rules.

No loader conversion or publication logic was changed.

## 4. Implementation and rationale

Pin the directly tested loader dependencies:

- clickhouse-connect 0.9.2
- psycopg2-binary 2.9.13
- python-dotenv 1.2.4

The previous dotenv version was 1.2.3.
A newly built image resolved 1.2.4 within the declared range.

An initial historical-version equality check rejected the
new version. Functional and regression tests subsequently
confirmed compatibility.

Pinning direct dependencies reduces future version drift.
Complete transitive dependency and base-image digest locking
remain outside the demonstrated reproducibility guarantee.

## 5. Runtime environment

- Windows PowerShell 5.1
- Docker Desktop 29.8.0
- Python 3.12.14
- PostgreSQL 16.16
- ClickHouse 25.8.33.6

Historical runtime image:
matchpoint-phase2-loader:0.9.2-84ae1d2bd7

Rebuilt acceptance image:
matchpoint-ws03p00-loader:acceptance

Final pinned image:
matchpoint-ws03p00-loader:final

Acceptance and final images reported nine installed packages
with identical dependency metadata fingerprints:

7f92d5545bbb7fb1b5c0bd5ef04fa113a7d2cf4038dc646d91785a2f19bc42e1

## 6. Actual execution evidence

| Validation | Result |
|---|---|
| Historical runtime unit tests | 70 passed |
| Rebuilt runtime unit tests | 70 passed |
| Test failures, errors and skips | 0 |
| Dotenv functional test | Passed |
| Final image build | Passed |
| Final imports and pip check | Passed |
| Dependency metadata parity | Passed |
| PostgreSQL read-only guard | Passed |
| ClickHouse isolation guard | Passed |
| Actual ClickHouse tables created | 20 |
| Actual schema columns validated | 284 |
| Nonempty tables | 20 |
| PostgreSQL source rows | 4679 |
| ClickHouse target rows | 4679 |
| Table count parity | 20/20 |
| Per-column null count parity | 20/20 |
| Converted-row fingerprint parity | 20/20 |
| Roundtrip failures | 0 |
| Roundtrip process exit | 0 |

The 4679 rows include dimensions, bridges, facts and marts.
The opportunity fact contains 20 rows.
The date dimension contains 4360 rows.

The actual roundtrip used the historical runtime image.
The rebuilt acceptance image passed the regression suite.
The final image matched the rebuilt dependency metadata.
The final image was not independently subjected to another
database roundtrip.

## 7. Reproducible validation sequence

Run from the repository root:

    docker build --pull=false -f clickhouse_loader/Dockerfile.runtime -t matchpoint-ws03p00-loader:final .

Validate installed dependencies:

    docker run --rm --network none --entrypoint python matchpoint-ws03p00-loader:final -m pip check

Run the loader regression suite with a read-only source mount
and disabled networking:

    docker run --rm --network none --read-only --env PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$($PWD.Path),target=/workspace,readonly" --entrypoint python matchpoint-ws03p00-loader:final -m unittest discover -s /workspace/clickhouse_loader -p test_gold_loader.py

For database acceptance:

1. Verify source identity, ownership and read-only transaction.
2. Verify an isolated ClickHouse target with no published ports.
3. Inspect Gold metadata and generate DDL using the current loader.
4. Create the 20 tables and inspect actual system.columns metadata.
5. Convert and insert the bounded source rows.
6. Compare counts, per-column null counts and row fingerprints.
7. Preserve accepted PostgreSQL data and production releases.

The roundtrip harness was temporary. Its full executable source
was not retained in the repository by this checkpoint.

## 8. Problems, causes and decisions

- Worktree guard failure: direct Git inspection confirmed the
  expected branch, commit and clean state. The precise cause
  of the initial helper failure was not established.
- Standalone PowerShell fragment: missing local variables caused
  Git invocation failure. Corrected with self-contained blocks.
- Docker inspection exit 64: the quoted label format was replaced
  with separate metadata inspections. Isolation then passed.
  The exact original parsing failure was not independently proven.
- Dependency version drift: dotenv resolved to 1.2.4.
  Functional tests and regression confirmed compatibility.
- No unnecessary source collection, dbt rebuild or historical
  branch replacement was performed.

## 9. Downstream integration

WS03-P01 must validate the actual loader publication workflow,
release manifests, reconciliation, coverage gates, atomic
activation and rollback in isolated targets.

WS03-P02 must validate backend and Power BI analytical contracts.

The bounded dataset must not be represented as full operational
source coverage. Publication eligibility must not be bypassed.

## 10. Security and data integrity

The source warehouse was accessed through read-only transactions.
The ClickHouse acceptance container used an internal network
with no published ports.

No accepted PostgreSQL writes, production ClickHouse writes,
active pointer changes or release publication occurred.

Credential values were not printed. Temporary acceptance files
were removed.

The scoped requirements diff passed a local secret-pattern
scan with zero findings and zero unexpected additions.

Specialized scanners were unavailable. Dependency vulnerability
assessment was not executed and remains an outstanding limitation.

## 11. Acceptance boundaries

Accepted scope: dependency compatibility, actual bounded schema
creation and converted-row roundtrip.

Not established: complete loader CLI publication, full operational
coverage, production readiness, backend integration, Power BI
integration or independent source-to-target semantic equivalence
beyond the tested conversion and fingerprint contracts.

## 12. Section 21 status

IMPLEMENTATION_STATUS: COMPLETE_SCOPED
STATIC_VALIDATION_STATUS: PASSED
UNIT_TEST_STATUS: PASSED
INTEGRATION_TEST_STATUS: PASSED_BOUNDED_ROUNDTRIP
RUNTIME_VALIDATION_STATUS: PASSED_FINAL_IMAGE
LIVE_EXECUTION_STATUS: PASSED_ISOLATED_BOUNDED
OPERATIONAL_ACCEPTANCE_STATUS: ACCEPTED_SCOPED
GIT_DELIVERY_STATUS: MERGED_PR_25_VERIFIED

Git delivery must be updated only after verified execution.

## 13. Git delivery verification

PR: 25
Phase commit: 5ce18f2991569656f30ce11b07439ff2f5f4e24b
Verified main: 590886e63dc24186e0bd5e7004a91ae792576758
Commit ancestry: passed.
File blob verification: 5/5.
Post-merge verification: passed.
