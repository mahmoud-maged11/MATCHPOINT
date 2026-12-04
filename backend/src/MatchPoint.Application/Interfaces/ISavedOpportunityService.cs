using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.SavedOpportunities;

namespace MatchPoint.Application.Interfaces;

public interface ISavedOpportunityService
{
    Task<PagedResult<SavedOpportunityDto>> GetSavedAsync(
        Guid userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default);

    Task<SavedOpportunityDto?> GetSavedByOpportunityIdAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default);

    Task<SavedOpportunityDto> SaveAsync(
        Guid userId,
        Guid opportunityId,
        SaveOpportunityRequest? request,
        CancellationToken cancellationToken = default);

    Task RemoveAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default);
}
