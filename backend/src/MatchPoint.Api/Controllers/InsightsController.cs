using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Insights;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/insights")]
[Produces("application/json")]
[EnableRateLimiting("public-read")]
public class InsightsController : ControllerBase
{
    private readonly IInsightsRepository _insightsRepository;

    public InsightsController(IInsightsRepository insightsRepository)
    {
        _insightsRepository = insightsRepository;
    }

    [HttpGet("overview")]
    [ProducesResponseType(typeof(ApiResponse<InsightsOverviewDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetOverview(
        [FromQuery(Name = "category_key")] string? categoryKey,
        CancellationToken cancellationToken)
    {
        var data = await _insightsRepository.GetOverviewAsync(categoryKey, cancellationToken);
        return Ok(ApiResponse<InsightsOverviewDto>.Ok(data));
    }

    [HttpGet("skills")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<SkillDemandInsightDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSkills(
        [FromQuery(Name = "category_key")] string? categoryKey,
        [FromQuery] int limit = 30,
        CancellationToken cancellationToken = default)
    {
        var data = await _insightsRepository.GetTopSkillsAsync(categoryKey, limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<SkillDemandInsightDto>>.Ok(data));
    }

    [HttpGet("organizations")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<OrganizationInsightDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetOrganizations(
        [FromQuery] int limit = 30,
        CancellationToken cancellationToken = default)
    {
        var data = await _insightsRepository.GetTopOrganizationsAsync(limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<OrganizationInsightDto>>.Ok(data));
    }

    [HttpGet("categories")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<CategoryInsightDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetCategories(
        [FromQuery] int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var data = await _insightsRepository.GetCategoriesAsync(limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<CategoryInsightDto>>.Ok(data));
    }

    [HttpGet("locations")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<LocationInsightDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetLocations(
        [FromQuery] int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var data = await _insightsRepository.GetLocationsAsync(limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<LocationInsightDto>>.Ok(data));
    }

    [HttpGet("trends")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<TrendPointDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetTrends(
        [FromQuery] int days = 90,
        CancellationToken cancellationToken = default)
    {
        var data = await _insightsRepository.GetTrendsAsync(days, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<TrendPointDto>>.Ok(data));
    }

    [HttpGet("work-modes")]
    [ProducesResponseType(typeof(ApiResponse<WorkModesAndEmploymentInsightDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetWorkModes(CancellationToken cancellationToken)
    {
        var data = await _insightsRepository.GetWorkModesAndEmploymentAsync(cancellationToken);
        return Ok(ApiResponse<WorkModesAndEmploymentInsightDto>.Ok(data));
    }

    [HttpGet("sources")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<SourceInsightDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSources(CancellationToken cancellationToken)
    {
        var data = await _insightsRepository.GetSourcesAsync(cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<SourceInsightDto>>.Ok(data));
    }
}
