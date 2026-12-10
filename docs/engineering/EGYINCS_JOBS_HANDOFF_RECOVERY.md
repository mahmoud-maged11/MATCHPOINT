# EgyIncs Jobs handoff recovery

The CLI at ea4af79 unpacked the Bronze persistence result after constructing
the collection summary. Bronze's nested counters replaced the assembled
counters, removing traversal evidence needed by the Airflow runner. The
recorded attempt summary had completed status and source exhaustion. Its
original JSON was not retained.

An offline replay evaluated the historical and corrected CLI summary
expressions with the recorded Bronze totals (8,246 received, 8,245 accepted,
one rejected) and traversal proof (8,247 fetched, one duplicate, zero
unpublished). The runner rejected the historical output and accepted the
corrected output. It rejected each of five variants missing a required
traversal counter. Eight assertions passed. This replay uses reconstructed
inputs and does not execute the collector.

Both targeted pytest cases passed with exit code 0 in a disposable,
offline container with read-only source mounts. The container verified
that the CLI, Bronze, EgyIncs and ITIDA modules resolved under
`/tmp/current`. These tests establish offline behavior only.

## Proposed recovery adapter

Use an explicitly authorized recovery operation for the existing Jobs task
instance. An adapter on that task's normal execution path would accept a
single approved DAG run, task ID, prior attempt number and Bronze UUID. Before
returning any result, verify the attempt-to-UUID link against trusted evidence
from that task, verify the runtime and contract versions, and read the
finalized Bronze run and its rejection proof in one read-only transaction.
Reconcile observations and rejects with the persisted counters, verify the
allowlisted rejection reason and both limits, and enforce the normal
freshness requirements without changing timestamps.

Use the same runner predicate and the existing v4 gate. A successful adapter
invocation would return its validated result through Airflow's normal task
execution and XCom path. Missing, stale or inconsistent evidence must fail
closed. The existing snapshot recovery command finalizes persistence and
does not supply this task result. The adapter must be implemented and tested
before clearing any task, including tests for wrong attempts, stale evidence,
conflicting UUIDs and replay of the exact completed attempt. The three
previously successful task results must pass the original gate checks at the
time of recovery.

Run Courses separately from any live Jobs traversal. Only gate and handoff
descendants should be eligible to resume after both task results satisfy the
existing contract.
