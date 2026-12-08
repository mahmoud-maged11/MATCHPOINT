# Python 3.12.14 — Collector Runtime

- Verified interpreter: `/opt/collectors-venv/bin/python` in `matchpoint-phase2-airflow:runtime-v3`.
- Runtime responsibility: source collection and Collector regression validation only; dbt, Loader, Airflow, and backend retain their dedicated environments.
- Source identity: current `scrapers` and `tests` mounts were read-only. SHA-256 checks matched worktree and container for `main.py`, `coverage_reporting.py`, and `test_coverage_reporting.py` during the 230-test validation.
- Test result: pytest 9.2.0, 230 passed, 0 failed across coverage reporting, CLI/configuration, and seven source-completeness suites.
- Live discovery: the same runtime was used without database storage; outputs retained only allowlisted counters/scopes and explicit bounded/exhaustion states.
