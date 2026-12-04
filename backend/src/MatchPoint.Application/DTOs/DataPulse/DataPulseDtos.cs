namespace MatchPoint.Application.DTOs.DataPulse;

public class DataPulseOverviewDto
{
    public int SupportedSourcesCount { get; set; }
    public long TotalSourceListings { get; set; }
    public long TotalCanonicalOpportunities { get; set; }
    public long MultiSourceOpportunities { get; set; }
    public DateTimeOffset? LastSuccessfulCollectionAt { get; set; }
    public DateTimeOffset? LastValidatedWarehouseRefreshAt { get; set; }
    public DateTimeOffset? LatestObservedListingAt { get; set; }
    public long TotalCollectionRuns { get; set; }
    public long CompletedCollectionRuns { get; set; }
    public long FailedCollectionRuns { get; set; }
    public string OrchestrationStatus { get; set; } = "not_integrated";
}

public class SourcePulseDto
{
    public string SourceName { get; set; } = string.Empty;
    public string SourceDisplayName { get; set; } = string.Empty;
    public string CollectionApproach { get; set; } = string.Empty;
    public long TotalSourceListings { get; set; }
    public long CanonicalOpportunitiesContributed { get; set; }
    public long PrimaryCanonicalOpportunities { get; set; }
    public long TotalRuns { get; set; }
    public long CompletedRuns { get; set; }
    public long FailedRuns { get; set; }
    public long TotalRecordsReceived { get; set; }
    public long TotalRecordsInvalidReported { get; set; }
    public long TotalInvalidRecordsPersisted { get; set; }
    public DateTimeOffset? LatestRunStartedAt { get; set; }
    public string? LatestRunStatus { get; set; }
    public DateTimeOffset? LatestSeenAt { get; set; }
}

public class DataPulseFreshnessDto
{
    public DateTimeOffset? WarehouseLifecycleEvaluatedAt { get; set; }
    public DateTimeOffset? LatestCollectedAt { get; set; }
    public DateTimeOffset? LatestSeenAt { get; set; }
    public IReadOnlyList<CollectionRunSummaryDto> RecentRuns { get; set; } = [];
}

public class CollectionRunSummaryDto
{
    public Guid RunId { get; set; }
    public string SourceName { get; set; } = string.Empty;
    public string CollectionScope { get; set; } = string.Empty;
    public string CollectionMode { get; set; } = string.Empty;
    public string RunStatus { get; set; } = string.Empty;
    public DateTimeOffset StartedAt { get; set; }
    public DateTimeOffset? FinishedAt { get; set; }
    public decimal? RunDurationSeconds { get; set; }
    public int RecordsReceived { get; set; }
    public int RecordsInserted { get; set; }
    public int RecordsUpdated { get; set; }
    public int RecordsUnchanged { get; set; }
    public int RecordsInvalid { get; set; }
}
