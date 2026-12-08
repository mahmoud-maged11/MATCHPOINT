# WS01 Phase 2 — Source Coverage Evidence

Status: **PARTIAL**. This record distinguishes supported-source implementation and bounded evidence from exhaustive source coverage. Existing 8/8 bounded checks are retained; a controlled follow-up exercised up to two pages and eight accepted records per unit where a sanitized summary was returned. No database query, Airflow execution, or release operation was performed.

## Supported Collector scope

The active Collector contract contains seven sources and eight collection units (EgyIncs `jobs` and `lp_course` are separate). The Phase 1 isolated test result validates source registration, source construction, supported modes, limits, and identities. Source-specific completeness suites validate bounded stopping, pagination exhaustion, repeated/empty page handling, failure preservation, and partial-result semantics. Historical source-specific test/live evidence below is reused; unchanged suites were not rerun.

| Source/unit | Existing coverage implementation and evidence | Coverage limitation / remaining acceptance |
|---|---|---|
| Wuzzuf | API collector; full-load and completeness suites; historical handover records 4,852 source listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Handover explicitly says source-wide coverage is incomplete; historical row count is not proof of current coverage. |
| Forasna | `rel=next` pagination, duplicate and repeated-page handling; 55 source-specific tests recorded; historical bounded live sample of 30 opportunities across two search pages. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/2 pages). | These samples are bounded. Disclosed salary, remote/freelance classification, and source-to-Bronze integration remain open. The prior scheduled failure remains preserved under extraction reliability/recovery. |
| EgyIncs `jobs` | API pagination metadata, duplicate handling, classification; 75 source-specific tests recorded; historical bounded sample of 20 records across three API pages. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/1 page). | Reconciliation identities and changing/out-of-range pagination remain uncertified. The prior scheduled `jobs` failure remains preserved under extraction reliability/recovery; no new bootstrap or retry was created during this phase. |
| EgyIncs `lp_course` | Separate endpoint scope with independent checkpoint contract and completeness tests. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Historical bounded evidence does not certify exhaustive course coverage or resolve cross-layer coverage. |
| ITIDA | Program/event discovery, pagination, duplicate-event handling, and partial-result tests exist; historical handover records 515 listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Unresolved discovery pages are documented in the handover; full source-page coverage is not certified. |
| NTI | Three initiatives are discovered and reported separately in `stats.initiative_results`, including discovered/processed counts, fetched pages, issues, and terminal reason. Historical 66 source-specific tests cover exhaustion and partial failures. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/2 pages). | Full category/center coverage and resumable collection remain open. The prior scheduled failure remains preserved under extraction reliability/recovery. |
| Devpost | API completeness tests cover pagination, page/filter failures, duplicate pages, status handling, and partial results; a historical sample contains 20 unique online hackathons. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | API filter semantics and complete result coverage are not certified. |
| UN Volunteers | API completeness tests cover pagination totals, changing/contradictory totals, repeated pages, malformed records, and bounded stopping; historical handover records 57 listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | The historical count and bounded check do not certify current source-wide coverage. |

Historical record/sample counts above are evidence from existing handover material, not fresh database results. They do not claim completeness or current availability.

## Discovery contracts and controlled follow-up

### Current acceptance boundary

The previously accepted 230 Collector tests and bounded live summaries remain valid. A controlled, non-persistent Devpost detail probe in the dedicated Collector runtime observed 30 accepted and one rejected record. The rejection category was `missing_description`, which the mapper explicitly treats as an incomplete source record. The detail-mapping rejection path already returns before acceptance; one new focused regression passed and the affected module passed 83 tests. A separate listing-only traversal followed the API's reported pagination: open 60/60 records across seven pages and upcoming 100/100 across 12 pages, with zero duplicate or invalid IDs and no total/per-page changes during traversal. This establishes exhaustion of the two declared **listing** scopes for that observed API snapshot. Detail extraction remains bounded; source-wide and permanent completeness are not implied. No production checkpoint or Bronze data was changed during this review.

The following are the active implementation boundaries reviewed for Phase 2. “Exhausted” means only that the source's pagination signal ended for the requested filters; it does not establish global or permanent source completeness.

