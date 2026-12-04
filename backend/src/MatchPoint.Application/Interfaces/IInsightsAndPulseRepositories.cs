using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.DTOs.Insights;

namespace MatchPoint.Application.Interfaces;

/// <summary>
/// Read-only analytics contract backed by PostgreSQL Gold marts initially,
/// designed to be swappable to ClickHouse in a future milestone.
/// </summary>
public interface IInsightsRepository
{
    Task<InsightsOverviewDto> GetOverviewAsync(string? categoryKey = null, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<SkillDemandInsightDto>> GetTopSkillsAsync(string? categoryKey = null, int limit = 30, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<OrganizationInsightDto>> GetTopOrganizationsAsync(int limit = 30, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<CategoryInsightDto>> GetCategoriesAsync(int limit = 50, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<LocationInsightDto>> GetLocationsAsync(int limit = 50, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<TrendPointDto>> GetTrendsAsync(int days = 90, CancellationToken cancellationToken = default);
    Task<WorkModesAndEmploymentInsightDto> GetWorkModesAndEmploymentAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<SourceInsightDto>> GetSourcesAsync(CancellationToken cancellationToken = default);
}

public interface IDataPulseRepository
{
    Task<DataPulseOverviewDto> GetOverviewAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<SourcePulseDto>> GetSourcesPulseAsync(CancellationToken cancellationToken = default);
    Task<DataPulseFreshnessDto> GetFreshnessAsync(int recentRunsLimit = 20, CancellationToken cancellationToken = default);
}
