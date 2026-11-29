using FluentValidation;
using MatchPoint.Api.Extensions;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Auth;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/users")]
[Authorize]
[Produces("application/json")]
public class UsersController : ControllerBase
{
    private readonly IAuthService _authService;
    private readonly IUserProfileService _profileService;
    private readonly IValidator<UpdateCareerProfileRequest> _updateProfileValidator;
    private readonly IValidator<AddUserSkillRequest> _addSkillValidator;

    public UsersController(
        IAuthService authService,
        IUserProfileService profileService,
        IValidator<UpdateCareerProfileRequest> updateProfileValidator,
        IValidator<AddUserSkillRequest> addSkillValidator)
    {
        _authService = authService;
        _profileService = profileService;
        _updateProfileValidator = updateProfileValidator;
        _addSkillValidator = addSkillValidator;
    }

    [HttpGet("me")]
    [ProducesResponseType(typeof(ApiResponse<UserSummaryDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetMe(CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var user = await _authService.GetCurrentUserAsync(userId, cancellationToken);
        return Ok(ApiResponse<UserSummaryDto>.Ok(user));
    }

    [HttpGet("me/profile")]
    [ProducesResponseType(typeof(ApiResponse<CareerProfileDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetProfile(CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var profile = await _profileService.GetProfileAsync(userId, cancellationToken);
        return Ok(ApiResponse<CareerProfileDto>.Ok(profile));
    }

    [HttpPatch("me/profile")]
    [ProducesResponseType(typeof(ApiResponse<CareerProfileDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> UpdateProfile(
        [FromBody] UpdateCareerProfileRequest request,
        CancellationToken cancellationToken)
    {
        await _updateProfileValidator.ValidateAndThrowAsync(request, cancellationToken);
        var userId = User.GetRequiredUserId();
        var profile = await _profileService.UpdateProfileAsync(userId, request, cancellationToken);
        return Ok(ApiResponse<CareerProfileDto>.Ok(profile));
    }

    [HttpGet("me/skills")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<UserSkillDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSkills(CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        var skills = await _profileService.GetSkillsAsync(userId, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<UserSkillDto>>.Ok(skills));
    }

    [HttpPost("me/skills")]
    [ProducesResponseType(typeof(ApiResponse<UserSkillDto>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status409Conflict)]
    public async Task<IActionResult> AddSkill(
        [FromBody] AddUserSkillRequest request,
        CancellationToken cancellationToken)
    {
        await _addSkillValidator.ValidateAndThrowAsync(request, cancellationToken);
        var userId = User.GetRequiredUserId();
        var skill = await _profileService.AddSkillAsync(userId, request, cancellationToken);
        return StatusCode(StatusCodes.Status201Created, ApiResponse<UserSkillDto>.Ok(skill));
    }

    [HttpDelete("me/skills/{skillKey}")]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> RemoveSkill(string skillKey, CancellationToken cancellationToken)
    {
        var userId = User.GetRequiredUserId();
        await _profileService.RemoveSkillAsync(userId, skillKey, cancellationToken);
        return Ok(ApiResponse<object>.Ok(new { message = "Skill removed." }));
    }
}
