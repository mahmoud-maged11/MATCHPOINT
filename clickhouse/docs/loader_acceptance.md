# ClickHouse loader acceptance boundary

`clickhouse_loader/gold_loader.py` reads every Gold table from one PostgreSQL
`REPEATABLE READ` snapshot. It creates release-specific shadow tables, loads
the snapshot, and validates row counts, deterministic row fingerprints, and
business-key multiplicity before publication.

The loader preserves SQL `NULL` for JSON/JSONB and serializes confirmed empty
JSON arrays as `[]`. It rejects dates and timestamps outside the supported
ClickHouse `Date32`/`DateTime64` range instead of silently clamping data.

Publication keeps every validated table under its immutable release-specific
name. After all 20 tables validate, the loader creates a one-row candidate
active-release pointer and atomically exchanges that single pointer table.
Multi-entity `RENAME TABLE` is intentionally not used because it may be
partially executed. Consumers resolve the pointer once and pin its
`release_id` for the duration of a logical request or Power BI refresh. The
previous pointer and release tables remain available for rollback.

Run the database-free contract gate with:

```powershell
./clickhouse_loader/Invoke-Acceptance.ps1 -Python C:/Users/Zalot/AppData/Local/Programs/Python/Python314/python.exe
```

Use `--dry-run` directly to inspect generated DDL. A live run requires the
declared loader dependencies, PostgreSQL Gold tables, and ClickHouse 25.8.
