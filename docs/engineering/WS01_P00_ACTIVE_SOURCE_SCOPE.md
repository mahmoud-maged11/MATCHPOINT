# WS01-P00 Active Source Scope checkpoint (2026-12-07)

Status: **Scoped operational acceptance complete; merged through PR #15.**

## Repository evidence and decisions

The branch `feature/ws01-p00-active-source-scope` starts at `origin/main` `d2eae6b`, which includes merged PR #13 and PR #14. The PR #13 engineering closure and Phase 1 recovery record were reused. The older `delivery/phase2` and `origin/feature/airflow-ingestion` collector CLIs were inspected as recovery candidates; neither was copied wholesale over MAIN.

| Boundary | Classification | Finding |
| --- | --- | --- |
| Airflow registry, gate, downstream operational handoff | REUSE | Six sources, seven units, operational v2 handoff; focused tests exist. |
| dbt current eligibility and historical source metadata | REUSE | Seven active unit seed rows; Bayt and UN Volunteers remain historical rows with current flags false. |
| Collector configuration and model identity | REUSE | Six enabled configurations; eight model source identifiers preserve historical records. |
| Source configuration acceptance test | ADAPT | Old test asserted retired sources were active; corrected to test active configuration separately from historical model identifiers. |
| Airflow runner to collector CLI to Bronze | COMPLETE | MAIN runner passes `--storage postgres` and `--load-strategy`, but MAIN `scrapers.main` has neither option nor Bronze persistence. Every Airflow collection task would fail CLI argument parsing. The older Delivery CLI depends on numerous absent storage and policy modules, so a direct file copy is unsafe. |

## Verification and limits

Static inspection confirms the seven registry units match `dbt/seeds/active_collection_units.csv` and the downstream required units. Python compilation and `git diff --check` passed. `pytest` is unavailable in the host Python environment, so the corrected test has not been executed. No live source, database, or publication workflow was run. PR #13's previously accepted database and publication evidence remains valid for its unchanged components, but it cannot establish this broken upstream CLI boundary.

## Collector to Bronze Acceptance (2026-12-07)

The operational CLI now accepts Airflow's storage and load-strategy arguments, carries the authoritative run UUID, and persists completed records through `scrapers.storage.bronze`. The adapter writes collection-run evidence, source listings, observations, and history transactionally. Version increments are driven by content-hash changes. Operational source selection remains the six-source/seven-unit policy, and unsupported bootstrap/incremental collection fails closed.

Focused regression evidence: **132 tests passed** across the operational CLI, source configuration, Airflow operational/downstream contracts, and historical handoff/publication suites. Python compilation and `git diff --check` passed.

Real PostgreSQL acceptance was executed by the authorized Windows PowerShell identity against the operation-scoped disposable PostgreSQL runtime using repository migrations 001 through 007 and controlled fixtures. **11/11 scenarios passed**: migration registry and Bronze tables; authoritative run UUID and initial insert; initial content version; finalized same-run replay rejection; cross-run replay/version progression; history and observation integrity; persisted run contract; Airflow handoff acceptance; invalid handoff rejection; transactional rollback; and isolated fixture count. Live scraping was not performed. The acceptance runtime used ephemeral storage, a private Docker network, no published PostgreSQL ports, and a protected credential handoff. No production database was accessed.

The final fixture-count assertion was corrected to filter on the generated operation-specific fixture ID rather than an obsolete hard-coded ID. PostgreSQL acceptance passed after that correction. No PostgreSQL rerun is required absent a relevant change.

Security scope: temporary credential handoff remained under the authorized Windows identity and was not read by the Codex identity. The acceptance report emitted sanitized scenario outcomes only. Security review of the cumulative staged change set remains part of Git delivery.

Phase closure is pending scoped security/diff review, commit/push, scoped PR review and normal protected merge, followed by MAIN verification. WS01-P01 remains ineligible until those delivery gates finish.


## Post-merge reconciliation (2026-12-08)

PR #15 merge verified at da54f84ee1f1c8420c821da25c5fc63a13e50cfa.
Historical test evidence remains unchanged.
External live scraping was not performed.