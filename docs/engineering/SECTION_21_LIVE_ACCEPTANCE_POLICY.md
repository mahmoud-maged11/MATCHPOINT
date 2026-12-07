# Section 21: Mandatory Live Execution and Operational Acceptance

Applies to all 70 MATCHPOINT phases and all ten workstreams, effective 2026-12-07. The objective is an Integrated Live Beta publicly accessible through HTTPS, using real data and integrated components.

Every phase records independent `IMPLEMENTATION_STATUS`, `STATIC_VALIDATION_STATUS`, `UNIT_TEST_STATUS`, `INTEGRATION_TEST_STATUS`, `RUNTIME_VALIDATION_STATUS`, `LIVE_EXECUTION_STATUS`, `OPERATIONAL_ACCEPTANCE_STATUS`, and `GIT_DELIVERY_STATUS`. `NOT_APPLICABLE` requires a technical justification. Static checks, compilation, mocks, and simulated responses cannot replace applicable live execution. Operational acceptance is forbidden while mandatory live checks are missing or failing.

Before live work, verify isolation, target identity, dependencies, connectivity, data protection, source access policy, rate limits, and sanitized diagnostics. Use controlled real components and real data. Reuse compatible prior evidence, and avoid redundant tests, provisioning, migrations, and costly collections. On failure, fix the root cause and repeat only the affected live check. Protected Git delivery follows operational acceptance; preserve historical records and accepted releases.
