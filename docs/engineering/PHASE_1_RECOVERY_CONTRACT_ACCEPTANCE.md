# Phase 1 Recovery Contract Acceptance

## Candidate and source provenance

The remediation candidate is based on MAIN commit `b96b4e726342b97cede9386e46c95d9dd6003e4b`.

The recovered implementation source of truth was committed Delivery HEAD `aa5acea0e5a848b86859f5568eeec34ed5886a80`. Files were extracted from committed Git objects, not from the Delivery working tree. Their Git blob identities were verified after transfer.

| File | Verified Git blob |
|---|---|
| `airflow/dags/downstream_orchestration.py` | `641314eab7909b61e7134db478b560d1e0e12d65` |
| `airflow/dags/matchpoint_downstream.py` | `5c6ecd1b5eefc02174574b986041798a8e8f1a9a` |
| `airflow/dags/historical_recovery.py` | `e8d4ff693215e83e43eb56040dbba3c75e0c637f` |
| `clickhouse_loader/gold_loader.py` | `70411c37f5724ac855f772924296768f7f461be2` |
| `airflow/tests/test_downstream_orchestration.py` | `d261cc10bb1d9422ce0c56f9ca3d4aba44fb2532` |
| `airflow/tests/test_historical_publication.py` | `83061d5f3323f0470755e34d0aded1bbd462b319` |
| `airflow/tests/test_historical_handoff.py` | `87b5defd226375e6b732ed9e90ab4a29d3f93522` |
| `clickhouse_loader/test_gold_loader.py` | `ce546fbb8d7c1eea3ca578226cbc8ebe64226b4a` |
| `scrapers/storage/concurrency.py` | `6b643ea0db64e8eb739b154b0729475cbb01c945` |
| `matchpoint_process_tree.py` | `f15e70ce5f5df13f1537900952a848293c5c95ad` |
| `dbt/run_dbt.py` | `ed2d8fffdcb0ad8151f5e85eed71615e032077cf` |

The candidate already contained `scrapers/__init__.py` and `scrapers/storage/__init__.py`; their empty package initializer blobs matched the committed reference and were preserved.

## Root cause and recovered contract

The reported Delivery working-tree syntax defect was an incomplete `for run_id in fresh_run_ids:` loop. Phase 1 uses the committed implementation, which appends one `--fresh-run-id` argument per fresh run. The recovery path constructs exactly eight fresh-run arguments and one `--historical-recovery-policy` argument while preserving active-release precondition arguments.

The recovered policy is `bayt-20261128-recovery-v1`. The designated historical partial Bayt run is excluded from the eight fresh IDs. IDs must be valid unique UUIDs. The ClickHouse Loader independently validates persisted evidence against eight expected collection units, completed status, non-null completion timestamps, contract version `3.0.0`, hash version `1`, full load strategy, and the historical snapshot.

The active-release precondition is checked under the publication lock and again before pointer exchange. Recovery validation precedes activation. Legacy pointer coverage fields remain available, and validated recovery coverage is recorded rather than replaced with unconditional neutral values.

## Validation results

Python compilation passed for the transferred orchestration, handoff, historical recovery, loader, dependency, and test modules.

- Airflow orchestration, historical publication, and handoff suites: **97 passed**.
- ClickHouse Loader mock-based suite: **60 passed**.
- Total focused tests: **157 passed**.

Tests used mocks and isolated fixtures. They did not connect to project or production databases. They do not establish production database, deployed Airflow, or live ClickHouse acceptance.

## Publication safety and compatibility evidence

The passing mock-based loader suite exercises candidate ownership and validation, expected-active-release mismatch, publication guard behavior, pointer exchange conditions, recovery coverage fields, and legacy pointer schema compatibility. Recovery evidence tests cover unsupported policy, malformed, duplicate, zero, or historical IDs; missing or invalid persisted evidence; status and metadata mismatches; and successful validated coverage.

A production-like isolated database acceptance run remains outstanding. Ordinary publication behavior remains on its existing contract; no new publication mode was introduced.

## Security validation

A scoped scan reviewed 11 transferred source and test files for hardcoded credential assignments, credential-bearing PostgreSQL or ClickHouse URLs, private-key headers, and GitHub token patterns. It found **zero matches**. The scan excludes identifiers, environment-variable lookups, placeholders, and runtime-generated tokens from secret findings. No secret files or credential-bearing configuration values were read. Test diagnostics used generic loader error labels.

No project or production database, production service, Docker runtime, or Airflow deployment was contacted. No source changes, staging, commits, pushes, or merges were made during documentation closure.

## Approved master roadmap and operational scope

The approved roadmap contains **10 workstreams and 132 phases instead of 194**. The final operational scope is **six active sources and seven collection units**:

- Wuzzuf
- Forasna
- EgyIncs Jobs
- EgyIncs Courses
- ITIDA
- NTI
- Devpost

Bayt, UN Volunteers, and AMIDEAST are excluded from active operation. Historical data and opportunity identities remain protected. The roadmap discussion is scheduled for December 12, 2026, and official delivery is December 15, 2026.

**The recovered eight-unit historical recovery contract is an intermediate recovery checkpoint, not the final seven-unit production contract.** It was preserved unchanged for Phase 1. A later scoped phase must reconcile source registries, Airflow DAGs, readiness gates, handoff validation, loader evidence requirements, warehouse eligibility, and regression tests with the approved seven-unit target. Historical data remains preserved pending explicit retention and eligibility decisions.

## Remaining production acceptance requirements

Phase 1 establishes recovery-contract restoration and focused mock-based tests. Before final production acceptance, the later scoped work must reconcile the eight-unit recovery checkpoint with the seven-unit operational target, make explicit historical retention and analytical eligibility decisions, and run approved isolated integration acceptance for database evidence and pointer publication. This document does not authorize or include Phase 2 remediation.