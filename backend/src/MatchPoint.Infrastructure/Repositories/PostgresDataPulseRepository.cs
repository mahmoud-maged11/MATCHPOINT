using Dapper;
using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.Warehouse;

namespace MatchPoint.Infrastructure.Repositories;

public class PostgresDataPulseRepository : IDataPulseRepository
{
    private readonly IWarehouseConnectionFactory _connectionFactory;

    public PostgresDataPulseRepository(IWarehouseConnectionFactory connectionFactory)
    {
        _connectionFactory = connectionFactory;
    }

    public async Task<DataPulseOverviewDto> GetOverviewAsync(CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    (SELECT COUNT(*) FROM gold.dim_sources WHERE is_active_collection = TRUE)::int AS SupportedSourcesCount,
                    (SELECT COUNT(*) FROM gold.fct_opportunity_sources) AS TotalSourceListings,
                    COUNT(*) AS TotalCanonicalOpportunities,
                    COUNT(*) FILTER (WHERE is_multi_source) AS MultiSourceOpportunities,
                    (SELECT MAX(r.finished_at)
                     FROM gold.fct_collection_runs r
                     INNER JOIN gold.dim_sources s ON s.source_name = r.source_name
                     WHERE r.run_status = 'completed' AND s.is_active_collection = TRUE) AS LastSuccessfulCollectionAt,
                    MAX(lifecycle_evaluated_at) AS LastValidatedWarehouseRefreshAt,
                    MAX(last_seen_at) AS LatestObservedListingAt,
                    (SELECT COUNT(*) FROM gold.fct_collection_runs) AS TotalCollectionRuns,
                    (SELECT COUNT(*) FROM gold.fct_collection_runs WHERE is_completed) AS CompletedCollectionRuns,
                    (SELECT COUNT(*) FROM gold.fct_collection_runs WHERE is_failed) AS FailedCollectionRuns
                FROM gold.fct_opportunities;
                """;

            var dto = await connection.QuerySingleAsync<DataPulseOverviewDto>(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            dto.OrchestrationStatus = "not_integrated";
            return dto;
        });
    }

    public async Task<IReadOnlyList<SourcePulseDto>> GetSourcesPulseAsync(CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                WITH latest_runs AS (
                    SELECT DISTINCT ON (source_name)
                        source_name,
                        run_status
                    FROM gold.fct_collection_runs
                    ORDER BY source_name, started_at DESC
                )
                SELECT
                    m.source_name AS SourceName,
                    m.source_display_name AS SourceDisplayName,
                    m.collection_approach AS CollectionApproach,
                    m.total_source_listings AS TotalSourceListings,
                    m.canonical_opportunities_contributed AS CanonicalOpportunitiesContributed,
                    m.primary_canonical_opportunities AS PrimaryCanonicalOpportunities,
                    m.total_runs AS TotalRuns,
                    m.completed_runs AS CompletedRuns,
                    m.failed_runs AS FailedRuns,
                    m.total_records_received AS TotalRecordsReceived,
                    m.total_records_invalid_reported AS TotalRecordsInvalidReported,
                    m.total_invalid_records_persisted AS TotalInvalidRecordsPersisted,
                    m.latest_run_started_at AS LatestRunStartedAt,
                    lr.run_status AS LatestRunStatus,
                    m.latest_seen_at AS LatestSeenAt
                FROM gold.mart_opportunities_by_source m
                LEFT JOIN latest_runs lr
                    ON m.source_name = lr.source_name
                WHERE m.is_active_collection = TRUE
                ORDER BY m.source_authority_rank ASC;
                """;

            var rows = await connection.QueryAsync<SourcePulseDto>(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<DataPulseFreshnessDto> GetFreshnessAsync(
        int recentRunsLimit = 20,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(recentRunsLimit, 1, 50);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    MAX(lifecycle_evaluated_at) AS WarehouseLifecycleEvaluatedAt,
                    MAX(latest_collected_at) AS LatestCollectedAt,
                    MAX(last_seen_at) AS LatestSeenAt
                FROM gold.fct_opportunities;

                SELECT
                    run_id AS RunId,
                    source_name AS SourceName,
                    collection_scope AS CollectionScope,
                    collection_mode AS CollectionMode,
                    run_status AS RunStatus,
                    started_at AS StartedAt,
                    finished_at AS FinishedAt,
                    run_duration_seconds AS RunDurationSeconds,
                    records_received AS RecordsReceived,
                    records_inserted AS RecordsInserted,
                    records_updated AS RecordsUpdated,
                    records_unchanged AS RecordsUnchanged,
                    records_invalid AS RecordsInvalid
                FROM gold.fct_collection_runs
                ORDER BY started_at DESC
                LIMIT @Limit;
                """;

            using var multi = await connection.QueryMultipleAsync(
                new CommandDefinition(sql, new { Limit = boundedLimit }, commandTimeout: 5, cancellationToken: cancellationToken));

            var dto = await multi.ReadSingleAsync<DataPulseFreshnessDto>();
            dto.RecentRuns = (await multi.ReadAsync<CollectionRunSummaryDto>()).ToList();

            return dto;
        });
    }
}
