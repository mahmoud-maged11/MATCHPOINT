using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.ClickHouse;

namespace MatchPoint.Infrastructure.Repositories;

public sealed class ClickHouseDataPulseRepository(ClickHouseAnalyticsClient client) : IDataPulseRepository
{
    public async Task<DataPulseOverviewDto> GetOverviewAsync(CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        var fact = client.Table(release, "fct_opportunities");
        var sources = client.Table(release, "dim_sources");
        var sourceFact = client.Table(release, "fct_opportunity_sources");
        var runs = client.Table(release, "fct_collection_runs");
        var row = (await client.QueryAsync<DataPulseOverviewDto>($"""
            SELECT (SELECT countIf(is_active_collection) FROM {sources}) AS SupportedSourcesCount,
                   (SELECT count() FROM {sourceFact}) AS TotalSourceListings,
                   count() AS TotalCanonicalOpportunities,
                   countIf(is_multi_source) AS MultiSourceOpportunities,
                   (SELECT maxOrNull(r.finished_at) FROM {runs} r INNER JOIN {sources} s ON s.source_name = r.source_name WHERE r.run_status = 'completed' AND s.is_active_collection = true) AS LastSuccessfulCollectionAt,
                   max(lifecycle_evaluated_at) AS LastValidatedWarehouseRefreshAt,
                   max(last_seen_at) AS LatestObservedListingAt,
                   (SELECT count() FROM {runs}) AS TotalCollectionRuns,
                   (SELECT countIf(is_completed) FROM {runs}) AS CompletedCollectionRuns,
                   (SELECT countIf(is_failed) FROM {runs}) AS FailedCollectionRuns
            FROM {fact}
            """, cancellationToken)).Single();
        row.OrchestrationStatus = "not_integrated";
        return row;
    }

    public async Task<IReadOnlyList<SourcePulseDto>> GetSourcesPulseAsync(CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<SourcePulseDto>($"""
            SELECT m.source_name AS SourceName, m.source_display_name AS SourceDisplayName,
                   collection_approach AS CollectionApproach, total_source_listings AS TotalSourceListings,
                   canonical_opportunities_contributed AS CanonicalOpportunitiesContributed,
                   primary_canonical_opportunities AS PrimaryCanonicalOpportunities, total_runs AS TotalRuns,
                   completed_runs AS CompletedRuns, failed_runs AS FailedRuns,
                   total_records_received AS TotalRecordsReceived,
                   total_records_invalid_reported AS TotalRecordsInvalidReported,
                   total_invalid_records_persisted AS TotalInvalidRecordsPersisted,
                   latest_run_started_at AS LatestRunStartedAt,
                   latest.LatestRunStatus AS LatestRunStatus,
                   latest_seen_at AS LatestSeenAt
            FROM {client.Table(release, "mart_opportunities_by_source")} m
            LEFT JOIN (
                SELECT source_name,
                       argMax(run_status, tuple(started_at, run_id)) AS LatestRunStatus
                FROM {client.Table(release, "fct_collection_runs")}
                GROUP BY source_name
            ) latest ON latest.source_name = m.source_name
            WHERE m.is_active_collection = true ORDER BY m.source_authority_rank ASC
            SETTINGS join_use_nulls = 1
            """, cancellationToken);
    }

    public async Task<DataPulseFreshnessDto> GetFreshnessAsync(int recentRunsLimit = 20, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        var fact = client.Table(release, "fct_opportunities");
        var runs = client.Table(release, "fct_collection_runs");
        var freshness = (await client.QueryAsync<DataPulseFreshnessDto>($"SELECT max(lifecycle_evaluated_at) AS WarehouseLifecycleEvaluatedAt, max(latest_collected_at) AS LatestCollectedAt, max(last_seen_at) AS LatestSeenAt FROM {fact}", cancellationToken)).Single();
        freshness.RecentRuns = await client.QueryAsync<CollectionRunSummaryDto>($"SELECT run_id AS RunId, source_name AS SourceName, collection_scope AS CollectionScope, collection_mode AS CollectionMode, run_status AS RunStatus, started_at AS StartedAt, finished_at AS FinishedAt, run_duration_seconds AS RunDurationSeconds, records_received AS RecordsReceived, records_inserted AS RecordsInserted, records_updated AS RecordsUpdated, records_unchanged AS RecordsUnchanged, records_invalid AS RecordsInvalid FROM {runs} ORDER BY started_at DESC LIMIT {Math.Clamp(recentRunsLimit, 1, 50)}", cancellationToken);
        return freshness;
    }

    private async Task<ClickHouseRelease> RequiredRelease(CancellationToken cancellationToken) => await client.GetActiveReleaseAsync(cancellationToken) ?? throw new InvalidOperationException("ClickHouse active release is unavailable.");
}