| Unit | Discovery/categories and filters | Pagination and stop semantics | Coverage guarantee |
|---|---|---|---|
| Wuzzuf | JSON API; mapper and active/eligible record validation apply after listing retrieval. | Offset paging; empty page is source exhaustion; requested page/job bounds stop with `requested_limit`; request/parse errors remain distinct. | Exhaustion is relative to the API query and current source response. |
| Forasna | HTML search listing with source-provided result links and listing eligibility checks. | Follows `rel=next`; tracks visited pages and repeated items; missing next link ends the declared search, while configured page/job limits remain bounded. | Next-link exhaustion does not certify undisclosed filters or inaccessible result pages. |
| EgyIncs `jobs`, `lp_course` | Separate REST endpoint scopes with independent query parameters and contracts. | Uses page/total metadata; validates inconsistent empty pages, repeated page fingerprints, and request/parse failures; each endpoint reports separately. | Endpoint exhaustion is scoped; changing/out-of-range totals remain a known limit. |
| ITIDA | Programs and events are discovered and reported as separate scopes; event listing preserves ASP.NET page/session state. | Scoped page traversal, link validation and overlap tracking; no-link/pagination inconsistency is not silently reported as successful exhaustion; requested limits are explicit. | Program/event counters establish observed scope only; unresolved pages remain uncertified. |
| NTI | Three declared initiatives (`hire_ready`, `upskilling`, `creativa`) discovered and tracked independently; course/track links are validated before detail collection. | Per-initiative discovery and listing bounds; each scope retains discovered/processed counts, issues and terminal reason. | Empty/not-started initiatives and cap-stopped categories are not evidence of full center/category coverage. |
| Devpost | API status filters are `open` and `upcoming`; records are checked against the requested status. | Separate pagination state per status; provider totals and changes are compared; duplicate pages and page/filter errors become anomalies or incomplete outcomes. | Does not cover closed statuses by design; live extended follow-up did not provide a sanitized summary, so the prior bounded result is retained without inference. |
| UN Volunteers | API listing pages plus per-record details; active/status and record-contract filtering is applied. | Skip/limit pagination; compares reported totals, tracks repeated/overlapping pages and stops at explicit page/job bounds. | Provider totals can change; a reported total is evidence, not proof all records were fetched. |

Controlled follow-up on 2026-12-04 used the dedicated Collector image, current source read-only mounted, no database/persistent output, and per-unit caps (up to two pages; page size five and at most eight accepted records for the deeper units). Safe results: Wuzzuf 2 accepted / requested limit; Forasna 2 / requested limit; EgyIncs jobs 8 across 2 pages / requested limit; EgyIncs lp_course 8 across 2 pages / requested limit; ITIDA 8 total (4 programs, 4 events) / requested limit; NTI 8 total across the three initiative reports / requested limit; UN Volunteers 2 accepted across 2 pages / requested limit. Devpost's extended attempt yielded no allowlisted summary and is unverified here. These are bounded observations, not coverage certification. The NTI robots endpoint returned HTTP 404 in its reported counter while the bounded request completed; no access restriction was bypassed and no exhaustion is inferred from that value.

Further capped pass on 2026-12-04 expanded accepted-record bounds to 30 and page bounds to 10 (page size 10, source clients retained their configured robots/rate-limit behavior). Safe outcomes recovered from the running container logs: Wuzzuf 30/0 accepted/rejected; Forasna 30/0; EgyIncs jobs 30 across 3 pages and lp_course 30 across 3 pages (both `requested_limit`); ITIDA programs 11 and `source_exhausted`, events 19 and `requested_limit`; NTI reported all three initiatives (hire_ready 2, upskilling 16, creativa 12), each bounded; Devpost 30 accepted / 1 rejected with open 17 and upcoming 13, both bounded at 2 pages. A separate corrected single-unit Devpost run returned 20 accepted / 1 rejected and both scopes again bounded at 2 pages (open 12, upcoming 8). The prior 8/8 UN Volunteers checks remain the live evidence; one reported 190 total and two-page bounded stop. No follow-up source request was made during log inspection.

The multi-unit probe exceeded the command's initial wait window, and its session output was not retained by the first wrapper. The container remained active and seven allowlisted summaries were later recovered. A subsequent parser-validated PowerShell 5.1 inspection reported outer/embedded parse counts 0/0, but the container log read returned one Docker error and no lines; the container was not restarted. An early sanitizer counted 18 scope-field findings as property errors because its scope allowlist was incomplete; raw logs were never displayed. These findings are not source failures. The separate Devpost run above resolves the missing-summary question with a bounded result.

The CLI coverage report is opt-in and emits only allowlisted numeric counters, known scope names, validated terminal reasons and limits. It explicitly distinguishes `bounded`, `exhausted_in_declared_scope`, `incomplete`, `not_started`, and `unverified`; a top-level collection `completed` status alone must not be treated as source coverage.

## Reproducible bounded live check

Runtime: `matchpoint-phase2-airflow:runtime-v3`, `/opt/collectors-venv/bin/python`, current worktree mounted read-only at `/workspace`, `MATCHPOINT_LOCK_DIR` set to disposable `/tmp/matchpoint-locks`. No credentials, database volumes, Airflow runtime, or persistent output path were mounted. The external source requests were bounded and their raw logs/results were not emitted.

