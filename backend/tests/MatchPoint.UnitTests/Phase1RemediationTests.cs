using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.Validators;
using MatchPoint.Infrastructure.Configuration;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;

namespace MatchPoint.UnitTests;

public sealed class Phase1RemediationTests
{
    [Fact]
    public void ClickHouse_legacy_database_alias_is_supported_without_exposing_configuration()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["CLICKHOUSE_HOST"] = "https://analytics.invalid",
                ["CLICKHOUSE_DB"] = "warehouse",
                ["CLICKHOUSE_ENABLED"] = "true"
            })
            .Build();

        var options = ClickHouseOptions.FromConfiguration(configuration);

        Assert.True(options.Enabled);
        Assert.NotNull(options.Database);
        Assert.Equal("https", options.ToEndpointUri(new TestHostEnvironment("Production")).Scheme);
    }

    [Fact]
    public void ClickHouse_insecure_transport_requires_explicit_development_approval()
    {
        var options = new ClickHouseOptions
        {
            Enabled = true,
            Host = "http://analytics.invalid",
            Database = "warehouse"
        };

        Assert.Throws<InvalidOperationException>(() => options.Validate(new TestHostEnvironment("Production")));

        options.AllowInsecureDevelopmentTransport = true;
        options.Validate(new TestHostEnvironment("Development"));
    }

    [Fact]
    public void ClickHouse_endpoint_rejects_non_http_schemes()
    {
        var options = new ClickHouseOptions
        {
            Enabled = true,
            Host = "file://analytics.invalid",
            Database = "warehouse"
        };

        Assert.Throws<InvalidOperationException>(() => options.ToEndpointUri(new TestHostEnvironment("Testing")));
    }

    [Fact]
    public void Opportunity_search_rejects_unbounded_query_and_filter_cardinality()
    {
        var limits = new ApiProtectionOptions { MaxSearchQueryLength = 4, MaxFilterValues = 1 };
        var validator = new OpportunitySearchRequestValidator(limits);
        var result = validator.Validate(new OpportunitySearchRequest
        {
            Q = "12345",
            OpportunityTypes = ["internship", "training"]
        });

        Assert.Contains(result.Errors, error => error.PropertyName == nameof(OpportunitySearchRequest.Q));
        Assert.Contains(result.Errors, error => error.PropertyName == nameof(OpportunitySearchRequest.OpportunityTypes));
    }

    [Fact]
    public void Recommendations_reject_unbounded_filter_values()
    {
        var validator = new RecommendationQueryRequestValidator(new ApiProtectionOptions { MaxFilterValues = 1 });
        var result = validator.Validate(new RecommendationQueryRequest
        {
            OpportunityTypes = ["internship", "training"]
        });

        Assert.Contains(result.Errors, error => error.PropertyName == nameof(RecommendationQueryRequest.OpportunityTypes));
    }

    private sealed class TestHostEnvironment(string environmentName) : IHostEnvironment
    {
        public string EnvironmentName { get; set; } = environmentName;
        public string ApplicationName { get; set; } = "Phase1Tests";
        public string ContentRootPath { get; set; } = AppContext.BaseDirectory;
        public Microsoft.Extensions.FileProviders.IFileProvider ContentRootFileProvider { get; set; } =
            new Microsoft.Extensions.FileProviders.NullFileProvider();
    }
}
