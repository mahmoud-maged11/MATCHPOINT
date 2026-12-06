using System.Globalization;
using System.Reflection;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Infrastructure.Repositories;

namespace MatchPoint.UnitTests;

public class WarehouseDeadlineProjectionTests
{
    [Theory]
    [InlineData(null)]
    [InlineData("2026-12-06T10:30:00+00:00")]
    [InlineData("9999-12-31T00:00:00+00:00")]
    public void SummaryMapping_PreservesNullableIsoDeadline(string? deadlineIso)
    {
        var repositoryType = typeof(WarehouseOpportunityRepository);
        var rowType = repositoryType.GetNestedType("OpportunityRow", BindingFlags.NonPublic)!;
        var row = Activator.CreateInstance(rowType, nonPublic: true)!;
        rowType.GetProperty("DeadlineIso")!.SetValue(row, deadlineIso);
        var map = repositoryType.GetMethod("MapSummary", BindingFlags.NonPublic | BindingFlags.Static)!;

        var summary = (OpportunitySummaryDto)map.Invoke(null, [row])!;
        var expected = deadlineIso is null ? (DateTimeOffset?)null :
            DateTimeOffset.Parse(deadlineIso, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);

        Assert.Equal(expected, summary.Dates.Deadline);
    }
}
