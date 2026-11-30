using System.Text.Json;
using MatchPoint.Infrastructure.Persistence.ClickHouse;
using MatchPoint.Infrastructure.Repositories;

namespace MatchPoint.UnitTests;

public class ClickHouseAnalyticsClientTests
{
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
}
