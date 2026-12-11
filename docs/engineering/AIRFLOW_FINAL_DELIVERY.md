# Final Airflow engineering delivery • December 11, 2026

## Accepted execution chain

| Evidence | Accepted identity or result |
|---|---|
| Ingestion | `ingestion_sources` / `manual__full_egress_acceptance_f2395e2d2acd468aa10d68d69d5bc5d7` — success, 8/8 tasks |
| Downstream | `matchpoint_downstream` / `operational__c492efbabb626d7030cb2339745a665ee391e0b3cf79927f238a12f39788b6ef` — success, 4/4 tasks |
| Gold publication baseline | SHA-256 `70e8d8e292dc024cbaf953a0b041c8576dc0df63e583f484833f9821e89fcb8e`, validated under warehouse lock |
| ClickHouse release | `manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded` — published, 20 tables, 151,609 rows |
| Consumption | 15 serving views, 11 release-aware backend endpoints, 14,143 canonical opportunities, 14,181 source listings |
| Closure | Scheduler-only binding removal passed. The before/after metadata fingerprint covered runs, tasks and XCom. Protected runtime fingerprints matched. An independent read confirmed the binding was absent, both DAGs successful and the same release active. |

| Required collection unit | Accepted Bronze UUID |
|---|---|
| Wuzzuf | `9837da49-1d32-4198-9f0e-d949b3944ce2` |
| EgyIncs Jobs | `2e1f8308-2f57-48d4-a565-771c266321ec` |
| EgyIncs Courses | `81710578-e02c-42d5-a9a4-78817a3bd625` |
| NTI | `786999ce-afb9-41de-a423-3ee4e4e0cbe5` |
| Devpost | `338fee1c-db5c-4bc4-8233-68ce7257168c` |

## Delivery limits and ownership

- The closure used read-only verification and the guarded binding removal. It reused prior dbt, publication, parity, serving and backend evidence. Collection, dbt and publication did not rerun.
- ITIDA is paused for live collection. Its 245 listings remain in historical analytics under normal quality policies. Forasna has zero accepted listings. Bayt and UN Volunteers have no accepted listings and are analytically ineligible.
- The current Gold fingerprint is an explicitly authorized new baseline. The earlier dbt artifacts and run evidence do not establish content identity over the entire intervening interval.
- The early Jobs deployment lacked the approved pre-deployment Compose fingerprint, full pre-deployment metadata fingerprint and original protected-mount serializer. Independent checks passed within their scope. Its full historical comparison remains unverified.
- Prior diagnostics exposed isolated acceptance credentials. Treat them as compromised, restrict access to diagnostic records, and prohibit production reuse. Coordinated rotation is deferred. Fernet, rejection fingerprint and snapshot encryption keys require a tested migration and separate approval. Isolation and successful analytical acceptance do not resolve that risk.
- The accepted Docker runtime has no host-published ports on the eight scoped services. Production security, user-facing frontend workflows, Power BI connectivity/refresh and subsequent-release view cutover remain outside this acceptance.

## Repository integration and cleanup review

Backend source-pulse fix and focused evidence are local commit `4ca8dc1a0d7792eee87682972d3feaaa5df43ad9`. The analytical source-filter fix is `6ed1bf5`. The fetched origin/main at review was `735475d30a8ea58e768d2e2396fe79668c673c8b`, with upstream backend/authentication and frontend integration work. The acceptance ledger now retains the upstream WS06 and WS07 records alongside the six isolated Airflow phase results. The combined backend Release build passed in an offline SDK container. Unit tests passed 65 of 65 and the affected API integration test passed 1 of 1, both with exit code 0 and zero failures or skips. The API test used stub warehouse repositories. Live release evidence comes from the separately accepted isolated runtime. Integration preparation did not change the running services. The saved Airflow metadata fingerprint and active release marker matched at final verification.

Local operational overrides, binding/deployment baselines, diagnostic tools, build-path pointers, .codex material and unrelated modified files remain outside the backend commit. Preserve runtime-referenced Compose files and recovery evidence on the acceptance host. Review tools individually before promoting reusable scripts. Exclude environment files, local paths, one-off overrides and credential-bearing material from distribution. Closure performed no destructive cleanup, branch deletion or push.

## Workstream transfers

- [Backend Integration Handover Report](BACKEND_INTEGRATION_HANDOVER.md)
- [Power BI Integration Handover Report and verified schema catalog](POWER_BI_INTEGRATION_HANDOVER.md)
- [Docker runtime guide](DOCKER_RUNTIME_GUIDE.md)
- [Eight Section 21 statuses for each of the six phases](PHASE_ACCEPTANCE_LEDGER.md)
