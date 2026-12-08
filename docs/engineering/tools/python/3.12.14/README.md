# Python 3.12.14

Verified in the existing isolated MATCHPOINT Airflow image. It provides separate Collector, dbt, and ClickHouse Loader virtual environments. Keep their dependencies isolated. For Collector tests use `/opt/collectors-venv/bin/python` and the current read-only source mount.

WS01 Phase 2 validation used `/opt/collectors-venv/bin/python` from the existing `matchpoint-phase2-airflow:runtime-v3` image. Python and pytest remained isolated from the host. Source hashes in the read-only container mount matched the worktree for `main.py`, `coverage_reporting.py`, and `test_coverage_reporting.py`.

### EgyIncs pagination diagnostic constraints - 2026-12-06

The EgyIncs scraper constructor accepts page_size values from
1 through 20 inclusive.

A diagnostic attempted constructor initialization with
page_size=100 and failed before source requests.

The diagnostic configuration was corrected to page_size=20
without changing production scraper behavior.

The resumed jobs traversal fetched pages 211 through 411:
201 pages, 4020 observations and 4020 unique IDs within
the resumed segment.

No retries, invalid IDs, duplicate IDs, metadata changes or
unexpected page sizes were reported in that segment.

The earlier direct listing probe fetched 4200 observations
using page size 100 before a ConnectionError.

The combined count matches the reported total of 8220.
Cross-segment uniqueness and snapshot consistency remain
uncertified because the earlier segment IDs were not retained.

The original ConnectionError root cause remains unconfirmed.
Constructor validation failure is a separate diagnostic issue.

Do not bypass constructor validation or alter production
pagination limits merely to accelerate diagnostic traversal.
