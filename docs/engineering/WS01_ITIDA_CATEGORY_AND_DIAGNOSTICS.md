# WS01 - ITIDA Category Coverage and Safe Rejection Diagnostics

## Goal and provenance

Recover supported ITIDA event categories and improve rejection
observability without weakening validation or exposing source data.

Base: origin/main 0de888d2244861fee6f2e5b0d2ceb9a27b5ed63c.

Historical implementation reviewed: 2062036, 09a6330, 83f80be.
Safe diagnostic design reused from Devpost PR #33.

## Initial evidence

Historical partial collection run:
fa28fb9d-e89d-47bf-8224-4f6bf8cd35f9.

- 527 received.
- 34 invalid records.
- 32 stored slug identities.
- Two rejections without stored identities.
- Original rejection reasons unavailable after sanitization.

## Implementation

- Programs mapped to training.
- Exams mapped to event.
- Conference Events mapped to event.
- Summit Events mapped to event.
- Preserve original category labels.
- Add 12 allowlisted ITIDA rejection reason codes.
- Unknown diagnostic messages map to unclassified.
- Preserve existing validation, identity rules, fingerprint
  algorithm and policy version.
- No historical rejection or listing modifications.

## Validation

Focused test command:

python -m pytest -q -p no:cacheprovider tests/test_itida.py tests/test_itida_mapper.py tests/test_rejection_policy.py tests/test_devpost_rejection_diagnostics.py tests/test_itida_rejection_diagnostics.py

Actual guarded execution: 150 passed in 0.80 seconds.

Initial attempt: 136 passed and 14 failed.
The failures were caused by a missing required run_id fixture
and an outdated privacy test field allowlist.
Both test defects were corrected without weakening privacy assertions.

Static validation and Git diff checks passed.
Scoped added-content security scan passed with zero findings.

## Security and data integrity

Raw diagnostic messages, private payload fields and source URLs
remain excluded from sanitized rejection persistence.

No permanent database writes, historical record changes,
shared Airflow modifications or live collection were performed.

## Remaining limitations

The exact historical rejection causes cannot be recovered from
sanitized records alone.

The Workshop rejection and two missing stored identities remain
unresolved. The category fix is not proof that all 34 historical
rejections have been resolved.

Isolated PostgreSQL persistence for the new diagnostic field passed.

## Section 21 acceptance

- IMPLEMENTATION_STATUS: COMPLETE_SCOPED
- STATIC_VALIDATION_STATUS: PASSED
- UNIT_TEST_STATUS: PASSED
- INTEGRATION_TEST_STATUS: PASSED_ISOLATED_POSTGRES
- RUNTIME_VALIDATION_STATUS: PASSED_ISOLATED_CANDIDATE
- LIVE_EXECUTION_STATUS: PENDING
- OPERATIONAL_ACCEPTANCE_STATUS: NOT_ACCEPTED
- GIT_DELIVERY_STATUS: IMPLEMENTATION_MERGED_PR38

## Isolated PostgreSQL acceptance evidence

- Candidate revision: fa1d4c8d9fff9ffacbfeeca40a577d6b9f60813c.
- Image: matchpoint-airflow:ws04-p01-fa1d4c8.
- Image provenance: 205 files verified.
- Operation ID: 9f62bbc69f474a7e9790a5aa2d36bf40.
- Fresh isolated PostgreSQL database verified.
- All 10 migrations applied.
- All 12 allowlisted reason codes and unclassified persisted.
- Duplicate rejection records deduplicated.
- Partial run status and rejection counters verified.
- Persisted privacy assertions passed.
- Listing versions and historical records preserved.
- Full collection checkpoint state unchanged.
- PostgreSQL acceptance exit code: 0.

The test used synthetic fixtures and actual PostgreSQL persistence.
Checkpoint advancement was not exercised in this full collection test.
Expected diagnostic values were derived from the implementation mapping.

No permanent database writes, Airflow modifications, deployment,
or external live collection occurred.

Operational acceptance remains pending deployment and live execution.
