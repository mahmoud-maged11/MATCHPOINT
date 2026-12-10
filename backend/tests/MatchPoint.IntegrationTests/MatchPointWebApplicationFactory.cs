using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.DataPulse;
using MatchPoint.Application.DTOs.Insights;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace MatchPoint.IntegrationTests;

public class MatchPointWebApplicationFactory : WebApplicationFactory<Program>
{
    private readonly string _dbName = $"MatchPointTestDb_{Guid.NewGuid():N}";
    private readonly Lazy<string?> _sqlTestConnection = new(() =>
        SqlServerTestGuard.Prepare(
            Environment.GetEnvironmentVariable("MATCHPOINT_TEST_SQLSERVER")));

    public static readonly Guid ActiveOpportunityId = Guid.Parse("11111111-1111-1111-1111-111111111111");
    public static readonly Guid ActivePrimaryListingId = Guid.Parse("22222222-2222-2222-2222-222222222222");
    public static readonly Guid ExpiredOpportunityId = Guid.Parse("33333333-3333-3333-3333-333333333333");
    public static readonly Guid ExpiredPrimaryListingId = Guid.Parse("44444444-4444-4444-4444-444444444444");
    public static readonly Guid TrainingOpportunityId = Guid.Parse("55555555-5555-5555-5555-555555555555");
    public static readonly Guid TrainingPrimaryListingId = Guid.Parse("66666666-6666-6666-6666-666666666666");

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");

        builder.UseSetting("ConnectionStrings:ApplicationDatabase", "Server=localhost;Database=UnusedInTest;");
        builder.UseSetting("ConnectionStrings:WarehouseDatabase", "Host=localhost;Database=UnusedInTest;");
        builder.UseSetting("Jwt:SecretKey", "integration-test-jwt-signing-key-at-least-32-chars!");
        builder.UseSetting("Jwt:Issuer", "MatchPoint.Api");
        builder.UseSetting("Jwt:Audience", "MatchPoint.Client");

