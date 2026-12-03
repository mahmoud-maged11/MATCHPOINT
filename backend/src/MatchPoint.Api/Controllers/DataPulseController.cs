using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("api/v1/data-pulse")]
[Produces("application/json")]
[EnableRateLimiting("public-read")]
public class DataPulseController : ControllerBase
{
    private readonly IDataPulseRepository _dataPulseRepository;

    public DataPulseController(IDataPulseRepository dataPulseRepository)
    {
        _dataPulseRepository = dataPulseRepository;
    }

    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<DataPulseOverviewDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetOverview(CancellationToken cancellationToken)
    {
        var data = await _dataPulseRepository.GetOverviewAsync(cancellationToken);
        return Ok(ApiResponse<DataPulseOverviewDto>.Ok(data));
    }

    [HttpGet("sources")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<SourcePulseDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSources(CancellationToken cancellationToken)
    {
        var data = await _dataPulseRepository.GetSourcesPulseAsync(cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<SourcePulseDto>>.Ok(data));
    }

    [HttpGet("freshness")]
    [ProducesResponseType(typeof(ApiResponse<DataPulseFreshnessDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetFreshness(
        [FromQuery(Name = "recent_runs")] int recentRuns = 20,
        CancellationToken cancellationToken = default)
    {
        var data = await _dataPulseRepository.GetFreshnessAsync(recentRuns, cancellationToken);
        return Ok(ApiResponse<DataPulseFreshnessDto>.Ok(data));
    }
}
