# Full Jobs optional company enrichment

Organization is optional in Opportunity and nullable in Bronze. Company lookup is
an enrichment after required listing mapping. Full Jobs collection may retain a
valid listing when that optional endpoint returns HTTP 401/403. Access restrictions
are respected: the first denial disables further uncached company requests for the
run, and the existing sanitized HTTP status diagnostic remains visible.

The exception is enabled only by the full Jobs CLI path. Listing/pagination
HTTP failures, unexpected company failures, source exhaustion, invalid-record
limits, persistence finalization and the strict v4 downstream gate remain unchanged.
Incremental mode retains its deferred-record blocking/checkpoint safeguards.

Each affected listing carries company_enrichment_status=authorization_unavailable.
A missing organization stays null unless Bronze already knows an organization for
the exact same source listing identity and company ID. Retention is resolved before
content hashing. The raw observation retains its actual missing organization;
canonical history records the retained-value origin. No existing history is edited.
New collection observations and last-seen timestamps use the normal writer contract;
original first-seen timestamps and prior collection-run states are not rewritten.

Validation: 172 affected regression cases passed offline with a read-only root and
source mount, no networking, verified current-code imports and exact staged hashes.
Coverage includes 401/403 denial, one authorization request per full run, repeated
full collection, matching and mismatching listing/company identities, null values,
truthful raw observations, listing authorization failure, incremental behavior,
persistence counters, rejection thresholds and unchanged downstream gate checks.

Courses evidence is a ConnectionError before durable rows, without a retained
request stage/cause. It does not justify a shared HTTP-policy change. Any necessary
connectivity test must be bounded and executed locally by the user.

Selective recovery must remain within the existing failed DAG run, preserve the
three successful task states/XCom/UUIDs, and pass independent freshness and runtime
compatibility checks. No task clearing or live recovery is authorized through Codex.
No claim of live source success or operational acceptance is made by offline tests.

## Exact-run recovery tooling

The local wrapper Invoke-EgyincsSelectiveRecovery.ps1 is pinned to the failed
full v4 run f2395e2d2acd468aa10d68d69d5bc5d7. CheckOnly performs no source requests
or clearing. The user-executed path first checks prerequisites, then performs a
robots GET and at most one Courses listing-page GET using per_page=1. Failure
stops before task clearing. It does not change the shared HTTP retry policy.

The compatibility JSON pins all 243 packaged runtime file hashes from the
successful-unit runtime, allowing only the three reviewed/tested EgyIncs-specific
source changes. It pins the existing successful UUIDs and XCom hashes. The checker
verifies completed/finalized, source/scope, contract/hash version, counts,
observations, freshness (72 hours), versionless DAG bundle and exact DAG version.
Gate and all DAG code must remain byte-identical. No XCom evidence is fabricated.

Airflow 3.3.2 tasks-clear CLI has no exact-run selector. The user-only execute
path therefore uses the installed supported clear_task_instances API with the
five exact TIs belonging to this existing run: EgyIncs Jobs, Courses, gate,
prepare_downstream and trigger_downstream. It never includes the three successful
tasks and checks their states/XCom again before commit. A one-time marker and
transaction lock prevent automatic reclearing after restart or uncertain outcome.
It queues the existing DAG run through the supported Airflow API; it never creates
a new DAG run or changes Bronze statuses. The normal gate automatically triggers
the existing downstream pipeline after successful recovery.

Four offline recovery-planner cases and three Windows PowerShell 5.1 mocked
wrapper scenarios passed. CheckOnly starts no process in the mocked tests; failed
connectivity performs no clear; successful mock execution clears once then resumes
the existing monitor. Actual task clearing/live recovery is user-only. Runtime
prerequisite checks must pass after deployment before the local command is issued.

Runtime export note: git archive emits CRLF bytes for the three edited Python
files in this Windows repository, while git show emits LF. Their normalized
content and AST are unchanged. The compatibility proof pins the exact exported
bytes verified in runtime archive ea4af7993fa68c2a8daa530993e19b419a2de7e2;
it does not relax the runtime byte-hash comparison. All 240 other packaged files
must continue to match the successful-unit baseline exactly.
