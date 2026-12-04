using MatchPoint.Application.Common;
using MatchPoint.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.Api.Controllers;

[ApiController]
[Route("health")]
[Produces("application/json")]
public class HealthController : ControllerBase
{
    private readonly IWarehouseHealthService _warehouseHealthService;

    public HealthController(IWarehouseHealthService warehouseHealthService)
    {
        _warehouseHealthService = warehouseHealthService;
    }

    /// <summary>
    /// Returns the latest Data Warehouse Gold layer evaluation timestamp and canonical opportunity count.
    /// </summary>
    [HttpGet("data-freshness")]
    [ProducesResponseType(typeof(ApiResponse<WarehouseFreshnessDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetDataFreshness(CancellationToken cancellationToken)
    {
        var freshness = await _warehouseHealthService.GetFreshnessAsync(cancellationToken);
        return Ok(ApiResponse<WarehouseFreshnessDto>.Ok(freshness));
    }
}