```text
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source wuzzuf --mode api --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source forasna --mode live --max-jobs 3 --max-pages 2
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source egyincs --mode api --endpoint jobs --max-jobs 3 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source egyincs --mode api --endpoint lp_course --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source itida --mode live --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source nti --mode live --max-jobs 3 --max-pages 2
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source devpost --mode api --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source un_volunteers --mode api --max-jobs 1 --max-pages 1
```

All eight calls returned `completed` / `requested_limit`; Forasna, NTI, and EgyIncs `jobs` each accepted 3 with 0 rejected, and the other five units each accepted 1 with 0 rejected. Only allowlisted summary fields were retained; generated run UUIDs and listing data were discarded.

## Live acceptance evidence and phase ownership

The latest recorded scheduled run completed five of eight live units, excluded Bayt, and failed Forasna, NTI, and EgyIncs `jobs`. That evidence is preserved in [MP-P3-001](../troubleshooting/MP-P3-001.md). Separate one-shot, no-persistence checks on 2026-12-04 succeeded for all eight units within their record/page bounds. This confirms current bounded reachability, but does not replace or erase the scheduled failure, explain its original stage, or certify source-wide category/page coverage. The scheduled failures remain mapped to WS01 Phase 3 (Extraction Reliability) and Phase 10 (Error Handling & Recovery); missing EgyIncs `jobs` checkpoint coverage remains a Phase 5 requirement.

## Live listing coverage update - 2026-12-06

Status: PARTIAL - 6 of 8 collection units verified; 1 completed segmented traversal with limitation; 1 deferred.

This update supersedes earlier coverage limitations only where new evidence is explicitly recorded. Historical bounded tests and scheduled failures remain preserved.

### Verified listing coverage

| Unit | Observed coverage | Result |
|---|---|---|
| Devpost | Open: 67 records / 8 pages. Upcoming: 91 records / 11 pages. | PASS |
| NTI | 294 unique course identities across 34 listing pages and three initiatives. | PASS |
| ITIDA | 11 supported programs; 510 unique event links across 85 pages. | PASS |
| EgyIncs lp_course | 317 records across 4 API pages. | PASS |
| Forasna | 2631 unique job identities across 132 pages. | PASS |

### Source-specific evidence

- Devpost: zero duplicate or invalid identities within each status scope; no pagination metadata changes or status mismatches. Cross-status identity overlap was not independently verified. The affected regression module passed 83 tests.
- NTI: creativa 210, hire_ready 26, upskilling 58. Zero duplicate identities, invalid links, empty listing pages or identity conflicts. 89 records were marked closed; the remaining 205 were not marked closed. Robots HTTP 404 was handled by the existing source policy.
- ITIDA: 11 supported programs, zero unsupported programs, 510 unique event links, zero duplicate or invalid links, zero empty event pages. ASP.NET pagination reached its observed terminal boundary.
- EgyIncs lp_course: 317/317 listing records, 4/4 pages, no observed duplicate or invalid identities or pagination inconsistencies. This was a listing diagnostic, not full production extraction acceptance.
- Forasna: 2631/2631 unique discovered identities, zero duplicates, invalid links, empty pages, repeated pages or request errors. Source-provided pagination ended successfully.

### Remaining coverage blockers

- EgyIncs jobs: initial listing probe fetched 4200 of 8220 reported records before a ConnectionError. No duplicate or invalid identities were observed within the completed segment.
- EgyIncs diagnostic initialization failed when page_size=100 was passed to the constructor. The constructor explicitly permits page sizes from 1 to 20. This is a diagnostic configuration error, not a confirmed production scraper defect.
- EgyIncs jobs: the remaining segment completed successfully using page_size=20, reaching page 411 with 4020 unique IDs within that segment. Cross-segment identity overlap and snapshot consistency remain unverified.
- Wuzzuf: extended listing coverage completed successfully with 4888 unique IDs across 245 pages and observed pagination exhaustion within the declared API scope.
- UN Volunteers: the previously used API returned HTTP 404 and the public opportunity portal was observed as unavailable. The underlying provider-side cause is unverified. Final source disposition remains deferred pending revalidation before the delivery deadline.

### Runtime and safety

- Dedicated runtime: matchpoint-phase2-airflow:runtime-v3.
- Interpreter: /opt/collectors-venv/bin/python.
- Read-only source mount and disposable temporary storage.
- Sanitized diagnostic counters only.
- No production database writes, checkpoint mutations or release activation.
- No access-policy bypass.
- No unnecessary repetition of successful source tests.

