using System.Text.Json;
using Npgsql;

namespace MatchPoint.Infrastructure.Persistence.Warehouse;

public static class WarehouseQueryHelper
{
    private static readonly JsonSerializerOptions SnakeCaseJsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
    };

    /// <summary>
    /// Retries once on transient PostgreSQL lock/deadlock errors (55P03 / 40P01)
    /// that can occur briefly during atomic dbt Gold table swaps.
    /// </summary>
    public static async Task<T> ExecuteWithLockRetryAsync<T>(Func<Task<T>> operation)
    {
        try
        {
            return await operation();
        }
        catch (PostgresException ex) when (ex.SqlState is "55P03" or "40P01")
        {
            await Task.Delay(150);
            return await operation();
        }
    }

    /// <summary>
    /// Preserves SQL NULL vs confirmed empty JSON array [] distinction.
    /// </summary>
    public static List<string>? ParseNullableStringList(string? json)
    {
        if (json is null)
            return null;

        return JsonSerializer.Deserialize<List<string>>(json, SnakeCaseJsonOptions) ?? [];
    }

    public static List<string> ParseStringList(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return [];

        return JsonSerializer.Deserialize<List<string>>(json, SnakeCaseJsonOptions) ?? [];
    }

    public static List<T> ParseObjectList<T>(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return [];

        return JsonSerializer.Deserialize<List<T>>(json, SnakeCaseJsonOptions) ?? [];
    }
}
