using FluentValidation;
using MatchPoint.Api.Extensions;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.SavedOpportunities;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Exceptions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/users/me/saved")]
[Authorize]
[Produces("application/json")]
public class SavedOpportunitiesController : ControllerBase
{
    private readonly ISavedOpportunityService _savedService;
    private readonly IValidator<SaveOpportunityRequest> _saveValidator;

    public SavedOpportunitiesController(
        ISavedOpportunityService savedService,
        IValidator<SaveOpportunityRequest> saveValidator)
    {
        _savedService = savedService;
        _saveValidator = saveValidator;
    }

    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<PagedResult<SavedOpportunityDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSaved(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        var userId = User.GetRequiredUserId();
        var result = await _savedService.GetSavedAsync(userId, page, pageSize, cancellationToken);
        return Ok(ApiResponse<PagedResult<SavedOpportunityDto>>.Ok(result));
    }

    [HttpGet("{id:guid}")]
    [ProducesResponseType(typeof(ApiResponse<SavedOpportunityDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetSavedStatus(Guid id, CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var saved = await _savedService.GetSavedByOpportunityIdAsync(userId, id, cancellationToken)
            ?? throw new NotFoundException($"Opportunity '{id}' is not in your saved list.", "SAVED_OPPORTUNITY_NOT_FOUND");

        return Ok(ApiResponse<SavedOpportunityDto>.Ok(saved));
    }

    [HttpPut("{id:guid}")]
    [ProducesResponseType(typeof(ApiResponse<SavedOpportunityDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Save(
        Guid id,
        [FromBody] SaveOpportunityRequest? request,
        CancellationToken cancellationToken)
    {
        if (request is not null)
            await _saveValidator.ValidateAndThrowAsync(request, cancellationToken);

        var userId = User.GetRequiredUserId();
        var result = await _savedService.SaveAsync(userId, id, request, cancellationToken);
        return Ok(ApiResponse<SavedOpportunityDto>.Ok(result));
    }

    [HttpDelete("{id:guid}")]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Remove(Guid id, CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        await _savedService.RemoveAsync(userId, id, cancellationToken);
        return Ok(ApiResponse<object>.Ok(new { message = "Saved opportunity removed." }));
    }
}
