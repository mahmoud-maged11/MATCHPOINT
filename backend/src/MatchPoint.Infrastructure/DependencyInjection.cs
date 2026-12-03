using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Entities;
using MatchPoint.Infrastructure.Authentication;
using MatchPoint.Infrastructure.Configuration;
using MatchPoint.Infrastructure.Persistence.Application;
using MatchPoint.Infrastructure.Persistence.Warehouse;
using MatchPoint.Infrastructure.Persistence.ClickHouse;
using MatchPoint.Infrastructure.Repositories;
using MatchPoint.Infrastructure.Services;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Options;

namespace MatchPoint.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddInfrastructure(
        this IServiceCollection services,
        IConfiguration configuration,
        IHostEnvironment environment)
    {
        var appConnStr = configuration.GetConnectionString("ApplicationDatabase")
            ?? throw new InvalidOperationException("Connection string 'ApplicationDatabase' is not configured.");
        var warehouseConnStr = configuration.GetConnectionString("WarehouseDatabase")
            ?? throw new InvalidOperationException("Connection string 'WarehouseDatabase' is not configured.");

        services.Configure<JwtOptions>(configuration.GetSection(JwtOptions.SectionName));
        services.Configure<CorsOptions>(configuration.GetSection(CorsOptions.SectionName));
        var clickHouseOptions = ClickHouseOptions.FromConfiguration(configuration);
        clickHouseOptions.Validate(environment);
        services.AddSingleton<IOptions<ClickHouseOptions>>(Options.Create(clickHouseOptions));

        services.AddDbContext<ApplicationDbContext>(options =>
            options.UseNpgsql(appConnStr, npgsqlOptions =>
            {
                npgsqlOptions.MigrationsAssembly(typeof(ApplicationDbContext).Assembly.FullName);
                npgsqlOptions.EnableRetryOnFailure(maxRetryCount: 3);
            }));

        services.AddIdentityCore<ApplicationUser>(options =>
            {
                options.Password.RequireDigit = true;
                options.Password.RequireLowercase = true;
                options.Password.RequireUppercase = true;
                options.Password.RequireNonAlphanumeric = false;
                options.Password.RequiredLength = 8;
                options.User.RequireUniqueEmail = true;
                options.Lockout.MaxFailedAccessAttempts = 5;
                options.Lockout.DefaultLockoutTimeSpan = TimeSpan.FromMinutes(15);
            })
            .AddRoles<IdentityRole<Guid>>()
            .AddEntityFrameworkStores<ApplicationDbContext>();

        services.AddScoped<IWarehouseConnectionFactory, NpgsqlWarehouseConnectionFactory>();
        services.AddScoped<IWarehouseHealthService, WarehouseHealthService>();
        services.AddScoped<IOpportunityRepository, WarehouseOpportunityRepository>();
        services.AddScoped<ITaxonomyRepository, WarehouseTaxonomyRepository>();
        var clickHouseEnabled = clickHouseOptions.Enabled;
        services.AddHttpClient("clickhouse", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(clickHouseOptions.HttpTimeoutSeconds);
        });
        services.AddScoped<ClickHouseAnalyticsClient>();
        if (clickHouseEnabled)
        {
            services.AddScoped<IInsightsRepository, ClickHouseInsightsRepository>();
            services.AddScoped<IDataPulseRepository, ClickHouseDataPulseRepository>();
        }
        else
        {
            services.AddScoped<IInsightsRepository, PostgresInsightsRepository>();
            services.AddScoped<IDataPulseRepository, PostgresDataPulseRepository>();
        }
        services.AddScoped<IJwtTokenService, JwtTokenService>();
        services.AddScoped<IAuthService, AuthService>();
        services.AddHostedService<LegacyRefreshTokenMigrationService>();
        services.AddScoped<IUserProfileService, UserProfileService>();
        services.AddScoped<ISavedOpportunityService, SavedOpportunityService>();
        services.AddScoped<IRecommendationService, RecommendationService>();

        services.AddHealthChecks()
            .AddNpgSql(appConnStr, name: "postgres-application", tags: ["db", "postgres", "application"])
            .AddNpgSql(warehouseConnStr, name: "postgres-warehouse", tags: ["db", "postgres", "warehouse"]);

        return services;
    }

}