        builder.ConfigureServices(services =>
        {
            // Replace SQL Server DbContext with isolated EF Core InMemory database
            services.RemoveAll<DbContextOptions<ApplicationDbContext>>();
            services.RemoveAll<IDbContextOptionsConfiguration<ApplicationDbContext>>();
            var sqlTestConnection = _sqlTestConnection.Value;

            services.AddDbContext<ApplicationDbContext>(options =>
            {
                if (sqlTestConnection is null)
                    options.UseInMemoryDatabase(_dbName);
                else
                    options.UseSqlServer(sqlTestConnection, sql =>
                        sql.MigrationsAssembly(
                            typeof(ApplicationDbContext).Assembly.FullName));
            });

            // Replace Warehouse repositories with deterministic read-only test stubs
            services.RemoveAll<IOpportunityRepository>();
            services.RemoveAll<ITaxonomyRepository>();
            services.RemoveAll<IInsightsRepository>();
            services.RemoveAll<IDataPulseRepository>();
            services.RemoveAll<IWarehouseHealthService>();

            services.AddSingleton<IOpportunityRepository, StubOpportunityRepository>();
            services.AddSingleton<ITaxonomyRepository, StubTaxonomyRepository>();
            services.AddSingleton<IInsightsRepository, StubInsightsRepository>();
            services.AddSingleton<IDataPulseRepository, StubDataPulseRepository>();
            services.AddSingleton<IWarehouseHealthService, StubWarehouseHealthService>();
        });
    }

    private static OpportunityDetailDto CreateActiveOpportunity() => new()
    {
        OpportunityId = ActiveOpportunityId,
        PrimarySourceListingId = ActivePrimaryListingId,
        Title = "Senior Backend Engineer (.NET / PostgreSQL)",
        Organization = "MatchPoint Labs",
        OpportunityType = "job",
        Location = new OpportunityLocationDto { Display = "Cairo, Egypt", City = "Cairo", Country = "Egypt", CountryCode = "EG" },
        WorkModes = ["hybrid", "remote"],
        EmploymentTypes = ["full_time"],
        Categories = ["Software Engineering"],
        RequiredSkills = ["C#", "PostgreSQL", "Docker"],
        Experience = new OpportunityExperienceDto { Level = "senior", YearsMin = 4, YearsMax = 7 },
        Salary = new OpportunitySalaryDto { Min = 30000, Max = 45000, Midpoint = 37500, Currency = "EGP", Period = "monthly", HasDisclosedSalary = true },
        Lifecycle = new OpportunityLifecycleDto { EffectiveStatus = "active", PrimaryEffectiveStatus = "active", LifecycleEvaluatedAt = DateTimeOffset.UtcNow },
        PrimarySourceName = "wuzzuf",
        PrimarySourceUrl = "https://wuzzuf.net/jobs/p/123",
        SourceCount = 2,
        IsMultiSource = true,
        SourceNames = ["forasna", "wuzzuf"],
        Sources = new OpportunitySourcesSummaryDto
        {
            PrimarySourceName = "wuzzuf",
            PrimarySourceUrl = "https://wuzzuf.net/jobs/p/123",
            SourceCount = 2,
            AllSourceUrls =
            [
                new OpportunitySourceLinkDto { SourceName = "wuzzuf", SourceListingId = ActivePrimaryListingId, SourceUrl = "https://wuzzuf.net/jobs/p/123", IsPrimarySource = true, MatchMethod = "multi_signal_composite", EffectiveStatus = "active" }
            ]
        }
    };

    private static OpportunityDetailDto CreateExpiredOpportunity() => new()
    {
        OpportunityId = ExpiredOpportunityId,
        PrimarySourceListingId = ExpiredPrimaryListingId,
        Title = "Expired Data Engineering Internship",
        Organization = "ITIDA",
        OpportunityType = "internship",
        RequiredSkills = ["Python", "SQL"],
        Lifecycle = new OpportunityLifecycleDto { EffectiveStatus = "expired", PrimaryEffectiveStatus = "expired", LifecycleEvaluatedAt = DateTimeOffset.UtcNow },
        PrimarySourceName = "itida",
        PrimarySourceUrl = "https://itida.gov.eg/programs/1",
        SourceCount = 1,
        SourceNames = ["itida"]
    };

    private static OpportunityDetailDto CreateTrainingOpportunity() => new()
    {
        OpportunityId = TrainingOpportunityId,
        PrimarySourceListingId = TrainingPrimaryListingId,
        Title = "Full-Stack Web Development Bootcamp",
        Organization = "ITIDA",
        OpportunityType = "training",
        ApplicantEligibilityRaw = "Egyptian university students and recent graduates",
        Location = new OpportunityLocationDto { Display = "Online", IsOnlineLocationLabel = true },
        WorkModes = ["remote"],
        Categories = ["Software Engineering"],
        RequiredSkills = ["React", "SQL"],
        Dates = new OpportunityDatesDto
        {
            PublishedAt = DateTimeOffset.UtcNow.AddDays(-2),
            Deadline = DateTimeOffset.UtcNow.AddDays(14),
            DeadlineRaw = "2026-12-24",
            DeadlinePrecision = "day",
            IsDeadlineReliable = true
        },
        Lifecycle = new OpportunityLifecycleDto { EffectiveStatus = "active", PrimaryEffectiveStatus = "active", LifecycleEvaluatedAt = DateTimeOffset.UtcNow },
        PrimarySourceName = "egyincs",
        PrimarySourceUrl = "https://egyincs.com/courses/fullstack",
        SourceCount = 1,
        SourceNames = ["egyincs"],
        Sources = new OpportunitySourcesSummaryDto
        {
            PrimarySourceName = "egyincs",
            PrimarySourceUrl = "https://egyincs.com/courses/fullstack",
            SourceCount = 1,
            AllSourceUrls =
            [
                new OpportunitySourceLinkDto
                {
                    SourceName = "egyincs",
                    SourceListingId = TrainingPrimaryListingId,
                    SourceUrl = "https://egyincs.com/courses/fullstack",
                    IsPrimarySource = true,
                    MatchMethod = "single_source",
                    EffectiveStatus = "active"
                }
            ]
        }
    };

    private class StubOpportunityRepository : IOpportunityRepository
    {
        public Task<PagedResult<OpportunitySummaryDto>> SearchAsync(OpportunitySearchRequest request, CancellationToken cancellationToken = default)
        {
            var all = new List<OpportunitySummaryDto> { CreateActiveOpportunity(), CreateTrainingOpportunity() };
            var filtered = request.OpportunityTypes is { Length: > 0 }
                ? all.Where(o => request.OpportunityTypes.Contains(o.OpportunityType, StringComparer.OrdinalIgnoreCase)).ToList()
                : [CreateActiveOpportunity()];
            return Task.FromResult(new PagedResult<OpportunitySummaryDto>
            {
                Items = filtered,
                Total = filtered.Count,
                Page = request.Page,
                PageSize = request.PageSize
            });
        }

        public Task<OpportunityDetailDto?> GetByIdAsync(Guid opportunityId, CancellationToken cancellationToken = default)
        {
            if (opportunityId == ActiveOpportunityId) return Task.FromResult<OpportunityDetailDto?>(CreateActiveOpportunity());
            if (opportunityId == ExpiredOpportunityId) return Task.FromResult<OpportunityDetailDto?>(CreateExpiredOpportunity());
            if (opportunityId == TrainingOpportunityId) return Task.FromResult<OpportunityDetailDto?>(CreateTrainingOpportunity());
            return Task.FromResult<OpportunityDetailDto?>(null);
        }

        public Task<IReadOnlyList<OpportunitySourceDetailDto>?> GetSourcesByOpportunityIdAsync(Guid opportunityId, CancellationToken cancellationToken = default)
        {
            if (opportunityId == TrainingOpportunityId)
            {
                IReadOnlyList<OpportunitySourceDetailDto> trainingSources =
                [
                    new OpportunitySourceDetailDto
                    {
                        SourceListingId = TrainingPrimaryListingId,
                        OpportunityId = TrainingOpportunityId,
                        SourceName = "egyincs",
                        SourceDisplayName = "EgyIncs",
                        SourceOpportunityId = "lp_course_1",
                        SourceUrl = "https://egyincs.com/courses/fullstack",
                        IsPrimarySource = true,
                        SourceAuthorityRank = 5,
                        SourceTitle = "Full-Stack Web Development Bootcamp",
                        SourceOpportunityType = "training",
                        ObservedStatus = "active",
                        EffectiveStatus = "active"
                    }
                ];
                return Task.FromResult<IReadOnlyList<OpportunitySourceDetailDto>?>(trainingSources);
            }
            if (opportunityId != ActiveOpportunityId) return Task.FromResult<IReadOnlyList<OpportunitySourceDetailDto>?>(null);
            IReadOnlyList<OpportunitySourceDetailDto> list =
            [
                new OpportunitySourceDetailDto
                {
                    SourceListingId = ActivePrimaryListingId,
                    OpportunityId = ActiveOpportunityId,
                    SourceName = "wuzzuf",
                    SourceDisplayName = "Wuzzuf",
                    SourceOpportunityId = "123",
                    SourceUrl = "https://wuzzuf.net/jobs/p/123",
                    IsPrimarySource = true,
                    SourceAuthorityRank = 5,
                    SourceTitle = "Senior Backend Engineer",
                    SourceOpportunityType = "job",
                    ObservedStatus = "active",
                    EffectiveStatus = "active"
                }
            ];
            return Task.FromResult<IReadOnlyList<OpportunitySourceDetailDto>?>(list);
        }

        public Task<OpportunityFiltersMetadataDto> GetFiltersMetadataAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(new OpportunityFiltersMetadataDto
            {
                Sources = [new SourceFilterOptionDto { SourceName = "wuzzuf", DisplayName = "Wuzzuf", CanonicalCount = 1 }]
            });

        public Task<IReadOnlyDictionary<Guid, OpportunityDetailDto>> GetBatchWithFallbackAsync(
            IReadOnlyCollection<(Guid OpportunityId, Guid PrimarySourceListingId)> references,
            CancellationToken cancellationToken = default)
        {
            var dict = new Dictionary<Guid, OpportunityDetailDto>();
            foreach (var r in references)
            {
                if (r.OpportunityId == ActiveOpportunityId) dict[r.OpportunityId] = CreateActiveOpportunity();
                else if (r.OpportunityId == ExpiredOpportunityId) dict[r.OpportunityId] = CreateExpiredOpportunity();
            }
            return Task.FromResult<IReadOnlyDictionary<Guid, OpportunityDetailDto>>(dict);
        }

        public Task<IReadOnlyList<OpportunitySummaryDto>> GetRecommendationCandidatesAsync(
            string[] skillKeys, string[] categoryKeys, string[]? opportunityTypes, string[]? workModes,
            bool includeUnknownStatus, int maxCandidates = 300, CancellationToken cancellationToken = default)
        {
            IReadOnlyList<OpportunitySummaryDto> list = [CreateActiveOpportunity()];
            return Task.FromResult(list);
        }
    }

    private class StubTaxonomyRepository : ITaxonomyRepository
    {
        private static readonly SkillCatalogDto CSharpSkill = new()
        {
            SkillKey = "skill_csharp_sha256",
            SkillName = "C#",
            SkillGroup = "Programming Languages",
            CanonicalOpportunityCount = 10,
            ActiveOpportunityCount = 8
        };

        public Task<IReadOnlyList<SkillCatalogDto>> SearchSkillsAsync(string? query, int limit = 50, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<SkillCatalogDto>>([CSharpSkill]);

        public Task<SkillCatalogDto?> FindSkillByKeyOrNameAsync(string keyOrName, CancellationToken cancellationToken = default) =>
            Task.FromResult(keyOrName.Equals("C#", StringComparison.OrdinalIgnoreCase) || keyOrName == CSharpSkill.SkillKey ? CSharpSkill : null);

        public Task<IReadOnlyList<CategoryCatalogDto>> SearchCategoriesAsync(string? query, int limit = 50, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<CategoryCatalogDto>>([new CategoryCatalogDto { CategoryKey = "cat_sw", CategoryName = "Software Engineering" }]);
    }

    private class StubInsightsRepository : IInsightsRepository
    {
        public Task<InsightsOverviewDto> GetOverviewAsync(string? categoryKey = null, CancellationToken cancellationToken = default) =>
            Task.FromResult(new InsightsOverviewDto { TotalCanonicalOpportunities = 22164, ActiveCanonicalOpportunities = 18000, TotalSourceListings = 22202 });
        public Task<IReadOnlyList<SkillDemandInsightDto>> GetTopSkillsAsync(string? categoryKey = null, int limit = 30, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<SkillDemandInsightDto>>([]);
        public Task<IReadOnlyList<OrganizationInsightDto>> GetTopOrganizationsAsync(int limit = 30, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<OrganizationInsightDto>>([]);
        public Task<IReadOnlyList<CategoryInsightDto>> GetCategoriesAsync(int limit = 50, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<CategoryInsightDto>>([]);
        public Task<IReadOnlyList<LocationInsightDto>> GetLocationsAsync(int limit = 50, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<LocationInsightDto>>([]);
        public Task<IReadOnlyList<TrendPointDto>> GetTrendsAsync(int days = 90, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<TrendPointDto>>([]);
        public Task<WorkModesAndEmploymentInsightDto> GetWorkModesAndEmploymentAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(new WorkModesAndEmploymentInsightDto());
        public Task<IReadOnlyList<SourceInsightDto>> GetSourcesAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<SourceInsightDto>>([]);
    }

    private class StubDataPulseRepository : IDataPulseRepository
    {
        public Task<DataPulseOverviewDto> GetOverviewAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(new DataPulseOverviewDto { SupportedSourcesCount = 8, TotalCanonicalOpportunities = 22164, TotalSourceListings = 22202 });
        public Task<IReadOnlyList<SourcePulseDto>> GetSourcesPulseAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<SourcePulseDto>>([]);
        public Task<DataPulseFreshnessDto> GetFreshnessAsync(int recentRunsLimit = 20, CancellationToken cancellationToken = default) =>
            Task.FromResult(new DataPulseFreshnessDto { WarehouseLifecycleEvaluatedAt = DateTimeOffset.UtcNow });
    }

    private class StubWarehouseHealthService : IWarehouseHealthService
    {
        public Task<WarehouseFreshnessDto> GetFreshnessAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(new WarehouseFreshnessDto(true, DateTimeOffset.UtcNow, 22164, null));
    }
}
