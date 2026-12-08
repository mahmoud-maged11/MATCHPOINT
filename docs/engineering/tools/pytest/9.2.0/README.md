# pytest 9.2.0 — Collector runtime

- Status: verified by execution on 2026-12-04.
- Environment: existing image `matchpoint-phase2-airflow:runtime-v3`, dedicated `/opt/collectors-venv`.
- Python: 3.12.14.
- Invocation: `/opt/collectors-venv/bin/python -m pytest` from the mounted repository root.
- Current focused result: 103 passed, 16 skipped, 0 failed across CLI, source configuration, local locking, and rejection policy tests.
- WS01 Phase 2 result: 230 passed, 0 failed across the coverage-report, CLI/config, and seven source-completeness suites.
- Isolation: source mounted read-only; network disabled; `/tmp` is the only writable filesystem, and `MATCHPOINT_LOCK_DIR` points inside it.
- Do not infer pytest or plugin compatibility from a different venv or host installation.
