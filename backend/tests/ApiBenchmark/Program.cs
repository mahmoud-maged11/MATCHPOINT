using System.Diagnostics;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

var baseUrl = Environment.GetEnvironmentVariable("MATCHPOINT_BENCHMARK_BASE_URL") ?? "http://127.0.0.1:18000";
using var client = new HttpClient { BaseAddress = new Uri(baseUrl), Timeout = TimeSpan.FromSeconds(30) };

var suffix = Guid.NewGuid().ToString("N");
var email = $"benchmark.{suffix}@example.invalid";
var password = "M!atchpoint9-Benchmark";
var register = await client.PostAsync("/api/v1/auth/register", Json(new { email, password, full_name = "Benchmark User" }));
register.EnsureSuccessStatusCode();
var login = await client.PostAsync("/api/v1/auth/login", Json(new { email, password }));
login.EnsureSuccessStatusCode();
var loginJson = JsonDocument.Parse(await login.Content.ReadAsStringAsync());
var accessToken = loginJson.RootElement.GetProperty("data").GetProperty("access_token").GetString()!;
using var bearer = new HttpRequestMessage(HttpMethod.Get, "/api/v1/opportunities?page=1&page_size=1");
var opportunityResponse = await client.SendAsync(bearer);
opportunityResponse.EnsureSuccessStatusCode();
var opportunityJson = JsonDocument.Parse(await opportunityResponse.Content.ReadAsStringAsync());
var opportunityId = opportunityJson.RootElement.GetProperty("data").GetProperty("items")[0].GetProperty("opportunity_id").GetString()!;

var endpoints = new[]
{
    new Endpoint("discovery", $"/api/v1/opportunities?page=1&page_size=10", false),
    new Endpoint("search-filter", "/api/v1/opportunities?q=python&page=1&page_size=10", false),
    new Endpoint("details", $"/api/v1/opportunities/{opportunityId}", false),
    new Endpoint("recommendations", "/api/v1/recommendations?page=1&page_size=10", true),
    new Endpoint("match", $"/api/v1/opportunities/{opportunityId}/match", true),
    new Endpoint("skill-gap", $"/api/v1/opportunities/{opportunityId}/skill-gap", true),
    new Endpoint("insights", "/api/v1/insights/overview", false),
    new Endpoint("data-pulse", "/api/v1/data-pulse/freshness?recent_runs=5", false)
};

var results = new List<object>();
foreach (var endpoint in endpoints)
{
    for (var i = 0; i < 5; i++)
        _ = await SendAsync(endpoint, accessToken);

    foreach (var concurrency in new[] { 1, 4 })
    {
        var samples = new List<Measurement>();
        for (var round = 0; round < 25; round++)
        {
            var tasks = Enumerable.Range(0, concurrency)
                .Select(_ => SendAsync(endpoint, accessToken))
                .ToArray();
            samples.AddRange(await Task.WhenAll(tasks));
        }

        var latencies = samples.Where(x => x.StatusCode is >= 200 and < 400).Select(x => x.ElapsedMs).OrderBy(x => x).ToArray();
        results.Add(new
        {
            endpoint = endpoint.Name,
            concurrency,
            requests = samples.Count,
            errors = samples.Count(x => x.StatusCode is < 200 or >= 400),
            error_rate = Math.Round(samples.Count(x => x.StatusCode is < 200 or >= 400) / (double)samples.Count, 4),
            p50_ms = Percentile(latencies, 0.50),
            p95_ms = Percentile(latencies, 0.95),
            p99_ms = Percentile(latencies, 0.99),
            max_ms = latencies.Length == 0 ? 0 : Math.Round(latencies[^1], 2)
        });
    }
}

Console.WriteLine(JsonSerializer.Serialize(new
{
    benchmark = "api-local-acceptance",
    base_url = baseUrl,
    warmup_requests_per_endpoint = 5,
    measured_rounds_per_concurrency = 25,
    concurrency_levels = new[] { 1, 4 },
    endpoints = results
}, new JsonSerializerOptions { WriteIndented = true }));

async Task<Measurement> SendAsync(Endpoint endpoint, string token)
{
    using var request = new HttpRequestMessage(HttpMethod.Get, endpoint.Path);
    if (endpoint.Authenticated)
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
    var stopwatch = Stopwatch.StartNew();
    try
    {
        using var response = await client.SendAsync(request);
        _ = await response.Content.ReadAsByteArrayAsync();
        stopwatch.Stop();
        return new Measurement((int)response.StatusCode, stopwatch.Elapsed.TotalMilliseconds);
    }
    catch
    {
        stopwatch.Stop();
        return new Measurement(0, stopwatch.Elapsed.TotalMilliseconds);
    }
}

static StringContent Json(object value) => new(JsonSerializer.Serialize(value), Encoding.UTF8, "application/json");
static double Percentile(double[] values, double percentile)
{
    if (values.Length == 0) return 0;
    var index = Math.Clamp((int)Math.Ceiling(values.Length * percentile) - 1, 0, values.Length - 1);
    return Math.Round(values[index], 2);
}

record Endpoint(string Name, string Path, bool Authenticated);
record Measurement(int StatusCode, double ElapsedMs);
