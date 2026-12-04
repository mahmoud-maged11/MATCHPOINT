# ClickHouse integration acceptance report

Date: 2026-11-30
Acceptance database: `matchpoint_analytics_acceptance_gold_20261130`
Published release: `final_20261130_pointer`

## Completed evidence

- Final warehouse backup checksum and Bronze/canonical counts were verified in
  the earlier accepted milestone; no restore was repeated.
- All 20 Gold tables passed PostgreSQL-to-ClickHouse row, key, type, timestamp,
  JSON/NULL, UUID, Unicode, and canonical fingerprint validation.
- Decimal fingerprint canonicalization is scale-independent and lossless.
- Timestamp mapping uses `DateTime64(6, 'UTC')` and preserves microseconds.
- Publication uses immutable release tables and one atomic active-release pointer;
  multi-entity rename is not used.
- The accepted pointer reports 20 published tables and the release fact table
  contains 22,164 opportunities.
- Disposable pointer tests verified reader switching and rollback. PostgreSQL
  advisory-lock verification rejected a concurrent publisher.
- Docker-based .NET 10 build completed with zero warnings/errors; backend unit
  tests passed 38/38.
- Representative PostgreSQL/ClickHouse benchmarks returned equal row
  cardinalities for executive, status, source, skills, and lifecycle queries.
- KPI reconciliation passed executive totals, source attribution, top skills,
  and lifecycle trends after ordering by the complete analytical key.
- Live HTTP acceptance passed all eight Insights endpoints and all three
  Data Pulse endpoints with unchanged envelopes and DTO fields. Insights
  verified 22,164 canonical opportunities and 22,202 source listings; Data
  Pulse verified 8 supported sources with the same totals.
- The final runtime audit confirmed ClickHouse 25.8.33.6 uses
  `date_time_output_format = simple`, producing space-separated UTC
  `Nullable(DateTime64(6, 'UTC'))` strings. ClickHouse-scoped deserialization
  now preserves UTC, microseconds, and NULL values while rejecting malformed
  timestamps. The source pulse query also restores the PostgreSQL-equivalent
  latest collection status projection.
- The final Docker .NET 10 build completed with zero warnings/errors, and the
  focused ClickHouse client/Boolean/timestamp regression suite passed 9/9.

## Integration boundaries

Existing API routes and DTOs are preserved. Insights and Data Pulse use the
ClickHouse release-pinned repositories when `ClickHouse:Enabled` or
`CLICKHOUSE_HOST` is configured. Opportunity search and transactional
operations remain on PostgreSQL.

Power BI release-pinning and refresh rules are documented in
`release_consumer_contract.md`. Airflow remains out of scope; the loader CLI,
exit codes, advisory lock, and `--no-publish` validation gate are prepared for
future orchestration.

No original warehouse, Data Contract, accepted backend database, or host .NET
installation was modified. No commit or push was performed.

Power BI live connectivity was not exercised because no Power BI client or
gateway was available in the acceptance environment; the release-pinning
contract remains documented for gateway validation.
