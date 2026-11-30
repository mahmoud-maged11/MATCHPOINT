# ============================================================================
# MATCHPOINT ClickHouse Analytical Layer — Query Performance Benchmark Runner
# Measures execution latency & rows read from ClickHouse system.query_log
# ============================================================================

$ErrorActionPreference = "Stop"

# Load .env variables
Get-Content .\.env | Where-Object { $_ -match '=' -and $_ -notmatch '^\s*#' } | ForEach-Object {
    $kv = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($kv[0].Trim(), $kv[1].Trim(), 'Process')
}

$benchId = "matchpoint_bench_" + (Get-Date -Format "yyyyMMdd_HHmmss")
Write-Host "Running ClickHouse KPI Benchmark Suite [Query ID Prefix: $benchId]..." -ForegroundColor Cyan

$queries = @(
    @{ Name = "KPI_01_Executive_Overview"; SQL = "SELECT count(), countIf(is_active), countIf(is_multi_source), countIf(has_disclosed_salary) FROM matchpoint_analytics.fct_opportunities" },
    @{ Name = "KPI_02_Type_Status_Matrix"; SQL = "SELECT opportunity_type, effective_status, count() FROM matchpoint_analytics.fct_opportunities GROUP BY opportunity_type, effective_status" },
    @{ Name = "KPI_03_Source_Attribution"; SQL = "SELECT source_name, primary_canonical_opportunities, canonical_opportunities_contributed FROM matchpoint_analytics.mart_opportunities_by_source ORDER BY source_authority_rank" },
    @{ Name = "KPI_04_Top_Skills_Demand"; SQL = "SELECT skill_key, skill_name, canonical_opportunity_count FROM matchpoint_analytics.mart_skill_demand ORDER BY canonical_opportunity_count DESC LIMIT 20" },
    @{ Name = "KPI_06_Governorate_Breakdown"; SQL = "SELECT country_code, standardized_governorate, sum(canonical_opportunity_count) FROM matchpoint_analytics.mart_opportunities_by_location GROUP BY country_code, standardized_governorate" },
    @{ Name = "KPI_08_Salary_Distribution"; SQL = "SELECT opportunity_type, currency, salary_period, count(), quantile(0.5)(salary_midpoint) FROM matchpoint_analytics.fct_opportunities WHERE has_disclosed_salary = true GROUP BY opportunity_type, currency, salary_period" },
    @{ Name = "KPI_09_Lifecycle_Trends"; SQL = "SELECT toStartOfMonth(published_date), opportunity_type, sum(canonical_opportunity_count) FROM matchpoint_analytics.mart_opportunity_lifecycle_trends GROUP BY 1, 2" },
    @{ Name = "KPI_10_Collection_Telemetry"; SQL = "SELECT source_name, count(), sum(records_received), avg(run_duration_seconds) FROM matchpoint_analytics.fct_collection_runs GROUP BY source_name" }
)

foreach ($q in $queries) {
    $qid = "${benchId}_$($q.Name)"
    docker exec -i matchpoint_clickhouse clickhouse-client `
        --user $env:CLICKHOUSE_USER `
        --password $env:CLICKHOUSE_PASSWORD `
        --query_id $qid `
        --format Null `
        --query "$($q.SQL);"
}

Start-Sleep -Seconds 1
docker exec -i matchpoint_clickhouse clickhouse-client `
    --user $env:CLICKHOUSE_USER `
    --password $env:CLICKHOUSE_PASSWORD `
    --query "SYSTEM FLUSH LOGS;"

$reportQuery = @"
SELECT
    replaceOne(query_id, '${benchId}_', '') AS benchmark_query,
    query_duration_ms,
    read_rows,
    formatReadableSize(read_bytes) AS data_read,
    formatReadableSize(memory_usage) AS peak_memory
FROM system.query_log
WHERE query_id LIKE '${benchId}_%'
  AND type = 'QueryFinish'
ORDER BY benchmark_query ASC
FORMAT PrettyCompactMonoBlock;
"@

docker exec -i matchpoint_clickhouse clickhouse-client `
    --user $env:CLICKHOUSE_USER `
    --password $env:CLICKHOUSE_PASSWORD `
    --query $reportQuery
