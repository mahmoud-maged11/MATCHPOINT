using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Exceptions;

namespace MatchPoint.Infrastructure.Services;

public class RecommendationService : IRecommendationService
{
    private readonly IUserProfileService _profileService;
    private readonly IOpportunityRepository _opportunityRepository;
    private readonly IMatchScoringEngine _scoringEngine;

    public RecommendationService(
        IUserProfileService profileService,
        IOpportunityRepository opportunityRepository,
        IMatchScoringEngine scoringEngine)
    {
        _profileService = profileService;
        _opportunityRepository = opportunityRepository;
        _scoringEngine = scoringEngine;
    }

    public async Task<RecommendationFeedDto> GetRecommendationsAsync(
        Guid userId,
        RecommendationQueryRequest request,
        CancellationToken cancellationToken = default)
    {
        var boundedPage = Math.Max(1, request.Page);
        var boundedPageSize = Math.Clamp(request.PageSize, 1, 50);

        var profile = await _profileService.GetProfileAsync(userId, cancellationToken);
        var isPersonalized = _scoringEngine.HasSufficientProfileForPersonalization(profile);

        var skillKeys = profile.Skills
            .Select(s => s.SkillKey)
            .Where(k => !k.StartsWith("custom:", StringComparison.OrdinalIgnoreCase))
            .Distinct()
            .ToArray();

        var categoryKeys = profile.PreferredCategoryKeys
            .Distinct()
            .ToArray();

        var opportunityTypes = request.OpportunityTypes is { Length: > 0 }
            ? request.OpportunityTypes
            : (profile.PreferredOpportunityTypes.Count > 0 ? profile.PreferredOpportunityTypes.ToArray() : null);

        var workModes = request.WorkModes is { Length: > 0 }
            ? request.WorkModes
            : (profile.PreferredWorkModes.Count > 0 ? profile.PreferredWorkModes.ToArray() : null);

        var candidates = await _opportunityRepository.GetRecommendationCandidatesAsync(
            skillKeys,
            categoryKeys,
            opportunityTypes,
            workModes,
            request.IncludeUnknownStatus,
            maxCandidates: 300,
            cancellationToken: cancellationToken);

        var scored = candidates
            .Select(opp => new RecommendedOpportunityDto
            {
                Opportunity = opp,
                Match = _scoringEngine.Score(profile, opp)
            })
            .ToList();

        List<RecommendedOpportunityDto> ordered;
        if (isPersonalized)
        {
            ordered = scored
                .OrderByDescending(x => x.Opportunity.Lifecycle.EffectiveStatus == "active").ThenByDescending(x => x.Match.OverallScore ?? -1.0)
                .ThenByDescending(x => x.Match.MatchingSkills.Count)
                .ThenByDescending(x => x.Opportunity.Dates.PublishedAt ?? x.Opportunity.FirstSeenAt)
                .ThenBy(x => x.Opportunity.OpportunityId)
                .ToList();
        }
        else
        {
            ordered = scored
                .OrderByDescending(x => x.Opportunity.Lifecycle.EffectiveStatus == "active").ThenByDescending(x => x.Opportunity.Dates.PublishedAt ?? x.Opportunity.FirstSeenAt)
                .ThenBy(x => x.Opportunity.OpportunityId)
                .ToList();
        }

        var total = ordered.Count;
        var pageItems = ordered
            .Skip((boundedPage - 1) * boundedPageSize)
            .Take(boundedPageSize)
            .ToList();

        return new RecommendationFeedDto
        {
            IsPersonalized = isPersonalized,
            FallbackReason = isPersonalized
                ? null
                : "Your career profile has no skills, interests, or preferences yet. Showing recent opportunities until you complete your profile. Availability may be unconfirmed.",
            Results = new PagedResult<RecommendedOpportunityDto>
            {
                Items = pageItems,
                Total = total,
                Page = boundedPage,
                PageSize = boundedPageSize
            }
        };
    }

    public async Task<OpportunityMatchDto> GetOpportunityMatchAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        var profile = await _profileService.GetProfileAsync(userId, cancellationToken);
        var opportunity = await _opportunityRepository.GetByIdAsync(opportunityId, cancellationToken)
            ?? throw new NotFoundException($"Opportunity '{opportunityId}' was not found.", "OPPORTUNITY_NOT_FOUND");

        return _scoringEngine.Score(profile, opportunity);
    }

    public async Task<SkillGapDto> GetSkillGapAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        var profile = await _profileService.GetProfileAsync(userId, cancellationToken);
        var opportunity = await _opportunityRepository.GetByIdAsync(opportunityId, cancellationToken)
            ?? throw new NotFoundException($"Opportunity '{opportunityId}' was not found.", "OPPORTUNITY_NOT_FOUND");

        return _scoringEngine.CalculateSkillGap(profile, opportunity);
    }
}
