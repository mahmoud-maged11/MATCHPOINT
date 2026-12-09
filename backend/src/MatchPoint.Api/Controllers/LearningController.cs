using FluentValidation;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Exceptions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.Api.Controllers;

/// <summary>
/// Serves training and learning opportunities from the Gold warehouse layer.
/// </summary>
[ApiController]
[Route("api/v1/learning")]
[Authorize]
[Produces("application/json")]
public class LearningController : ControllerBase
{
    private const string LearningOpportunityType = "training";
    private const string LearningNotFoundCode = "LEARNING_OPPORTUNITY_NOT_FOUND";

    private readonly IOpportunityRepository _opportunityRepository;
    private readonly IValidator<OpportunitySearchRequest> _searchValidator;

    public LearningController(
        IOpportunityRepository opportunityRepository,
        IValidator<OpportunitySearchRequest> searchValidator)
    {
        _opportunityRepository = opportunityRepository;
        _searchValidator = searchValidator;
    }

    /// <summary>
    /// Searches, filters, sorts, and paginates eligible training opportunities from the Gold layer.
    /// </summary>
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<PagedResult<OpportunitySummaryDto>>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> Search(
        [FromQuery] string? q,
        [FromQuery(Name = "category")] string[]? categoryKeys,
        [FromQuery(Name = "source")] string[]? sources,
        [FromQuery(Name = "work_mode")] string[]? workModes,
        [FromQuery(Name = "page")] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        [FromQuery(Name = "sort")] string sort = "newest",
        CancellationToken cancellationToken = default)
    {
        var request = new OpportunitySearchRequest
        {
            Q = q,
            OpportunityTypes = [LearningOpportunityType],
            CategoryKeys = categoryKeys,
            Sources = sources,
            WorkModes = workModes,
            Page = page,
            PageSize = pageSize,
            Sort = sort
        };

        await _searchValidator.ValidateAndThrowAsync(request, cancellationToken);

        var result = await _opportunityRepository.SearchAsync(request, cancellationToken);
        return Ok(ApiResponse<PagedResult<OpportunitySummaryDto>>.Ok(result));
    }

    /// <summary>
    /// Returns detailed information for a single training opportunity.
    /// </summary>
    [HttpGet("{id:guid}")]
    [ProducesResponseType(typeof(ApiResponse<OpportunityDetailDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetById(Guid id, CancellationToken cancellationToken)
    {
        var opportunity = await GetRequiredTrainingOpportunityAsync(id, cancellationToken);
        return Ok(ApiResponse<OpportunityDetailDto>.Ok(opportunity));
    }

    /// <summary>
    /// Returns all source listings and enrollment links backing a training opportunity.
    /// </summary>
    [HttpGet("{id:guid}/sources")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<OpportunitySourceDetailDto>>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetSources(Guid id, CancellationToken cancellationToken)
    {
        await GetRequiredTrainingOpportunityAsync(id, cancellationToken);

        var sources = await _opportunityRepository.GetSourcesByOpportunityIdAsync(id, cancellationToken)
            ?? throw new NotFoundException($"Learning opportunity '{id}' was not found.", LearningNotFoundCode);

        return Ok(ApiResponse<IReadOnlyList<OpportunitySourceDetailDto>>.Ok(sources));
    }

    private async Task<OpportunityDetailDto> GetRequiredTrainingOpportunityAsync(
        Guid id,
        CancellationToken cancellationToken)
    {
        var opportunity = await _opportunityRepository.GetByIdAsync(id, cancellationToken);
        if (opportunity is null ||
            !string.Equals(opportunity.OpportunityType, LearningOpportunityType, StringComparison.OrdinalIgnoreCase))
        {
            throw new NotFoundException($"Learning opportunity '{id}' was not found.", LearningNotFoundCode);
        }

        return opportunity;
    }
}
