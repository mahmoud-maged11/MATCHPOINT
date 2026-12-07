# WS01-P01 source coverage and extraction (2026-12-07)

Status: **bounded live extraction passed for all seven units; final phase review and Git delivery pending**. Section 21 status fields are tracked in the [phase ledger](PHASE_ACCEPTANCE_LEDGER.md).

The prerequisite WS01-P00 record reports 132 focused tests and 11/11 isolated PostgreSQL scenarios. This worktree starts at merged Main commit `da54f84ee1f1c8420c821da25c5fc63a13e50cfa`, so the prerequisite is satisfied. Its database evidence is reused; no new database was provisioned for this phase.

| Unit | Classification | Current evidence and remaining acceptance |
| --- | --- | --- |
| Wuzzuf Jobs | ADAPT | Live 2 records/1 page and 21 records/2 pages; requested limit; required fields present. |
| Forasna Jobs | ADAPT | Live 2 records/1 page and 21 records/2 pages; requested limit; required fields present. |
| EgyIncs Jobs | ADAPT | Live 2 records/1 page and 21 records/2 pages; requested limit; required fields present. |
| EgyIncs Courses | ADAPT | Live 2 records/1 page and 21 records/2 pages; requested limit; required fields present. |
| ITIDA Programs & Events | ADAPT | Live 2 records/1 event page and 20 records/2 event pages; requested limit, required fields present, zero unsupported after category expansion. Eight newly mapped program pages were individually validated live: 2 training, 6 grants. Nine informational pages were explicitly excluded. |
| NTI Training Programs | ADAPT | Initial live 2 records/1 listing page passed. Earlier traversal attempts failed with `ConnectTimeout`; final current-code traversal passed: 20 records/3 listing pages, zero missing required fields, invalid records or unsupported content; requested limit; exit 0. |
| Devpost Hackathons | ADAPT | Live 2 records/2 listing pages and 21 records/4 listing pages; requested limit; required fields present. One malformed record was counted on the larger run, so it remains partial. |

The operational CLI previously reported `source_exhausted` on every successful persistence, including bounded runs. Every active collector now sets a stop reason. The CLI persists `partial` unless exhaustion is proved; invalid mapped records convert a nominal exhaustion result to `parsing_error`. The runner's sanitized reason allowlist includes `repeated_page` and `unsupported_record`. ITIDA counts unsupported program links and unsupported detail categories, so they cannot silently produce a completed run. Bronze status and downstream partial-run guards remain unchanged.

Verification performed: a dedicated ignored `.venv` installed the repository's pinned scraper dependencies. **376 focused Python tests passed** after the final mapping and migration. Python compilation and `git diff --check` passed. A scoped high-confidence credential-pattern scan found no matches. Bounded live extraction was executed for all seven units through actual collectors with source policy and rate limits active. These samples prove live extraction and bounded pagination, not complete historical source coverage. No live source records were persisted. The public ITIDA listing initially had 17 unrecognized links; 8 program-like pages now map to training or the new grant type, and 9 informational pages are explicitly out of scope. Unknown future program links remain counted as unsupported.

The grant type was added to the model, source mapper, PostgreSQL constraint through migration 008, dbt accepted-value lists, and backend profile validator. A focused real PostgreSQL acceptance against the verified disposable WS01-P00 container passed partial and completed Bronze persistence with grant data. A selected dbt staging run and its non-relationship value tests passed against that database. The unrelated relationship tests initially selected by dbt failed because their other models were intentionally not built; they were excluded from the focused value check. One focused backend grant validator test passed in the cached .NET SDK container. The first network-disabled .NET attempt failed at NuGet restore; the network-enabled retry passed. No production database or accepted analytical release was touched.



## Scope, provenance and implementation

