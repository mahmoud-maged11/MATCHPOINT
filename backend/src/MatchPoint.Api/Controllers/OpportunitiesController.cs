using FluentValidation;
using MatchPoint.Api.Extensions;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Exceptions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/opportunities")]
[Produces("application/json")]
public class OpportunitiesController : ControllerBase
{
    private readonly IOpportunityRepository _opportunityRepository;
    private readonly IValidator<OpportunitySearchRequest> _searchValidator;
    private readonly IRecommendationService _recommendationService;

    public OpportunitiesController(
        IOpportunityRepository opportunityRepository,
        IValidator<OpportunitySearchRequest> searchValidator,
        IRecommendationService recommendationService)
    {
        _opportunityRepository = opportunityRepository;
        _searchValidator = searchValidator;
        _recommendationService = recommendationService;
    }

    /// <summary>
    /// Searches, filters, sorts, and paginates canonical opportunities from the Data Warehouse Gold layer.
    /// </summary>
    [HttpGet]
    [EnableRateLimiting("public-read")]
    [ProducesResponseType(typeof(ApiResponse<PagedResult<OpportunitySummaryDto>>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Search(
        [FromQuery] string? q,
        [FromQuery(Name = "opportunity_type")] string[]? opportunityTypes,
        [FromQuery(Name = "category")] string[]? categoryKeys,
        [FromQuery(Name = "organization")] string[]? organizationKeys,
        [FromQuery(Name = "location")] string[]? locationKeys,
        [FromQuery(Name = "work_mode")] string[]? workModes,
        [FromQuery(Name = "employment_type")] string[]? employmentTypes,
        [FromQuery(Name = "experience_level")] string[]? experienceLevels,
        [FromQuery(Name = "skill")] string[]? skillKeys,
        [FromQuery(Name = "source")] string[]? sources,
        [FromQuery(Name = "status")] string[]? statuses,
        [FromQuery(Name = "published_from")] DateTimeOffset? publishedFrom,
        [FromQuery(Name = "published_to")] DateTimeOffset? publishedTo,
        [FromQuery(Name = "salary_min")] decimal? salaryMin,
        [FromQuery(Name = "salary_max")] decimal? salaryMax,
        [FromQuery(Name = "currency")] string? currency,
        [FromQuery(Name = "has_disclosed_salary")] bool? hasDisclosedSalary,
        [FromQuery(Name = "sort")] string sort = "newest",
        [FromQuery(Name = "page")] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        var request = new OpportunitySearchRequest
        {
            Q = q,
            OpportunityTypes = opportunityTypes,
            CategoryKeys = categoryKeys,
            OrganizationKeys = organizationKeys,
            LocationKeys = locationKeys,
            WorkModes = workModes,
            EmploymentTypes = employmentTypes,
            ExperienceLevels = experienceLevels,
            SkillKeys = skillKeys,
            Sources = sources,
            Statuses = statuses,
            PublishedFrom = publishedFrom,
            PublishedTo = publishedTo,
            SalaryMin = salaryMin,
            SalaryMax = salaryMax,
            Currency = currency,
            HasDisclosedSalary = hasDisclosedSalary,
            Sort = sort,
            Page = page,
            PageSize = pageSize
        };

        await _searchValidator.ValidateAndThrowAsync(request, cancellationToken);

        var result = await _opportunityRepository.SearchAsync(request, cancellationToken);
        return Ok(ApiResponse<PagedResult<OpportunitySummaryDto>>.Ok(result));
    }

    /// <summary>
    /// Returns available filter options and counts derived from the Gold layer.
    /// </summary>
    [HttpGet("filters")]
    [EnableRateLimiting("public-read")]
    [ProducesResponseType(typeof(ApiResponse<OpportunityFiltersMetadataDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetFilters(CancellationToken cancellationToken)
    {
        var filters = await _opportunityRepository.GetFiltersMetadataAsync(cancellationToken);
        return Ok(ApiResponse<OpportunityFiltersMetadataDto>.Ok(filters));
    }

    /// <summary>
    /// Returns detailed information for a single canonical opportunity.
    /// </summary>
    [HttpGet("{id:guid}")]
    [EnableRateLimiting("public-read")]
    [ProducesResponseType(typeof(ApiResponse<OpportunityDetailDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetById(Guid id, CancellationToken cancellationToken)
    {
        var opportunity = await _opportunityRepository.GetByIdAsync(id, cancellationToken)
            ?? throw new NotFoundException($"Opportunity '{id}' was not found.", "OPPORTUNITY_NOT_FOUND");

        return Ok(ApiResponse<OpportunityDetailDto>.Ok(opportunity));
    }

    /// <summary>
    /// Returns all original source listings and application URLs backing a canonical opportunity.
    /// </summary>
    [HttpGet("{id:guid}/sources")]
    [EnableRateLimiting("public-read")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<OpportunitySourceDetailDto>>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetSources(Guid id, CancellationToken cancellationToken)
    {
        var sources = await _opportunityRepository.GetSourcesByOpportunityIdAsync(id, cancellationToken)
            ?? throw new NotFoundException($"Opportunity '{id}' was not found.", "OPPORTUNITY_NOT_FOUND");

        return Ok(ApiResponse<IReadOnlyList<OpportunitySourceDetailDto>>.Ok(sources));
    }

    /// <summary>
    /// Computes an explainable match score for the authenticated user against this opportunity.
    /// </summary>
    [HttpGet("{id:guid}/match")]
    [Authorize]
    [ProducesResponseType(typeof(ApiResponse<OpportunityMatchDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetMatch(Guid id, CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var match = await _recommendationService.GetOpportunityMatchAsync(userId, id, cancellationToken);
        return Ok(ApiResponse<OpportunityMatchDto>.Ok(match));
    }

    /// <summary>
    /// Compares the authenticated user's profile skills against the opportunity's required skills.
    /// </summary>
    [HttpGet("{id:guid}/skill-gap")]
    [Authorize]
    [ProducesResponseType(typeof(ApiResponse<SkillGapDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetSkillGap(Guid id, CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var gap = await _recommendationService.GetSkillGapAsync(userId, id, cancellationToken);
        return Ok(ApiResponse<SkillGapDto>.Ok(gap));
    }
}
