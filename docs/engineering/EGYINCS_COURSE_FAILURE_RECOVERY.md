# EgyIncs request failure preservation and recovery

## Investigation findings

The failed Courses collection attempt in the existing full Airflow run finalized
as `failed` with `ConnectionError` and zero persisted observations. Its preceding
attempt also failed with `ConnectionError` and zero persisted observations. The
prior successful full Courses run remains complete with 317 records. The task
log backend is local, but the runner retained no Courses request stage, page
number, connection category, or page counters. The evidence therefore confirms
a transport error in the collector path, but does not establish whether it
occurred during the robots request, the first listing page, or a later page.
Zero Bronze observations do not prove that no records were accumulated in
memory: the CLI marked an exception failed without calling the normal
`persist_collection` path.

The bounded probe requested page 1 with `per_page=1`; a full run requests
`per_page=20` and traverses every page. Both use the same 30-second timeout,
GET-only status retry policy, and one `requests.Session` and `RateLimiter` per
collector process. Connection retries are configured as zero. The two Airflow
collector tasks can run concurrently, so Jobs and Courses can make requests to
the same host using independent two-second rate limiters. These differences are
possible contributors only; no evidence identifies page size, aggregate pacing,
concurrency, or connection establishment as the cause.

## Scoped behavior change

EgyIncs now emits an allowlisted request diagnostic containing stage, page,
exception type, connection category, and numeric traversal counters. It omits
exception text, URLs, response content, credentials, and session state. The
Airflow runner validates every emitted value before recording the event.

If a request fails after valid opportunities have been collected, the collector
returns those opportunities with `source_error`. The normal CLI persists them
as a finalized `partial` Bronze run and returns the existing blocking exit
status. A failure before any valid opportunity remains a failed run. Neither
outcome can satisfy the strict v4 gate. Incremental runs remain unverified and
cannot advance their checkpoint after incomplete traversal. The existing full
Jobs-only optional company authorization behavior is unchanged. No retry or
shared HTTP client change is introduced.

## Recovery strategy

Do not rerun the full DAG or recollect successful units. Allow the current Jobs
task to finish and retain its result. For any later Courses recovery, execute
only the Courses task after Jobs is terminal, using the existing DAG run and
its normal gate/handoff descendants. This serializes the two same-host source
tasks and changes the execution method without bypassing the gate. Full source
exhaustion and finalized persistence are still required.

Keep the 20-record page size and two-second delay for that controlled run unless
the new diagnostics show a response-size timeout or explicit throttling. A
smaller page size reduces response size but creates more requests; increasing
the delay reduces request rate but extends the run. Neither adjustment is
currently evidence-backed. Do not add connection retries until the stage and
category establish which request failed and whether a bounded retry is
appropriate. Any future recovery command must verify the existing DAG run,
preserve Jobs and the three previously successful units, and clear only the
failed Courses task and strict-gate descendants after their state is terminal.

No external request, task clear, database modification, or runtime deployment
was performed as part of this investigation and local implementation.
