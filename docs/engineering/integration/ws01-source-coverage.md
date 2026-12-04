# WS01 Phase 2 — Source Coverage Evidence

Status: **PARTIAL**. This record distinguishes supported-source implementation and bounded evidence from exhaustive source coverage. One bounded direct Collector check was completed for each of the eight active collection units; no database query, Airflow execution, or release operation was performed.

## Supported Collector scope

The active Collector contract contains seven sources and eight collection units (EgyIncs `jobs` and `lp_course` are separate). The Phase 1 isolated test result validates source registration, source construction, supported modes, limits, and identities. Source-specific completeness suites validate bounded stopping, pagination exhaustion, repeated/empty page handling, failure preservation, and partial-result semantics. Historical source-specific test/live evidence below is reused; unchanged suites were not rerun.

| Source/unit | Existing coverage implementation and evidence | Coverage limitation / remaining acceptance |
|---|---|---|
| Wuzzuf | API collector; full-load and completeness suites; historical handover records 4,852 source listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Handover explicitly says source-wide coverage is incomplete; historical row count is not proof of current coverage. |
| Forasna | `rel=next` pagination, duplicate and repeated-page handling; 55 source-specific tests recorded; historical bounded live sample of 30 opportunities across two search pages. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/2 pages). | These samples are bounded. Disclosed salary, remote/freelance classification, and source-to-Bronze integration remain open. The prior scheduled failure remains preserved under extraction reliability/recovery. |
| EgyIncs `jobs` | API pagination metadata, duplicate handling, classification; 75 source-specific tests recorded; historical bounded sample of 20 records across three API pages. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/1 page). | Reconciliation identities and changing/out-of-range pagination remain uncertified. The prior scheduled `jobs` failure remains preserved under extraction reliability/recovery; no new bootstrap or retry was created during this phase. |
| EgyIncs `lp_course` | Separate endpoint scope with independent checkpoint contract and completeness tests. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Historical bounded evidence does not certify exhaustive course coverage or resolve cross-layer coverage. |
| ITIDA | Program/event discovery, pagination, duplicate-event handling, and partial-result tests exist; historical handover records 515 listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | Unresolved discovery pages are documented in the handover; full source-page coverage is not certified. |
| NTI | Three initiatives are discovered and reported separately in `stats.initiative_results`, including discovered/processed counts, fetched pages, issues, and terminal reason. Historical 66 source-specific tests cover exhaustion and partial failures. A new isolated check completed with 3 accepted, 0 rejected, `requested_limit` (maximum 3 records/2 pages). | Full category/center coverage and resumable collection remain open. The prior scheduled failure remains preserved under extraction reliability/recovery. |
| Devpost | API completeness tests cover pagination, page/filter failures, duplicate pages, status handling, and partial results; a historical sample contains 20 unique online hackathons. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | API filter semantics and complete result coverage are not certified. |
| UN Volunteers | API completeness tests cover pagination totals, changing/contradictory totals, repeated pages, malformed records, and bounded stopping; historical handover records 57 listings. A new isolated check completed with 1 accepted, 0 rejected, `requested_limit` (1 record/1 page). | The historical count and bounded check do not certify current source-wide coverage. |

Historical record/sample counts above are evidence from existing handover material, not fresh database results. They do not claim completeness or current availability.

## Reproducible bounded live check

Runtime: `matchpoint-phase2-airflow:runtime-v3`, `/opt/collectors-venv/bin/python`, current worktree mounted read-only at `/workspace`, `MATCHPOINT_LOCK_DIR` set to disposable `/tmp/matchpoint-locks`. No credentials, database volumes, Airflow runtime, or persistent output path were mounted. The external source requests were bounded and their raw logs/results were not emitted.

```text
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source wuzzuf --mode api --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source forasna --mode live --max-jobs 3 --max-pages 2
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source egyincs --mode api --endpoint jobs --max-jobs 3 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source egyincs --mode api --endpoint lp_course --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source itida --mode live --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source nti --mode live --max-jobs 3 --max-pages 2
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source devpost --mode api --max-jobs 1 --max-pages 1
docker run --rm --network bridge --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m scrapers.main --source un_volunteers --mode api --max-jobs 1 --max-pages 1
```

All eight calls returned `completed` / `requested_limit`; Forasna, NTI, and EgyIncs `jobs` each accepted 3 with 0 rejected, and the other five units each accepted 1 with 0 rejected. Only allowlisted summary fields were retained; generated run UUIDs and listing data were discarded.

## Live acceptance evidence and phase ownership

The latest recorded scheduled run completed five of eight live units, excluded Bayt, and failed Forasna, NTI, and EgyIncs `jobs`. That evidence is preserved in [MP-P3-001](../troubleshooting/MP-P3-001.md). Separate one-shot, no-persistence checks on 2026-12-04 succeeded for all eight units within their record/page bounds. This confirms current bounded reachability, but does not replace or erase the scheduled failure, explain its original stage, or certify source-wide category/page coverage. The scheduled failures remain mapped to WS01 Phase 3 (Extraction Reliability) and Phase 10 (Error Handling & Recovery); missing EgyIncs `jobs` checkpoint coverage remains a Phase 5 requirement.

## Phase 2 exit criteria still open

- Certify source discovery/category/page coverage from approved source evidence, including ITIDA pages, NTI centers/categories, and source-specific pagination/filter semantics.
- Reconcile bounded limits with each source's legitimate access policy and document where a source cannot provide exhaustive totals.
- Complete the authorized live coverage acceptance without replacing the recorded failed run or treating partial output as exhaustive.
- Complete downstream coverage reconciliation only in its owner workstream; it is not required to finish Collector-only code changes.

No unchanged source tests were repeated. Existing Collector test evidence remains in the source handover; the Phase 1 changes were separately validated with 103 passed, 16 integration-gated skips, and 0 failures.
