using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;

namespace MatchPoint.Infrastructure.Configuration;

public sealed class ClickHouseOptions
{
    public const string SectionName = "ClickHouse";

    public bool Enabled { get; set; }
    public string? Host { get; set; }
    public int Port { get; set; } = 8123;
    public string? Database { get; set; }
    public string? Username { get; set; }
    public string? Password { get; set; }
    public int HttpTimeoutSeconds { get; set; } = 5;
    public bool AllowInsecureDevelopmentTransport { get; set; }

    public static ClickHouseOptions FromConfiguration(IConfiguration configuration)
    {
        var section = configuration.GetSection(SectionName);
        var options = section.Get<ClickHouseOptions>() ?? new ClickHouseOptions();

        options.Host = FirstNonEmpty(options.Host, configuration["CLICKHOUSE_HOST"]);
        options.Port = ReadInt(configuration, $"{SectionName}:Port", "CLICKHOUSE_PORT", options.Port);
        options.Database = FirstNonEmpty(
            options.Database,
            configuration["CLICKHOUSE_DATABASE"],
            configuration["CLICKHOUSE_DB"]);
        options.Username = FirstNonEmpty(options.Username, configuration["CLICKHOUSE_USER"]);
        options.Password = FirstNonEmpty(options.Password, configuration["CLICKHOUSE_PASSWORD"]);
        var explicitEnabled = configuration[$"{SectionName}:Enabled"]
            ?? configuration["CLICKHOUSE_ENABLED"];
        options.Enabled = explicitEnabled is not null
            ? bool.TryParse(explicitEnabled, out var enabled) && enabled
            : !string.IsNullOrWhiteSpace(options.Host);

        return options;
    }

    public void Validate(IHostEnvironment environment)
    {
        if (!Enabled)
            return;

        if (string.IsNullOrWhiteSpace(Host))
            throw new InvalidOperationException("ClickHouse is enabled but its host is not configured.");
        if (string.IsNullOrWhiteSpace(Database))
            throw new InvalidOperationException("ClickHouse is enabled but its database is not configured.");
        if (Port is < 1 or > 65535)
            throw new InvalidOperationException("ClickHouse is enabled but its port is invalid.");
        if (HttpTimeoutSeconds is < 1 or > 120)
            throw new InvalidOperationException("ClickHouse HTTP timeout must be between 1 and 120 seconds.");
        if (!string.IsNullOrWhiteSpace(Username) && Password is null)
            throw new InvalidOperationException("ClickHouse credentials are incomplete.");
        if (string.IsNullOrWhiteSpace(Username) && !string.IsNullOrWhiteSpace(Password))
            throw new InvalidOperationException("ClickHouse credentials are incomplete.");

        var endpoint = ToEndpointUri(environment);
        if (endpoint.Scheme != Uri.UriSchemeHttps && !IsApprovedInsecureDevelopment(environment))
            throw new InvalidOperationException("ClickHouse must use HTTPS outside explicitly approved isolated development transport.");
    }

    public Uri ToEndpointUri(IHostEnvironment environment)
    {
        if (string.IsNullOrWhiteSpace(Host))
            throw new InvalidOperationException("ClickHouse host is not configured.");

        var host = Host.Trim();
        if (!host.Contains("://", StringComparison.Ordinal))
            host = $"http://{host}";

        if (!Uri.TryCreate(host, UriKind.Absolute, out var uri)
            || (uri.Scheme != Uri.UriSchemeHttp && uri.Scheme != Uri.UriSchemeHttps)
            || string.IsNullOrWhiteSpace(uri.Host))
        {
            throw new InvalidOperationException("ClickHouse host is not a valid HTTP endpoint.");
        }

        return new UriBuilder(uri) { Port = Port }.Uri;
    }

    public bool IsApprovedInsecureDevelopment(IHostEnvironment environment) =>
        AllowInsecureDevelopmentTransport
        && environment.EnvironmentName is "Development" or "Testing";

    private static string? FirstNonEmpty(params string?[] values) =>
        values.FirstOrDefault(value => !string.IsNullOrWhiteSpace(value));

    private static int ReadInt(IConfiguration configuration, string sectionKey, string environmentKey, int fallback)
    {
        return int.TryParse(configuration[sectionKey] ?? configuration[environmentKey], out var value)
            ? value
            : fallback;
    }
}
