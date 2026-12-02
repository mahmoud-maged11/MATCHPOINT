using System.Net;
using System.Net.Http;
using System.Text.Json;
using MatchPoint.Infrastructure.Persistence.ClickHouse;
using MatchPoint.Infrastructure.Repositories;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Http;

namespace MatchPoint.UnitTests;

public class ClickHouseAnalyticsClientTests
{
    [Fact]
    public async Task GetActiveReleaseAsync_PinsValidatedReleaseInRequestContext()
    {
        var context = new ClickHouseReleaseRequestContext();
        var client = CreateClient(
            "{\"release_id\":\"release_expected\",\"published_at\":\"2026-12-01T10:00:00Z\",\"table_count\":20,\"status\":\"published\"}\n",
            context);

        var release = await client.GetActiveReleaseAsync(CancellationToken.None);

        Assert.NotNull(release);
        Assert.Equal("release_expected", release!.ReleaseId);
        Assert.Equal("release_expected", context.ReleaseId);
        Assert.Equal(20, release.TableCount);
    }

    [Theory]
    [InlineData("{\"release_id\":\"release_expected\",\"published_at\":\"2026-12-01T10:00:00Z\",\"table_count\":19,\"status\":\"published\"}\n")]
    [InlineData("{\"release_id\":\"release_expected\",\"published_at\":\"2026-12-01T10:00:00Z\",\"table_count\":20,\"status\":\"loading\"}\n")]
    [InlineData("{\"release_id\":\"release_expected\",\"published_at\":\"2026-12-01T10:00:00Z\",\"table_count\":20,\"status\":\"published\"}\n{\"release_id\":\"release_other\",\"published_at\":\"2026-12-01T10:00:00Z\",\"table_count\":20,\"status\":\"published\"}\n")]
    public async Task GetActiveReleaseAsync_RejectsInvalidOrAmbiguousPointer(string body)
    {
        var client = CreateClient(body, new ClickHouseReleaseRequestContext());

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => client.GetActiveReleaseAsync(CancellationToken.None));
    }

    [Fact]
    public void ReleaseRequestContext_RejectsASecondReleaseInOneRequest()
    {
        var context = new ClickHouseReleaseRequestContext();
        context.Pin("release_expected");

        Assert.Throws<InvalidOperationException>(() => context.Pin("release_newer"));
    }

    [Fact]
    public void EnsureJsonEachRowFormat_AppendsFormatToAnalyticalQuery()
    {
        var result = ClickHouseAnalyticsClient.EnsureJsonEachRowFormat("SELECT count() FROM table");

        Assert.Equal("SELECT count() FROM table\nFORMAT JSONEachRow", result);
    }

    [Fact]
    public void EnsureJsonEachRowFormat_DoesNotDuplicateExistingFormat()
    {
        var result = ClickHouseAnalyticsClient.EnsureJsonEachRowFormat("SELECT 1 FORMAT JSONEachRow  ");

        Assert.Equal("SELECT 1 FORMAT JSONEachRow", result);
    }

    [Fact]
    public void UnreportedBucketExpression_ProducesNonNullableBoolean()
    {
        var result = ClickHouseInsightsRepository.UnreportedBucketExpression("work_mode");

        Assert.Equal("toBool(ifNull(work_mode = 'unreported', 0)) AS IsUnreportedBucket", result);
    }

    [Theory]
    [InlineData("true", true)]
    [InlineData("false", false)]
    public void BooleanDtoMapping_PreservesTrueAndFalse(string jsonValue, bool expected)
    {
        var dto = JsonSerializer.Deserialize<BooleanBucketDto>("{\"IsUnreportedBucket\":" + jsonValue + "}");

        Assert.NotNull(dto);
        Assert.Equal(expected, dto!.IsUnreportedBucket);
    }

    [Fact]
    public void UnreportedBucketExpression_NormalizesNullToFalse()
    {
        var result = ClickHouseInsightsRepository.UnreportedBucketExpression("employment_type");

        Assert.Contains("ifNull(employment_type = 'unreported', 0)", result, StringComparison.Ordinal);
    }

    [Fact]
    public void DeserializeJsonRow_ParsesSpaceSeparatedMicrosecondTimestampAsUtc()
    {
        using var document = JsonDocument.Parse("{\"Timestamp\":\"2026-11-29 08:17:28.123456\"}");

        var dto = ClickHouseAnalyticsClient.DeserializeJsonRow<TimestampDto>(document.RootElement);

        Assert.Equal(new DateTimeOffset(2026, 11, 29, 8, 17, 28, TimeSpan.Zero).AddTicks(1_234_560), dto.Timestamp);
        Assert.Equal(TimeSpan.Zero, dto.Timestamp.Offset);
    }

    [Fact]
    public void DeserializeJsonRow_PreservesNullableTimestampNull()
    {
        using var document = JsonDocument.Parse("{\"Timestamp\":null}");

        var dto = ClickHouseAnalyticsClient.DeserializeJsonRow<NullableTimestampDto>(document.RootElement);

        Assert.Null(dto.Timestamp);
    }

    [Fact]
    public void DeserializeJsonRow_RejectsMalformedTimestamp()
    {
        using var document = JsonDocument.Parse("{\"Timestamp\":\"not-a-timestamp\"}");

        Assert.Throws<JsonException>(() => ClickHouseAnalyticsClient.DeserializeJsonRow<TimestampDto>(document.RootElement));
    }

    private sealed class BooleanBucketDto
    {
        public bool IsUnreportedBucket { get; set; }
    }

    private sealed class TimestampDto
    {
        public DateTimeOffset Timestamp { get; set; }
    }

    private sealed class NullableTimestampDto
    {
        public DateTimeOffset? Timestamp { get; set; }
    }

    private static ClickHouseAnalyticsClient CreateClient(
        string body,
        ClickHouseReleaseRequestContext releaseContext)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ClickHouse:Host"] = "http://clickhouse.test",
                ["ClickHouse:Database"] = "acceptance"
            })
            .Build();
        return new ClickHouseAnalyticsClient(
            new FixedHttpClientFactory(body),
            configuration,
            releaseContext);
    }

    private sealed class FixedHttpClientFactory(string body) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) =>
            new(new FixedResponseHandler(body));
    }

    private sealed class FixedResponseHandler(string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(body)
            });
    }
}
