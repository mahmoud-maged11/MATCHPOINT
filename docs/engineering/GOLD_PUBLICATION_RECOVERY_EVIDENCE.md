# Gold publication recovery evidence

The accepted downstream run's prior Airflow validation XCom matches the
original workflow, runtime revision, and all five Bronze run IDs when decoded
with Airflow's serializer. All five Bronze runs remain completed and fresh.
The isolated PostgreSQL loader role passed the Gold schema contract check.
The 20 Gold tables contain 151,609 rows in total, including 14,143
opportunities and 14,181 source listings.

The current read-only Gold content fingerprint is
`70e8d8e292dc024cbaf953a0b041c8576dc0df63e583f484833f9821e89fcb8e`.
This was captured after dbt and is not a historical baseline. Prior
execution evidence recorded 37 table models and 512 passing tests.
The current scheduler contains no dbt run-results artifact in the checked
locations. PostgreSQL reported 151,609 inserts, zero updates and zero
deletes on the current Gold tables. These cumulative counters have no
post-dbt baseline and do not establish the absence of a replacement or
truncate. Commit timestamp tracking is off.

Forasna's zero Gold coverage is an accepted delivery limitation. Source
registry and eligibility policies remain unchanged.

On December 11, 2026, the operator explicitly accepted the verified current
snapshot as the new publication baseline. Recovery must recompute the
fingerprint under the warehouse lock and revalidate the five accepted
Bronze runs. This acceptance does not establish historical continuity
from dbt completion.
