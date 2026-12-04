using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.DTOs.Users;

namespace MatchPoint.Application.Interfaces;

public interface IMatchScoringEngine
{
    OpportunityMatchDto Score(CareerProfileDto profile, OpportunitySummaryDto opportunity);
    SkillGapDto CalculateSkillGap(CareerProfileDto profile, OpportunitySummaryDto opportunity);
    bool HasSufficientProfileForPersonalization(CareerProfileDto profile);
}

public interface IRecommendationService
{
    Task<RecommendationFeedDto> GetRecommendationsAsync(
        Guid userId,
        RecommendationQueryRequest request,
        CancellationToken cancellationToken = default);

    Task<OpportunityMatchDto> GetOpportunityMatchAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default);

    Task<SkillGapDto> GetSkillGapAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default);
}
