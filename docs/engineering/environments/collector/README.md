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

WS01 Phase 2 follow-up: a disposable offline container matched the current Devpost source SHA-256 digest with the host worktree. The directly affected Devpost module passed 83 tests, 0 failed, using this interpreter. A separate bounded online probe used the same read-only mount, the source's existing rate limiter, limits of 30 accepted records and three pages per status, and no persistence. It reported 30 accepted, one rejected with allowlisted category `missing_description`, and no JSON parse or counter validation errors. This is bounded evidence only.

### Live listing coverage checkpoint - 2026-12-06

Runtime: matchpoint-phase2-airflow:runtime-v3.
Interpreter: /opt/collectors-venv/bin/python.

Diagnostics used disposable containers, read-only source mounts,
temporary runtime storage and sanitized aggregate output.

| Collection unit | Listing observations | Result |
| --- | ---: | --- |
| Wuzzuf | 4888 | Scoped coverage verified |
| Forasna | 2631 | Scoped coverage verified |
| EgyIncs Courses | 317 | Scoped coverage verified |
| ITIDA | 521 | Scoped coverage verified |
| NTI | 294 | Scoped coverage verified |
| Devpost | 158 | Scoped coverage verified |
| EgyIncs Jobs | 8220 | Segmented traversal with limitation |
| UN Volunteers | N/A | Deferred |

Combined listing observations: 17029.

Six units passed scoped listing coverage.
Seven units completed verified or segmented traversal.

EgyIncs jobs global uniqueness and snapshot consistency remain
uncertified across the two segments.

The earlier scheduled collection failure remains unresolved.
No new bootstrap, database persistence, downstream publication
or scheduled acceptance was performed by these diagnostics.

Detailed evidence: ../../integration/ws01-source-coverage.md.
