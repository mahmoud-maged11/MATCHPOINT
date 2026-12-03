using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1")]
[Produces("application/json")]
[EnableRateLimiting("public-read")]
public class TaxonomyController : ControllerBase
{
    private readonly ITaxonomyRepository _taxonomyRepository;

    public TaxonomyController(ITaxonomyRepository taxonomyRepository)
    {
        _taxonomyRepository = taxonomyRepository;
    }

    /// <summary>
    /// Searches standardized candidate skills from gold.dim_skills.
    /// </summary>
    [HttpGet("skills")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<SkillCatalogDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSkills(
        [FromQuery] string? q,
        [FromQuery] int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var skills = await _taxonomyRepository.SearchSkillsAsync(q, limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<SkillCatalogDto>>.Ok(skills));
    }

    /// <summary>
    /// Searches standardized opportunity categories from gold.dim_categories.
    /// </summary>
    [HttpGet("categories")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<CategoryCatalogDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetCategories(
        [FromQuery] string? q,
        [FromQuery] int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var categories = await _taxonomyRepository.SearchCategoriesAsync(q, limit, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<CategoryCatalogDto>>.Ok(categories));
    }
}
