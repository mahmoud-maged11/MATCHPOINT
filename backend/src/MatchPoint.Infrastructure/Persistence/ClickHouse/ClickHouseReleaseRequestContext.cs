namespace MatchPoint.Infrastructure.Persistence.ClickHouse;

/// <summary>
/// Request-scoped evidence for the immutable ClickHouse release pinned by an
/// analytical repository before it builds release-specific table names.
/// </summary>
public sealed class ClickHouseReleaseRequestContext
{
    public string? ReleaseId { get; private set; }

    public bool HasSuccessfulAnalyticalConsumption { get; private set; }

    public bool IsInvalid { get; private set; }

    public void Pin(string releaseId)
    {
        if (IsInvalid)
            throw new InvalidOperationException("ClickHouse release evidence is invalid.");

        if (string.IsNullOrWhiteSpace(releaseId))
        {
            IsInvalid = true;
            throw new InvalidOperationException("ClickHouse release evidence is empty.");
        }

        if (ReleaseId is not null && !string.Equals(ReleaseId, releaseId, StringComparison.Ordinal))
        {
            IsInvalid = true;
            throw new InvalidOperationException("Multiple ClickHouse releases were used in one request.");
        }

        ReleaseId = releaseId;
    }

    public void ConfirmAnalyticalConsumption()
    {
        if (IsInvalid || ReleaseId is null)
            throw new InvalidOperationException("ClickHouse release consumption is not bound to one valid release.");

        HasSuccessfulAnalyticalConsumption = true;
    }
}
