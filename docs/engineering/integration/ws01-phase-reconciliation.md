# WS01 Data Collection & Ingestion Phase Reconciliation

As of 2026-12-04. Phase status is based on Collector evidence and the original WS01 functional scope. Static inspection, isolated tests, and live acceptance are distinguished; a downstream dependency is not a Collector development blocker.

## Phase inventory

| WS01 phase | Status | Collector evidence and remaining work |
|---|---|---|
| 0 — Comprehensive Audit | COMPLETE (Collector scope) | Reconciled active registry/configuration, source model, adapters/mappers, CLI modes, source locks, concurrency allowlists, rejection sanitizer, test expectations, and current live failure evidence. Cross-workstream data/consumer checks remain open below. |
| 1 — Source Architecture | COMPLETE | Seven registered sources/eight units are consistent across CLI, model, and configuration; EgyIncs scopes are explicitly `jobs` and `lp_course`. Adapter/mappers remain modular. CLI defaults Wuzzuf to its verified production API mode while explicit HTML fixture mode remains supported. Bayt is excluded from active routing, source typing/configuration, source locks, concurrency allowlists, and rejection identity handling. Isolated tests: 103 passed, 16 skipped, 0 failed. |
| 2 — Source Coverage | PARTIAL | Per-source pagination/exhaustion and partial-result behavior are covered by existing source completeness suites and historical bounded-live evidence. Existing 8/8 bounded checks are preserved. A capped 30-record/10-page pass returned per-source summaries, including an exhausted ITIDA programs scope; Devpost open/upcoming each returned bounded two-page evidence. Most scopes remain bounded and source-wide coverage is not certified. No source-wide coverage is certified; see [the source coverage evidence matrix](ws01-source-coverage.md). The last scheduled failures remain preserved under Phases 3 and 10, not reclassified as source-coverage defects. |
| 3 — Extraction Reliability | PARTIAL | Source resilience/recovery tests exist; the same three live source failures remain unresolved and belong to this and the recovery phases. |
| 4 — Data Contracts | PARTIAL | Typed source and opportunity contracts and source-specific rejection mapping exist. Cross-layer contract compatibility still requires the owning warehouse/consumer acceptance. |
| 5 — Incremental Collection | PARTIAL | EgyIncs scoped incremental collection and checkpoint guards exist. `lp_course` has a checkpoint; `jobs` did not have valid checkpoint coverage in the last acceptance evidence. No bootstrap or rerun is authorized here. |
| 6 — Historical Collection | PARTIAL | Historical source records and recovery mechanisms are preserved. New historical acquisition and complete recovery acceptance are not established by this Collector-only validation. |
| 7 — Data Validation | PARTIAL | Collector validation, sanitization, and rejection regression tests pass. Full live-source and downstream quality gates have not been re-executed. |
| 8 — Deduplication & Identity | PARTIAL | Collector source identities and source locks are covered by code/tests. Warehouse canonical identity and shared-source reconciliation remain WS02 work. |
| 9 — Opportunity Lifecycle | PARTIAL | Collection-side lifecycle fields exist; end-to-end freshness/availability outcomes require warehouse and consumer verification. |
| 10 — Error Handling & Recovery | PARTIAL | Bounded recovery/locking and resilience tests exist. The Forasna, NTI, and EgyIncs `jobs` failures remain pending root-cause work; no acceptance retry occurred. |
| 11 — Bronze Integration | PARTIAL | Existing Bronze/history is preserved and Collector persistence paths are implemented. The latest integrated scheduled run did not pass all source gates; no database integration test was enabled in this isolated suite. |
| 12 — Security & Compliance | PARTIAL | Collector roles remain isolated; tests and targeted source/diff checks were run. Full live data classification is not performed by this Collector task. |
| 13 — Performance Optimization | PARTIAL | Bounded concurrency, locks, limits, and timeouts exist; no new live performance measurements were made. |
| 14 — Comprehensive Testing | PARTIAL | The direct coverage-report, CLI/config, and seven source-completeness set passed 230/230 in the offline Collector runtime. PostgreSQL integration tests were skipped by their opt-in guard; full source/live acceptance is outstanding. |
| 15 — Documentation & Git Delivery | PARTIAL | Phase evidence and version/runtime records are updated. Accepted checkpoint `c1a01bd` and unrelated changes are preserved; Phase 2 remains partial, so no phase delivery checkpoint was created. |

## Cross-workstream dependencies (open; not WS01 Phase 0/1 blockers)

- WS02 warehouse: read-only Gold/application impact classification, Bayt-only versus shared-source contribution assessment, stale materialization handling, and canonical identity reconciliation. Collector role privilege separation remains intact.
- WS03 ClickHouse: release/source-coverage reconciliation and any future publication acceptance after warehouse changes. Preserve the current accepted release until protected candidate gates pass.
- WS05 orchestration: reconcile downstream handoff/readiness compatibility with the final seven-source/eight-unit contract.
- Backend and frontend consumer workstreams: saved/application references, unavailable-opportunity behavior, source selectors/labels, and analytics compatibility. Their workstream identifiers are not established in the current WS01 evidence.

## Live acceptance evidence preserved

The last scheduled run recorded five successful live units, Bayt skipped, and failures for Forasna, NTI, and EgyIncs `jobs`; downstream readiness correctly withheld execution. `lp_course` checkpoint evidence existed; `jobs` checkpoint coverage did not. This task did not repeat the run, create bootstrap authorization, alter data, activate releases, or restart services. These failures remain open for WS01 Phases 2, 3, 5, and 10.

## Phase 0/1 regression issue

The first offline run had tests attempting to create the default user-state lock directory despite a read-only container root, and one legacy fixture assumed Wuzzuf IDs were numeric. The harness now directs lock files to the disposable `/tmp` mount; the invalid-numeric fixture now exercises Forasna's numeric source ID contract. No application lock behavior was changed. Corrected suite: 103 passed, 16 skipped, 0 failed under Python 3.12.14 / pytest 9.2.0.