- Workstream: WS01 Data Collection; phase P01 Source Coverage and Extraction. Branch: `feature/ws01-p01-source-coverage-extraction`.
- Baseline: merged main commit above (PR #15). Existing collectors were adapted rather than rewritten. NTI legacy implementation: `96660b1` (Implement NTI training collector with dynamic course discovery), tested in a separate detached worktree.
- Active units are the seven listed above. Bayt, UN Volunteers and AMIDEAST are retired from active collection; historical data and identities must be preserved.
- Collector changes cover extraction, pagination/termination evidence and unsupported content. CLI and Airflow runner propagate accurate stop reasons. Grant compatibility spans the Python model, ITIDA mapper, migration `008_allow_grant_opportunity_type.sql`, dbt schemas and backend validator.
- Data flow: permitted public source -> HTTP client/rate limiter -> discovery/listing/detail extraction -> mapper and Opportunity validation -> CLI/Bronze persistence (not invoked by bounded live harness) -> downstream dbt and serving layers.

## Technologies and execution environment

Windows 11, PowerShell 5.1, Python isolated `.venv` with pinned repository dependencies, Requests Session/urllib3 retry policy, BeautifulSoup/lxml, Git worktrees, Docker Desktop, PostgreSQL, dbt and cached .NET SDK. Chrome DevTools was used for connectivity diagnosis. Exact dependency versions were not independently captured in the final manual session; consult repository manifests rather than inferring versions.

## Problems, diagnosis and resolutions

| Problem | Evidence / cause | Resolution and verification |
| --- | --- | --- |
| False source exhaustion | CLI reported exhaustion for successful bounded runs | Explicit collector stop reasons; partial persistence unless exhaustion is proved; focused regression and Bronze checks reported above |
| ITIDA coverage gaps | 17 unrecognized links; unsupported programs could be silently dropped | Map eight relevant programs, exclude nine informational pages explicitly, count unknown content; live checks passed |
| Grant contract mismatch | Existing PostgreSQL constraint did not accept grant | Additive migration 008 and coordinated model/dbt/backend changes; isolated persistence and focused tests passed |
| dbt relationship test failures | Referenced models intentionally not built in scoped run | Restrict evidence to selected staging/value tests; full relationship suite remains unverified here |
| .NET restore failure | Network-disabled SDK run could not restore NuGet packages | Network-enabled retry passed focused validator test |
| NTI ConnectTimeout | Windows TCP, Requests, curl and isolated Docker TCP probes failed; Chrome reached the same public endpoint using HTTP/1.1; Windows static proxy/PAC absent | Compared legacy and current code; both eventually completed bounded traversal. No connection code change justified. Intermittent connectivity is suspected, exact root cause unconfirmed |
| Legacy test command syntax | PowerShell 5.1 quoting broke Python inline command before execution | Used a literal here-string piped to Python stdin; legacy test passed |
| Weak live harness acceptance | Successful execution alone returned exit 0 even with empty or incomplete results | Added explicit rejection for empty collection, missing fields, invalid stop reason and unsupported content; NTI-specific count/page/invalid checks. Eight mock guard scenarios passed; actual NTI harness passed afterward |

## NTI investigation and final evidence

The legacy worktree at `96660b1` used the same Python environment and returned 20 records. Git comparisons found unchanged shared HTTP client, BaseScraper, configuration defaults, mapper and rate limiter; NTI changes added six lines for termination evidence. Source configuration changes did not alter NTI settings. Model changes added grant and removed inactive type entries; browser-client changes are not used by NTI. A subsequent current-code run initially timed out, then a request-tracked run completed: 28 requests, 27 HTTP 200 responses and the expected handled robots.txt 404. No Playwright fallback, proxy bypass, security changes or rollback was introduced.

Final command from the phase worktree:

```powershell
& ".\.venv\Scripts\python.exe" -m tools.ws01_p01_live nti_traversal
```

Final observed output:

```json
{"unit":"nti_traversal","status":"ok","count":20,"stop_reason":"requested_limit","missing_required":0,"listing_pages":3,"invalid":0,"unsupported":0,"acceptance_failures":[]}
```

Exit code: 0. The preceding tracked run discovered 31 courses across three discovery and three listing pages, fetched 20 details and one career detail, accepted 20 (Hire Ready 2, Upskilling 16, Creativa 2), with zero duplicates/unavailable/invalid; 18 closed and two unknown. These are extraction results, not 20 currently open opportunities.

## Acceptance guard verification

Eight manual mock scenarios passed: valid collection, empty collection, missing required fields, source error, incomplete traversal, invalid records, unsupported content and insufficient count. Syntax validation and `git diff --check` passed after the guard patch. The mock checks were executed via stdin and are not yet a committed regression test. The guard is not a substitute for live evidence. Other sources retain their earlier bounded evidence; they were not rerun after the harness-only change. Devpost's malformed record remains a documented partial-data limitation. The seven larger samples total 145 records, not a unique or full-source dataset.

## Security, limitations and delivery

- No live source data was written to Bronze by these bounded checks. No production database, accepted release, or existing Docker service was modified. The focused isolated grant persistence evidence remains separate.
- Diagnostics were restricted to public paths, status codes, counts and exception types in the manual tracked run. Earlier scoped scan passed; final staged security review remains pending.
- Full source exhaustion, complete historical coverage, recovery, full deduplication and end-to-end collection persistence are not certified by P01. Full operational collection acceptance belongs to WS01-P05 after P02-P04. NTI intermittent connectivity remains a known risk; no permanent network fix is claimed.
- Git delivery: no phase commit, push, PR, merge or remote verification evidenced yet. Final affected-test review, security scan, scoped commit, push, compatibility checks, protected PR merge and post-merge verification remain required.
- Next handoff: WS01-P02 Data Contracts and Validation, only after eligible P01 delivery. Preserve grant compatibility, stop reasons, active source scope and known limitations.

## Mandatory phase documentation policy

Every phase across the ten workstreams must maintain an individual English engineering checkpoint covering scope, baseline/provenance, implementation, tools and verified versions, architecture/data flow, problems and confirmed versus suspected causes, resolutions and rejected approaches, reproducible tests and evidence, security/data integrity, decisions, limitations, delivery metadata and next-phase handoff. Update the central ledger as well. Never claim unverified results or expose secrets.

## Final regression and security evidence

- Permanent acceptance regression suite:
  `tests/test_ws01_p01_live_acceptance.py`.
- All nine offline regression cases passed in 0.33 seconds.
- Regression process exit code: 0.
- NTI bounded traversal now explicitly requires `requested_limit`.
- Existing successful NTI live evidence satisfies the stricter guard.
- Syntax validation and Git diff checks passed.
- Pytest emitted a non-blocking cache permission warning
  (Windows access denied). Test execution was successful.
- No permission changes or unnecessary live reruns were performed.
- The earlier scoped security scan covered 32/32 files.
- One pre-existing password literal was classified as a unit-test
  fixture based on its unchanged content and test usage.
- No new credential candidates or scan errors were detected.
- No secret values were printed.
- Final changed-file security review: PASSED_SCOPED.
- All three affected files were scanned successfully.
- Zero new credential candidates and zero scan errors.
- Security scan exit code: 0.
- Git delivery remains pending.
