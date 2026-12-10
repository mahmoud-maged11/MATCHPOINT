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
