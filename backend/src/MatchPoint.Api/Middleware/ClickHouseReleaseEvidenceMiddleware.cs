using MatchPoint.Infrastructure.Persistence.ClickHouse;

namespace MatchPoint.Api.Middleware;

public sealed class ClickHouseReleaseEvidenceMiddleware(RequestDelegate next)
{
    public async Task InvokeAsync(
        HttpContext context,
        ClickHouseReleaseRequestContext releaseContext)
    {
        context.Response.OnStarting(() =>
        {
            if (context.Response.StatusCode is >= 200 and < 300
                && !releaseContext.IsInvalid
                && releaseContext.HasSuccessfulAnalyticalConsumption
                && releaseContext.ReleaseId is { } releaseId)
            {
                context.Response.Headers[ClickHouseAnalyticsClient.ReleaseEvidenceHeader] = releaseId;
            }

            return Task.CompletedTask;
        });

        await next(context);
    }
}
