using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;

namespace MatchPoint.Application.Interfaces;

public interface IOpportunityRepository
{
    Task<PagedResult<OpportunitySummaryDto>> SearchAsync(
        OpportunitySearchRequest request,
        CancellationToken cancellationToken = default);

    Task<OpportunityDetailDto?> GetByIdAsync(
        Guid opportunityId,
        CancellationToken cancellationToken = default);

    Task<IReadOnlyList<OpportunitySourceDetailDto>?> GetSourcesByOpportunityIdAsync(
        Guid opportunityId,
        CancellationToken cancellationToken = default);

    Task<OpportunityFiltersMetadataDto> GetFiltersMetadataAsync(
        CancellationToken cancellationToken = default);

    Task<IReadOnlyDictionary<Guid, OpportunityDetailDto>> GetBatchWithFallbackAsync(
        IReadOnlyCollection<(Guid OpportunityId, Guid PrimarySourceListingId)> references,
        CancellationToken cancellationToken = default);

    Task<IReadOnlyList<OpportunitySummaryDto>> GetRecommendationCandidatesAsync(
        string[] skillKeys,
        string[] categoryKeys,
        string[]? opportunityTypes,
        string[]? workModes,
        bool includeUnknownStatus,
        int maxCandidates = 300,
        CancellationToken cancellationToken = default);
}