### Acceptance boundary

The five passing units demonstrate observed listing discovery and pagination coverage within their declared scopes.

These results do not certify complete detail extraction, global source completeness, incremental checkpoint correctness, Bronze reconciliation or downstream publication.

WS01 Phase 2 remains PARTIAL until remaining coverage evidence and authorized exceptions are reconciled.

### Wuzzuf and EgyIncs Jobs final traversal evidence

This update supersedes the earlier in-progress status for these two units.

#### Wuzzuf

- Status: VERIFIED within the declared active-listing API scope.
- Pages fetched: 245.
- Listing observations: 4,888.
- Unique IDs: 4,888.
- Duplicate IDs: 0.
- Invalid IDs: 0.
- Repeated pages: 0.
- Pagination exhausted: true.
- Terminal page: short.
- Collection error: none.
- Independent provider total: unavailable.
- Acceptance boundary: verified query exhaustion, not independent provider-wide completeness.

#### EgyIncs Jobs

- Status: COMPLETED SEGMENTED TRAVERSAL WITH LIMITATION.
- Provider-reported total: 8,220.
- Initial segment: 4,200 observations across 42 pages at page size 100.
- Initial interruption: ConnectionError.
- Resume constructor requires page_size between 1 and 20.
- Corrected resume: pages 211 through 411 at page size 20.
- Remaining pages fetched: 201 of 201.
- Remaining observations: 4,020.
- Unique IDs within remaining segment: 4,020.
- Duplicate IDs within remaining segment: 0.
- Invalid IDs: 0.
- Connection retries: 0.
- Metadata changes within remaining segment: false.
- Unexpected page sizes: none.
- Last successful page: 411.
- Remaining segment verified: true.
- Combined listing observations: 8,220 of 8,220 reported.
- Combined numerical coverage: 100 percent.

The initial segment IDs were not retained for cross-segment comparison.
Therefore, global ID uniqueness and a single consistent source snapshot
cannot be certified. Combined observations must not be represented as
8,220 independently verified unique opportunities.

The initial ConnectionError root cause remains unconfirmed.
The resume constructor validation issue was corrected in the diagnostic
harness without changing production scraper behavior.

### Consolidated live listing coverage checkpoint

| Collection unit | Listing observations | Coverage status |
| --- | ---: | --- |
| Wuzzuf | 4888 | VERIFIED |
| Forasna | 2631 | VERIFIED |
| EgyIncs Courses | 317 | VERIFIED |
| ITIDA | 521 | VERIFIED |
| NTI | 294 | VERIFIED |
| Devpost | 158 | VERIFIED |
| EgyIncs Jobs | 8220 | SEGMENTED WITH LIMITATION |
| UN Volunteers | N/A | DEFERRED |

- Active collection units: 8.
- Verified scoped listing coverage: 6 of 8 (75 percent).
- Completed segmented traversal with limitation: 1 of 8.
- Verified or completed traversal: 7 of 8 (87.5 percent).
- Deferred units: 1 of 8.
- Combined listing observations: 17,029.
- UN Volunteers availability reassessment: 2026-12-11.
- Bayt remains excluded from active collection.

These figures describe listing discovery observations, not persisted Bronze
records, accepted extraction results, or deduplicated canonical opportunities.

The 87.5 percent figure describes collection-unit traversal progress,
not overall Phase 02 completion.

WS01 Phase 02 remains PARTIAL pending formal acceptance of the EgyIncs Jobs
cross-segment limitation, resolution of the deferred UN Volunteers unit,
and remaining phase-level delivery gates.

No redundant source traversal is required unless a specific acceptance
criterion cannot be satisfied using existing evidence.


## Phase 2 exit criteria still open

- Certify source discovery/category/page coverage from approved source evidence, including ITIDA pages, NTI centers/categories, and source-specific pagination/filter semantics.
- Complete page/record coverage only where source totals and access policy permit it; current accepted-record runs are capped and most reports therefore remain `bounded`.
- Preserve the distinction between a source's own access/total limitations and a Collector defect; the NTI robots 404 is handled as an absent robots document by current code, but this run did not independently establish the source's broader policy.
- Reconcile bounded limits with each source's legitimate access policy and document where a source cannot provide exhaustive totals.
- Complete the authorized live coverage acceptance without replacing the recorded failed run or treating partial output as exhaustive.
- Complete downstream coverage reconciliation only in its owner workstream; it is not required to finish Collector-only code changes.

No unchanged source tests were repeated. The focused coverage-report, CLI/config, and seven source-completeness suites passed 230/230 in the dedicated offline Collector runtime. Phase 1 evidence remains 103 passed, 16 integration-gated skips, and 0 failures.
