using MatchPoint.Api.Extensions;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Hosting;

namespace MatchPoint.IntegrationTests;

public class AuthRateLimitEnvironmentTests
{
    [Theory]
    [InlineData("Production", 15)]
    [InlineData("Development", 15)]
    [InlineData("Testing", 1000)]
    public void AuthenticationPermitLimit_IsRaisedOnlyInTesting(string environmentName, int expected)
    {
        var environment = new TestEnvironment { EnvironmentName = environmentName };

        Assert.Equal(expected, ServiceCollectionExtensions.ResolveAuthPermitLimit(environment));
    }

    private sealed class TestEnvironment : IHostEnvironment
    {
        public string EnvironmentName { get; set; } = Environments.Production;
        public string ApplicationName { get; set; } = "MatchPoint.IntegrationTests";
        public string ContentRootPath { get; set; } = AppContext.BaseDirectory;
        public IFileProvider ContentRootFileProvider { get; set; } = new NullFileProvider();
    }
}
