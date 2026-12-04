using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.DTOs.Insights;

namespace MatchPoint.UnitTests;

public class InsightsAndPulseTests
{
    [Fact]
    public void InsightsOverview_DefaultScopeNote_DisclosesLimitations()
    {
        var overview = new InsightsOverviewDto();
        Assert.Contains("8 supported MATCHPOINT sources", overview.DatasetScopeNote);
        Assert.Contains("not represent the entire Egyptian job market", overview.DatasetScopeNote);
    }

    [Fact]
    public void DataPulseOverview_DefaultOrchestrationStatus_IsHonest()
    {
        var pulse = new DataPulseOverviewDto();
        Assert.Equal("not_integrated", pulse.OrchestrationStatus);
    }
}
