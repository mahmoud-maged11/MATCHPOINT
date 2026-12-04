# Known Issues Index

Detailed records live in `troubleshooting/`. Status reflects available evidence on 2026-12-04.

| ID | Title | Component | Status |
|---|---|---|---|
| MP-WS01-001 | PostgreSQL Collector role cannot classify Gold/application records | PostgreSQL roles | BLOCKED for live aggregate classification; expected privilege separation |
| MP-P3-001 | Scheduled acceptance collection readiness failed | Airflow/Collector | OPEN; failed units: Forasna, NTI, EgyIncs jobs; no new acceptance authorized |
| MP-ENV-001 | Airflow CLI argument placement during supervisor startup | Airflow container | FIXED; override now uses shell entrypoint; startup health was observed |
| MP-ENV-002 | Collector database driver differs from psycopg2 | Collector venv | VERIFIED; use installed psycopg 3 |
| MP-CH-TEST-001 | Loader test import failed from repository root on host Python | Loader tests | VERIFIED; run unittest discovery from mounted Loader directory in `/opt/loader-venv` |
| MP-WS01-002 | Bayt active Collector routing removed | Collector CLI/config/locks | VERIFIED; seven-source/eight-unit contract and active Bayt branch removal covered by focused suite |
| MP-WS01-003 | Stale Bayt fixtures and read-only test lock path | Collector tests | VERIFIED; fixtures now align with seven sources and Collector locks use temporary test storage |
| MP-WS01-004 | Exhaustive coverage certification incomplete | WS01 source coverage | OPEN; per-scope multi-page summaries now include Devpost open/upcoming, but most stopped at explicit accepted-record bounds and remain `bounded` |
| MP-WS01-005 | Coverage summary did not distinguish bounded completion from source exhaustion | Collector CLI reporting | VERIFIED; allowlisted coverage report now states bounded/exhausted-in-declared-scope/incomplete/not-started/unverified and is covered by 230 isolated tests |
| MP-WS01-006 | Devpost multi-unit diagnostic summary was not captured | Collector diagnostic runtime | VERIFIED for the source: corrected single-unit run emitted both status scopes; old temporary log container was unavailable during final inspection, with no source retry |
