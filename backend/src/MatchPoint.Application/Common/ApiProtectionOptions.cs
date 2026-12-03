namespace MatchPoint.Application.Common;

public sealed class ApiProtectionOptions
{
    public const string SectionName = "ApiProtection";

    public int PublicReadPermitLimit { get; set; } = 120;
    public int PublicReadWindowSeconds { get; set; } = 60;
    public int AuthPermitLimit { get; set; } = 15;
    public int AuthWindowSeconds { get; set; } = 60;
    public int MaxSearchQueryLength { get; set; } = 200;
    public int MaxFilterValues { get; set; } = 50;
    public int MaxFilterValueLength { get; set; } = 128;
    public int MaxPage { get; set; } = 10_000;
    public int MaxAnalyticsLimit { get; set; } = 100;
    public int MaxAnalyticsDays { get; set; } = 366;
    public int MaxRecentPipelineRuns { get; set; } = 100;

    public void Validate()
    {
        if (PublicReadPermitLimit < 1 || PublicReadWindowSeconds is < 1 or > 3600
            || AuthPermitLimit < 1 || AuthWindowSeconds is < 1 or > 3600)
            throw new InvalidOperationException("API rate-limit settings are invalid.");
        if (MaxSearchQueryLength is < 1 or > 2000 || MaxFilterValues is < 1 or > 500
            || MaxFilterValueLength is < 1 or > 1000 || MaxPage is < 1 or > 1_000_000
            || MaxAnalyticsLimit is < 1 or > 500 || MaxAnalyticsDays is < 1 or > 3660
            || MaxRecentPipelineRuns is < 1 or > 1000)
            throw new InvalidOperationException("API request-limit settings are invalid.");
    }
}
