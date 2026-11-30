# Release-pinned ClickHouse consumer contract

The loader publishes 20 immutable tables named
`<logical_table>__release_<release_id>` and atomically exchanges one row in
`__active_release`. ClickHouse multi-entity `RENAME TABLE` is not used.

Every logical request or refresh must:

1. Read `release_id` once from `__active_release`.
2. Validate `table_count = 20` and `status = 'published'`.
3. Build all table identifiers from that pinned release id.
4. Use the same id for the entire request or refresh.

The API's analytical repositories follow this protocol. Opportunity search,
transactions, and application writes remain PostgreSQL-backed.

## Power BI

Use the ClickHouse ODBC/native connector against the dedicated analytical
database. Supply host, port, database, and read-only credentials through the
Power BI gateway credential store. The semantic model must resolve and pin the
active release before refresh, then query release-specific tables or views
generated for that release. Do not connect Power BI to unsuffixed legacy tables.

Refresh is permitted only when the pointer reports 20 published tables. A
failed loader run leaves the previous pointer unchanged; the retained pointer
and immutable tables provide rollback.

## Future Airflow interface

Airflow is intentionally not implemented here. A future task can invoke:

```powershell
python clickhouse_loader/gold_loader.py --release-id <unique-id> --batch-size 5000
```

Required orchestration behavior is: non-zero exit blocks downstream refresh,
the PostgreSQL advisory lock serializes publishers, and the task records the
release id and pointer state as its output. `--no-publish` is the validation
gate for a pre-publication task.
