# ITIDA bounded connection recovery acceptance

The recovery accepts only requests.ConnectionError containing an exact urllib3
MaxRetryError with a NewConnectionError reason. This is a connection establishment
failure before the HTTP request was sent. The same payload, cookies and ASP.NET
state are retained for one additional attempt, through the existing rate limiter.
Other connection failures, read failures, TLS/proxy failures and uncertain delivery
remain blocking. There is no session reconstruction or blanket POST retry.
The shared HTTP client policy is unchanged.

CLI entry-point mode now returns exit 2 for a finalized partial run. Programmatic
main() callers retain the opportunity-list result. Bronze partial evidence and
Airflow completed-run requirements remain unchanged.

Validation: 124 affected tests passed, followed by 2 corrected fixture cases:
126 total passing cases. Exact staged SHA-256 comparisons, same-container imports
for collector/CLI/HTTP/Bronze/runner/gate, and duplicate-test guards passed.
The tests ran with no network and a read-only root/source mount.

Security review: manual diff review plus automated credential-pattern and
sensitive-output checks; Bandit is unavailable in the established environment.
This is not a complete SAST assessment. Diagnostics emit no payloads, URLs or
exception messages. The protocol validator disables logging and emits fixed
status fields and allowlisted exception types only.

The user-run validator performs two fresh sessions, each with robots retrieval,
listing GET and page-two POST. It does not fetch detail pages, call the CLI,
connect to a database, or persist data. It requires an explicit current-page marker,
valid ASP.NET form state, distinct event identities across pages, and identical
page identity sets after session reconstruction. Unknown markup or changing
listings fail closed. Passing this probe does not authorize uncertain POST replay
or prove full-source exhaustion. Run it before a new full-path Airflow attempt.

Contingency (approval required, not implemented): removing ITIDA requires an
explicit versioned change to the required active source registry and handoff
coverage contract, plus coordinated dbt source-coverage tests, ClickHouse release
metadata/serving coverage, and backend analytical expectations. Retain all historic
ITIDA rows and runs, label the reduced coverage, and obtain operational acceptance
for that coverage. Merely filtering ITIDA out of a DAG run cannot pass the current
gate and is not an acceptable substitute.
