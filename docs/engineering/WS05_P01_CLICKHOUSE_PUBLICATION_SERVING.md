# WS05-P01: ClickHouse Load, Protected Publication and Serving Views

## Final isolated acceptance • December 11, 2026

The publication-only Airflow task succeeded on attempt two using the empty-pointer guard. All 20 immutable tables matched PostgreSQL Gold in counts, content fingerprints and business-key multiplicity across 151,609 rows. Fifteen release-pinned serving views were verified. The accepted first-publication path does not establish automatic alias rotation for subsequent releases.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

The user-run helper will check all 15 current Power BI serving-contract views, their consumer column types and the active release identity using read-only ClickHouse access after downstream success. Two new unittest tests covering four cases passed. Live serving compatibility remains pending.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



### Objective

Publish validated immutable analytical releases and preserve
consistent release-aware consumption and rollback.

### Implementation and security

The loader validates Gold artifacts before publication.
Publication uses an atomic active-release pointer and an
expected-release precondition.

Migration 011 introduces a restricted SECURITY DEFINER
operational evidence verifier. Its dedicated non-login owner
has limited Bronze metadata access. The loader does not
receive direct Bronze access.

The function returns boolean evidence rather than raw
collection records. PUBLIC execution is revoked.

Actual isolated identity, privilege and evidence checks passed.
Loader regression: 70 passed.

The final migration role hardening was tested with an existing
dedicated owner. Fresh-role and unsafe-role negative acceptance
of the final revision remain outstanding.

### Actual isolated ClickHouse evidence

ClickHouse 25.8 was used in an isolated acceptance environment.

- Diagnostic load: 20 validated Gold artifacts.
- Load duration: approximately 28.7 seconds.
- Row count, content fingerprint and applicable key checks passed.
- Diagnostic-only publication was rejected.
- First publication: approximately 24.7 seconds.
- Second publication: approximately 25.2 seconds.
- Atomic pointer switch passed.
- Rollback and restoration of the latest release passed.
- Publication audit passed.
- Active release: atomic_b_66339c60d997.

These releases were isolated component acceptance releases,
not fresh operational releases produced by the complete DAG. They predate
the current six-unit Forasna-retirement contract and do not validate the
candidate serving cutover.

Concurrent reader stress testing remains unverified.

### Serving contract and Power BI handoff

Historical implementation: af909fc.

Contract: clickhouse/contracts/powerbi_views.json.
Definition builder: clickhouse_loader/serving_views.py.
Provisioner: clickhouse_loader/provision_serving_views.py.

The current candidate contract contains 14 release-pinned analytical
serving views, including release metadata, covering opportunities,
sources, collection runs, dimensions, bridges, executive KPIs
and operational release metadata. The prior 15-view isolated provisioning
evidence below is historical component evidence and does not certify the
updated contract or operational lifecycle.

The existing provisioner is acceptance-only and creates
release-suffixed views in an isolated database.
It does not automatically follow future active releases.

The candidate verifies that publication still uses the established atomic
`__active_release` pointer and rollback contract. It fails closed before any
serving DDL because ClickHouse cannot atomically exchange the full set of
stable views, and the current Power BI integration does not establish a
release pin across multiple independent queries. A query that starts before
and another that starts after publication or rollback could otherwise observe
different releases. This is a confirmed acceptance limitation, not a
successful serving lifecycle. No acceptance-only database creation
provisioner is used in production. Runtime lifecycle acceptance is blocked
pending a supported consumer release-pinning mechanism and isolated
concurrent-read, publication, rollback, and failed-cutover tests.

The safe Power BI contract available today is an immutable, release-specific
view set: a semantic model must bind all of its tables/queries to the same
release-suffixed views for its entire refresh or query session. Rebinding to a
new release is a consumer-controlled cutover after that release's views have
been verified. The repository does not include a Power BI semantic model or
integration that performs and verifies this binding, and the current serving
guard does not supply a Power BI query-session pin. Consequently the
release-specific contract is a requirement for future consumer integration,
not evidence that current Power BI queries are consistent. Stable public views
must remain fail-closed until a real consumer pin and concurrent-read tests
prove the handoff.

Power BI and backend must consume the same intended release.
Read-only consumer privileges, release consistency and
DirectQuery compatibility require actual verification.

Do not promote the acceptance-only provisioner unchanged.
Do not introduce a second independent active-release authority.
Do not remove monitoring-related contract views merely because
the monitoring dashboard was removed from the reporting scope.

Production serving integration remains a cross-workstream gate.

### Shared provenance and governance

- Integrated main baseline: 33080fcc83391405c57ba3c64b92bda011f0aaf2.
- Candidate implementation: 8e55a3502acc48dd2de2ffdd81b2a500173d911e.
- Candidate branch: fix/airflow-operational-handoff.
- Historical protected executor: ef6a66b, recovered from 3d9e35f.
- Security foundations: 6d1e73c and 20c6446.
- Active scope: six sources, seven collection units.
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
| UNIT_TEST_STATUS | PASSED (loader tests included in 212 combined focused tests) |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PENDING_SERVING_LIFECYCLE |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

### December 9 candidate status

### PR #45 runtime continuation

No ClickHouse publication or serving lifecycle was executed by the candidate
Scheduler because its approved isolated targets are not provisioned. Preserve
the fail-closed active-release/serving-marker check. Power BI cross-query
release consistency remains unsupported and unaccepted.

Serving publication remains **NOT ACCEPTED**. Source-level checks and existing
isolated component evidence do not prove atomic consistency across independent
Power BI queries during publication or rollback. The candidate has an explicit
fail-closed guard before serving DDL. The protected release pointer and
rollback code remain unchanged. Do not count the old 15-view acceptance
provisioner or the historical 14-view isolated snapshot as candidate runtime
acceptance.

### Disposable runtime checkpoint, 2026-12-10

The disposable ClickHouse target accepted the scoped publisher identity. No operational release was published, so pointer activation, rollback and Power BI refresh consistency have no new runtime evidence. The existing fail-closed serving status remains `NOT_ACCEPTED`.
