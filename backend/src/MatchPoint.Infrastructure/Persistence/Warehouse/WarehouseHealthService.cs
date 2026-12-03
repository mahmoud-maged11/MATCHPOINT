using Dapper;
using MatchPoint.Application.Interfaces;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace MatchPoint.Infrastructure.Persistence.Warehouse;

public class WarehouseHealthService : IWarehouseHealthService
{
    private readonly IWarehouseConnectionFactory _connectionFactory;
    private readonly ILogger<WarehouseHealthService> _logger;

    public WarehouseHealthService(
        IWarehouseConnectionFactory connectionFactory,
        ILogger<WarehouseHealthService> logger)
    {
        _connectionFactory = connectionFactory;
        _logger = logger;
    }

    public async Task<WarehouseFreshnessDto> GetFreshnessAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    MAX(lifecycle_evaluated_at) AS LatestLifecycleEvaluatedAt,
                    COUNT(*) AS CanonicalOpportunityCount
                FROM gold.fct_opportunities;
                """;

            var result = await connection.QuerySingleAsync<(DateTimeOffset? LatestLifecycleEvaluatedAt, long CanonicalOpportunityCount)>(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            return new WarehouseFreshnessDto(
                IsReachable: true,
                LatestLifecycleEvaluatedAt: result.LatestLifecycleEvaluatedAt,
                CanonicalOpportunityCount: result.CanonicalOpportunityCount,
                ErrorMessage: null);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception exception)
        {
            var category = exception switch
            {
                NpgsqlException => "database",
                TimeoutException => "timeout",
                _ => "unexpected"
            };
            _logger.LogWarning(
                "Warehouse freshness query failed. Category={Category} Dependency=warehouse_gold",
                category);
            return new WarehouseFreshnessDto(
                IsReachable: false,
                LatestLifecycleEvaluatedAt: null,
                CanonicalOpportunityCount: null,
                ErrorMessage: "Warehouse connection unavailable or Gold schema not yet populated.");
        }
    }
}
