# Dedicated Collector Runtime

- Image: `matchpoint-phase2-airflow:runtime-v3` (verified existing image).
- Interpreter: `/opt/collectors-venv/bin/python`, Python 3.12.14.
- Test runner: pytest 9.2.0.
- Source: worktree `scrapers` and `tests` mounted read-only; focused test validation used network disabled.
- Test write area: temporary `/tmp` only; `MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks` is required for lock-based CLI tests in a read-only root.
- WS01 Phase 2 affected tests: 230 passed, 0 failed.
- No package installation, image rebuild, production volume, database, or credential mount was used.
- SHA-256 equality was confirmed inside the container for `scrapers/main.py` (`b506613da4c49d0aa8280981c0ea70836e0328fdd2d276cfc039a35130a87b9a`), `scrapers/coverage_reporting.py` (`169f58aa0ddfcf1a7991904472e8500ab0dc2057f443e7d9918cda9f85a1f04c`), and `tests/test_coverage_reporting.py` (`93881d23624d75445a8177485c9f84d8a384a316a22ce643ea9c725a4c88131c`).

The phase-specific reproducible command is recorded in `../collector.md`. Use this environment for Collector work; do not substitute host Python, dbt, Loader, or Airflow interpreters.
