using System.Net.Http;
using System.Net.Http.Headers;
using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Configuration;

namespace MatchPoint.Infrastructure.Persistence.ClickHouse;

public sealed record ClickHouseRelease(string ReleaseId, DateTimeOffset PublishedAt, int TableCount);

public sealed class ClickHouseAnalyticsClient(
    IHttpClientFactory httpClientFactory,
    IConfiguration configuration,
    ClickHouseReleaseRequestContext releaseContext)
{
    public const string ReleaseEvidenceHeader = "X-MatchPoint-ClickHouse-Release";
    public const int RequiredReleaseTableCount = 20;
    private static readonly Regex SafeRelease = new("^[A-Za-z0-9_]+$", RegexOptions.Compiled);

    public async Task<ClickHouseRelease?> GetActiveReleaseAsync(CancellationToken cancellationToken)
    {
        var rows = await QueryJsonAsync("SELECT release_id, published_at, table_count, status FROM __active_release LIMIT 2 FORMAT JSONEachRow", cancellationToken);
        if (rows.Count == 0) return null;
        if (rows.Count != 1) throw new InvalidOperationException("ClickHouse active release pointer is ambiguous.");
        var row = rows[0];
        var releaseId = row.GetProperty("release_id").GetString();
        var release = new ClickHouseRelease(
            releaseId ?? string.Empty,
            ParseTimestamp(row.GetProperty("published_at")),
            row.GetProperty("table_count").GetInt32());
        if (string.IsNullOrWhiteSpace(releaseId)
            || !SafeRelease.IsMatch(releaseId)
            || release.TableCount != RequiredReleaseTableCount
            || !string.Equals(row.GetProperty("status").GetString(), "published", StringComparison.Ordinal))
        {
            throw new InvalidOperationException("ClickHouse active release pointer is not publishable.");
        }

        releaseContext.Pin(release.ReleaseId);
        return release;
    }

    private static DateTimeOffset ParseTimestamp(JsonElement value)
    {
        var text = value.GetString() ?? throw new FormatException("ClickHouse timestamp is null.");
        if (DateTimeOffset.TryParse(
                text,
                CultureInfo.InvariantCulture,
                DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal,
                out var timestamp))
        {
            return timestamp;
        }

        throw new FormatException("ClickHouse timestamp has an invalid format.");
    }

    public string Table(ClickHouseRelease release, string logicalTable)
    {
        if (!SafeRelease.IsMatch(release.ReleaseId)) throw new InvalidOperationException("Invalid ClickHouse release id.");
        return $"{Quote(Database)}.{Quote(logicalTable + "__release_" + release.ReleaseId)}";
    }

    public string Literal(string value) => value.Replace("\\", "\\\\").Replace("'", "\\'");

    public async Task<IReadOnlyList<T>> QueryAsync<T>(string sql, CancellationToken cancellationToken)
    {
        var rows = await QueryJsonAsync(sql, cancellationToken);
        var result = rows.Select(DeserializeJsonRow<T>).ToList();
        releaseContext.ConfirmAnalyticalConsumption();
        return result;
    }

    internal static T DeserializeJsonRow<T>(JsonElement row)
    {
        var options = new JsonSerializerOptions { PropertyNameCaseInsensitive = true };
        options.Converters.Add(new ClickHouseDateTimeOffsetConverter());
        return JsonSerializer.Deserialize<T>(row.GetRawText(), options)!;
    }

    private string Database => configuration["ClickHouse:Database"] ?? Environment.GetEnvironmentVariable("CLICKHOUSE_DATABASE") ?? throw new InvalidOperationException("ClickHouse database is not configured.");

    private async Task<IReadOnlyList<JsonElement>> QueryJsonAsync(string sql, CancellationToken cancellationToken)
    {
        var host = configuration["ClickHouse:Host"] ?? Environment.GetEnvironmentVariable("CLICKHOUSE_HOST") ?? throw new InvalidOperationException("ClickHouse host is not configured.");
        var port = configuration.GetValue("ClickHouse:Port", 8123);
        var username = configuration["ClickHouse:Username"] ?? Environment.GetEnvironmentVariable("CLICKHOUSE_USER") ?? string.Empty;
        var password = configuration["ClickHouse:Password"] ?? Environment.GetEnvironmentVariable("CLICKHOUSE_PASSWORD") ?? string.Empty;
        var formattedSql = EnsureJsonEachRowFormat(sql);
        using var request = new HttpRequestMessage(HttpMethod.Post, $"{host.TrimEnd('/')}:{port}/?database={Uri.EscapeDataString(Database)}")
        { Content = new StringContent(formattedSql, Encoding.UTF8, "text/plain") };
        if (!string.IsNullOrEmpty(username))
            request.Headers.Authorization = new AuthenticationHeaderValue("Basic", Convert.ToBase64String(Encoding.UTF8.GetBytes($"{username}:{password}")));
        using var response = await httpClientFactory.CreateClient("clickhouse").SendAsync(request, cancellationToken);
        response.EnsureSuccessStatusCode();
        var content = await response.Content.ReadAsStringAsync(cancellationToken);
        return content.Split('\n', StringSplitOptions.RemoveEmptyEntries)
            .Select(line =>
            {
                using var document = JsonDocument.Parse(line);
                return document.RootElement.Clone();
            })
            .ToList();
    }

    private static string Quote(string value) => "`" + value.Replace("`", "``") + "`";

    internal static string EnsureJsonEachRowFormat(string sql) =>
        sql.TrimEnd().EndsWith("FORMAT JSONEachRow", StringComparison.OrdinalIgnoreCase)
            ? sql.TrimEnd()
            : sql.TrimEnd() + "\nFORMAT JSONEachRow";

    private sealed class ClickHouseDateTimeOffsetConverter : JsonConverter<DateTimeOffset>
    {
        public override DateTimeOffset Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            if (reader.TokenType != JsonTokenType.String)
                throw new JsonException("ClickHouse DateTime64 value must be a string or null.");

            var text = reader.GetString();
            if (text is not null && DateTimeOffset.TryParse(text, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out var value))
                return value;

            throw new JsonException("ClickHouse DateTime64 value has an invalid format.");
        }

        public override void Write(Utf8JsonWriter writer, DateTimeOffset value, JsonSerializerOptions options) =>
            writer.WriteStringValue(value.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture));
    }
}
