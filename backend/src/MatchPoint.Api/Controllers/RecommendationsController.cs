using MatchPoint.Api.Extensions;
using FluentValidation;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/recommendations")]
[Authorize]
[Produces("application/json")]
public class RecommendationsController : ControllerBase
{
    private readonly IRecommendationService _recommendationService;
    private readonly IValidator<RecommendationQueryRequest> _validator;

    public RecommendationsController(
        IRecommendationService recommendationService,
        IValidator<RecommendationQueryRequest> validator)
    {
        _recommendationService = recommendationService;
        _validator = validator;
    }

    /// <summary>
    /// Returns personalized opportunity recommendations with explainable match scores,
    /// or a graceful fallback feed for users with incomplete profiles.
    /// </summary>
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<RecommendationFeedDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> GetRecommendations(
        [FromQuery(Name = "opportunity_type")] string[]? opportunityTypes,
        [FromQuery(Name = "work_mode")] string[]? workModes,
        [FromQuery(Name = "include_unknown_status")] bool includeUnknownStatus = false,
        [FromQuery(Name = "page")] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        var userId = User.GetRequiredUserId();
        var request = new RecommendationQueryRequest
        {
            OpportunityTypes = opportunityTypes,
            WorkModes = workModes,
            IncludeUnknownStatus = includeUnknownStatus,
            Page = page,
            PageSize = pageSize
        };

        await _validator.ValidateAndThrowAsync(request, cancellationToken);
        var feed = await _recommendationService.GetRecommendationsAsync(userId, request, cancellationToken);
        return Ok(ApiResponse<RecommendationFeedDto>.Ok(feed));
    }
}
