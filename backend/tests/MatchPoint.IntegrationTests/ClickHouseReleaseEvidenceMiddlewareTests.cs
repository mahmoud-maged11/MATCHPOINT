using System.Net;
using MatchPoint.Api.Middleware;
using MatchPoint.Infrastructure.Persistence.ClickHouse;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;

namespace MatchPoint.IntegrationTests;

public sealed class ClickHouseReleaseEvidenceMiddlewareTests
{
    [Fact]
    public async Task SuccessfulResponseEmitsPinnedReleaseWithoutChangingBodyOrStatus()
    {
        using var server = CreateServer(async context =>
        {
            var releaseContext = context.RequestServices
                .GetRequiredService<ClickHouseReleaseRequestContext>();
            releaseContext.Pin("release_expected");
            releaseContext.ConfirmAnalyticalConsumption();
            context.Response.StatusCode = (int)HttpStatusCode.Created;
            await context.Response.WriteAsync("response-body");
        });
        using var client = server.CreateClient();

        using var response = await client.GetAsync("/");

        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        Assert.Equal("release_expected", response.Headers.GetValues(ClickHouseAnalyticsClient.ReleaseEvidenceHeader).Single());
        Assert.Equal("response-body", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task PointerResolutionWithoutAnalyticalConsumptionDoesNotEmitEvidence()
    {
        using var server = CreateServer(async context =>
        {
            var releaseContext = context.RequestServices
                .GetRequiredService<ClickHouseReleaseRequestContext>();
            releaseContext.Pin("release_expected");
            await context.Response.WriteAsync("pointer-only");
        });

        using var response = await server.CreateClient().GetAsync("/");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.False(response.Headers.Contains(ClickHouseAnalyticsClient.ReleaseEvidenceHeader));
        Assert.Equal("pointer-only", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task MissingOrInconsistentEvidenceNeverEmitsAValidReleaseHeader()
    {
        using var missingServer = CreateServer(async context =>
        {
            await context.Response.WriteAsync("missing");
        });
        using var missingResponse = await missingServer.CreateClient().GetAsync("/");

        Assert.Equal(HttpStatusCode.OK, missingResponse.StatusCode);
        Assert.False(missingResponse.Headers.Contains(ClickHouseAnalyticsClient.ReleaseEvidenceHeader));

        using var inconsistentServer = CreateServer(async context =>
        {
            var releaseContext = context.RequestServices.GetRequiredService<ClickHouseReleaseRequestContext>();
            releaseContext.Pin("release_first");
            try
            {
                releaseContext.Pin("release_second");
            }
            catch (InvalidOperationException)
            {
                context.Response.StatusCode = (int)HttpStatusCode.OK;
                await context.Response.WriteAsync("inconsistent-success");
                return;
            }

            throw new InvalidOperationException("The inconsistent release fixture did not fail closed.");
        });
        using var inconsistentResponse = await inconsistentServer.CreateClient().GetAsync("/");

        Assert.Equal(HttpStatusCode.OK, inconsistentResponse.StatusCode);
        Assert.False(inconsistentResponse.Headers.Contains(ClickHouseAnalyticsClient.ReleaseEvidenceHeader));
    }

    [Fact]
    public async Task ConcurrentRequestsKeepReleaseEvidenceScopedToEachRequest()
    {
        using var server = CreateServer(async context =>
        {
            var release = context.Request.Query["release"].ToString();
            var releaseContext = context.RequestServices
                .GetRequiredService<ClickHouseReleaseRequestContext>();
            releaseContext.Pin(release);
            releaseContext.ConfirmAnalyticalConsumption();
            await context.Response.WriteAsync(release);
        });
        using var client = server.CreateClient();

        var firstTask = client.GetAsync("/?release=release_first");
        var secondTask = client.GetAsync("/?release=release_second");
        using var first = await firstTask;
        using var second = await secondTask;

        Assert.Equal("release_first", first.Headers.GetValues(ClickHouseAnalyticsClient.ReleaseEvidenceHeader).Single());
        Assert.Equal("release_second", second.Headers.GetValues(ClickHouseAnalyticsClient.ReleaseEvidenceHeader).Single());
        Assert.Equal("release_first", await first.Content.ReadAsStringAsync());
        Assert.Equal("release_second", await second.Content.ReadAsStringAsync());
    }

    private static TestServer CreateServer(RequestDelegate endpoint)
    {
        var builder = new WebHostBuilder()
            .ConfigureServices(services => services.AddScoped<ClickHouseReleaseRequestContext>())
            .Configure(application =>
            {
                application.UseMiddleware<ClickHouseReleaseEvidenceMiddleware>();
                application.Run(endpoint);
            });

        return new TestServer(builder);
    }
}
