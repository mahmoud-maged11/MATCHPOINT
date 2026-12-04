using System.Data;

namespace MatchPoint.Application.Interfaces;

/// <summary>
/// Provides read-only database connections to the PostgreSQL Data Warehouse (Gold schema).
/// </summary>
public interface IWarehouseConnectionFactory
{
    Task<IDbConnection> CreateReadOnlyConnectionAsync(CancellationToken cancellationToken = default);
}

public interface IWarehouseHealthService
{
    Task<WarehouseFreshnessDto> GetFreshnessAsync(CancellationToken cancellationToken = default);
}

public record WarehouseFreshnessDto(
    bool IsReachable,
    DateTimeOffset? LatestLifecycleEvaluatedAt,
    long? CanonicalOpportunityCount,
    string? ErrorMessage);
