namespace MatchPoint.Infrastructure.Persistence.ClickHouse;

/// <summary>
/// Request-scoped evidence for the immutable ClickHouse release pinned by an
/// analytical repository before it builds release-specific table names.
/// </summary>
public sealed class ClickHouseReleaseRequestContext
{
    public string? ReleaseId { get; private set; }

    public void Pin(string releaseId)
    {
        if (string.IsNullOrWhiteSpace(releaseId))
            throw new InvalidOperationException("ClickHouse release evidence is empty.");

        if (ReleaseId is not null && !string.Equals(ReleaseId, releaseId, StringComparison.Ordinal))
            throw new InvalidOperationException("Multiple ClickHouse releases were used in one request.");

        ReleaseId = releaseId;
    }
}
