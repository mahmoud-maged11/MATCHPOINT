using Dapper;
using MatchPoint.Application.DTOs.Insights;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.Warehouse;

namespace MatchPoint.Infrastructure.Repositories;

public class PostgresInsightsRepository : IInsightsRepository
{
    private readonly IWarehouseConnectionFactory _connectionFactory;

    public PostgresInsightsRepository(IWarehouseConnectionFactory connectionFactory)
    {
        _connectionFactory = connectionFactory;
    }

    public async Task<InsightsOverviewDto> GetOverviewAsync(
        string? categoryKey = null,
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var hasCategory = !string.IsNullOrWhiteSpace(categoryKey);
            var categoryFilter = hasCategory
                ? """
                  WHERE EXISTS (
                      SELECT 1 FROM gold.bridge_opportunity_categories bc
                      WHERE bc.opportunity_id = fo.opportunity_id
                        AND bc.category_key = @CategoryKey
                  )
                  """
                : string.Empty;

            var sql = $"""
                SELECT
                    COUNT(*) AS TotalCanonicalOpportunities,
                    COUNT(*) FILTER (WHERE fo.is_active AND fo.is_operationally_eligible) AS ActiveCanonicalOpportunities,
                    COUNT(*) FILTER (WHERE fo.is_expired) AS ExpiredCanonicalOpportunities,
                    COUNT(*) FILTER (WHERE fo.is_closed) AS ClosedCanonicalOpportunities,
                    COUNT(*) FILTER (WHERE fo.is_unknown_status) AS UnknownStatusCanonicalOpportunities,
                    COALESCE(SUM(fo.source_count), 0) AS TotalSourceListings,
                    COUNT(*) FILTER (WHERE fo.is_multi_source) AS MultiSourceOpportunities,
                    COUNT(*) FILTER (WHERE fo.has_disclosed_salary) AS DisclosedSalaryOpportunities
                FROM gold.fct_opportunities fo
                {categoryFilter};

                SELECT
                    fo.opportunity_type AS Label,
                    COUNT(*) AS CanonicalCount,
                    COUNT(*) FILTER (WHERE fo.is_active AND fo.is_operationally_eligible) AS ActiveCount
                FROM gold.fct_opportunities fo
                {categoryFilter}
                GROUP BY fo.opportunity_type
                ORDER BY CanonicalCount DESC;

                SELECT
                    COALESCE(fo.experience_level, 'unknown') AS Label,
                    COUNT(*) AS CanonicalCount,
                    COUNT(*) FILTER (WHERE fo.is_active AND fo.is_operationally_eligible) AS ActiveCount
                FROM gold.fct_opportunities fo
                {categoryFilter}
                GROUP BY COALESCE(fo.experience_level, 'unknown')
                ORDER BY CanonicalCount DESC;
                """;

            using var multi = await connection.QueryMultipleAsync(
                new CommandDefinition(
                    sql,
                    new { CategoryKey = hasCategory ? categoryKey!.Trim() : null },
                    commandTimeout: 5,
                    cancellationToken: cancellationToken));

            var summary = await multi.ReadSingleAsync<InsightsOverviewDto>();
            summary.ByOpportunityType = (await multi.ReadAsync<CategoryBreakdownDto>()).ToList();
            summary.ByExperienceLevel = (await multi.ReadAsync<CategoryBreakdownDto>()).ToList();

            return summary;
        });
    }

    public async Task<IReadOnlyList<SkillDemandInsightDto>> GetTopSkillsAsync(
        string? categoryKey = null,
        int limit = 30,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 100);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            if (string.IsNullOrWhiteSpace(categoryKey))
            {
                const string martSql = """
                    SELECT
                        skill_key AS SkillKey,
                        skill_name AS SkillName,
                        skill_group AS SkillGroup,
                        is_candidate_skill AS IsCandidateSkill,
                        canonical_opportunity_count AS CanonicalOpportunityCount,
                        active_opportunity_count AS ActiveOpportunityCount,
                        share_of_opportunities_with_skills AS ShareOfOpportunitiesWithSkills
                    FROM gold.mart_skill_demand
                    ORDER BY canonical_opportunity_count DESC, skill_name ASC
                    LIMIT @Limit;
                    """;

                var rows = await connection.QueryAsync<SkillDemandInsightDto>(
                    new CommandDefinition(martSql, new { Limit = boundedLimit }, commandTimeout: 5, cancellationToken: cancellationToken));
                return rows.ToList();
            }

            const string filteredSql = """
                SELECT
                    ds.skill_key AS SkillKey,
                    ds.skill_name AS SkillName,
                    ds.skill_group AS SkillGroup,
                    ds.is_candidate_skill AS IsCandidateSkill,
                    COUNT(DISTINCT bs.opportunity_id) AS CanonicalOpportunityCount,
                    COUNT(DISTINCT bs.opportunity_id) FILTER (WHERE fo.is_active AND fo.is_operationally_eligible) AS ActiveOpportunityCount,
                    NULL::NUMERIC AS ShareOfOpportunitiesWithSkills
                FROM gold.dim_skills ds
                INNER JOIN gold.bridge_opportunity_skills bs
                    ON ds.skill_key = bs.skill_key
                INNER JOIN gold.fct_opportunities fo
                    ON bs.opportunity_id = fo.opportunity_id
                WHERE EXISTS (
                    SELECT 1 FROM gold.bridge_opportunity_categories bc
                    WHERE bc.opportunity_id = fo.opportunity_id
                      AND bc.category_key = @CategoryKey
                )
                GROUP BY ds.skill_key, ds.skill_name, ds.skill_group, ds.is_candidate_skill
                ORDER BY CanonicalOpportunityCount DESC, ds.skill_name ASC
                LIMIT @Limit;
                """;

            var filteredRows = await connection.QueryAsync<SkillDemandInsightDto>(
                new CommandDefinition(
                    filteredSql,
                    new { CategoryKey = categoryKey.Trim(), Limit = boundedLimit },
                    commandTimeout: 5,
                    cancellationToken: cancellationToken));

            return filteredRows.ToList();
        });
    }

    public async Task<IReadOnlyList<OrganizationInsightDto>> GetTopOrganizationsAsync(
        int limit = 30,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 100);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    organization_key AS OrganizationKey,
                    organization_name AS OrganizationName,
                    canonical_opportunity_count AS CanonicalOpportunityCount,
                    active_opportunity_count AS ActiveOpportunityCount
                FROM gold.dim_organizations
                WHERE has_canonical_opportunities = TRUE
                ORDER BY canonical_opportunity_count DESC, organization_name ASC
                LIMIT @Limit;
                """;

            var rows = await connection.QueryAsync<OrganizationInsightDto>(
                new CommandDefinition(sql, new { Limit = boundedLimit }, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<IReadOnlyList<CategoryInsightDto>> GetCategoriesAsync(
        int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 200);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    category_key AS CategoryKey,
                    category_name AS CategoryName,
                    canonical_opportunity_count AS CanonicalOpportunityCount,
                    active_opportunity_count AS ActiveOpportunityCount,
                    expired_opportunity_count AS ExpiredOpportunityCount,
                    closed_opportunity_count AS ClosedOpportunityCount,
                    unknown_opportunity_count AS UnknownOpportunityCount,
                    disclosed_salary_opportunity_count AS DisclosedSalaryOpportunityCount
                FROM gold.mart_opportunities_by_category
                ORDER BY canonical_opportunity_count DESC, category_name ASC
                LIMIT @Limit;
                """;

            var rows = await connection.QueryAsync<CategoryInsightDto>(
                new CommandDefinition(sql, new { Limit = boundedLimit }, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<IReadOnlyList<LocationInsightDto>> GetLocationsAsync(
        int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 200);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    location_key AS LocationKey,
                    location_display AS LocationDisplay,
                    standardized_city AS StandardizedCity,
                    standardized_governorate AS StandardizedGovernorate,
                    standardized_country AS StandardizedCountry,
                    country_code AS CountryCode,
                    is_online_location_label AS IsOnlineLocationLabel,
                    is_unreported_location AS IsUnreportedLocation,
                    canonical_opportunity_count AS CanonicalOpportunityCount,
                    active_opportunity_count AS ActiveOpportunityCount
                FROM gold.mart_opportunities_by_location
                ORDER BY canonical_opportunity_count DESC, location_display ASC
                LIMIT @Limit;
                """;

            var rows = await connection.QueryAsync<LocationInsightDto>(
                new CommandDefinition(sql, new { Limit = boundedLimit }, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<IReadOnlyList<TrendPointDto>> GetTrendsAsync(
        int days = 90,
        CancellationToken cancellationToken = default)
    {
        var boundedDays = Math.Clamp(days, 1, 365);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    t.published_date AS PublishedDate,
                    t.published_year AS PublishedYear,
                    t.published_month AS PublishedMonth,
                    t.opportunity_type AS OpportunityType,
                    t.effective_status AS EffectiveStatus,
                    t.canonical_opportunity_count AS CanonicalOpportunityCount,
                    t.multi_source_opportunity_count AS MultiSourceOpportunityCount,
                    t.disclosed_salary_opportunity_count AS DisclosedSalaryOpportunityCount
                FROM gold.mart_opportunity_lifecycle_trends t
                INNER JOIN gold.dim_dates dd
                    ON t.published_date_key = dd.date_key
                WHERE dd.is_within_standard_calendar_range = TRUE
                  AND t.published_date >= (CURRENT_DATE - (@Days * INTERVAL '1 day'))
                ORDER BY t.published_date ASC, t.opportunity_type ASC;
                """;

            var rows = await connection.QueryAsync<TrendPointDto>(
                new CommandDefinition(sql, new { Days = boundedDays }, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<WorkModesAndEmploymentInsightDto> GetWorkModesAndEmploymentAsync(
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    work_mode AS WorkMode,
                    work_mode = 'unreported' AS IsUnreportedBucket,
                    SUM(opportunities_with_work_mode_count) AS CanonicalOpportunityCount,
                    SUM(active_opportunities_count) AS ActiveOpportunityCount
                FROM gold.mart_opportunities_by_work_mode
                GROUP BY work_mode
                ORDER BY SUM(opportunities_with_work_mode_count) DESC;

                SELECT
                    employment_type AS EmploymentType,
                    employment_type = 'unreported' AS IsUnreportedBucket,
                    SUM(opportunities_with_employment_type_count) AS CanonicalOpportunityCount,
                    SUM(active_opportunities_count) AS ActiveOpportunityCount
                FROM gold.mart_opportunities_by_employment_type
                GROUP BY employment_type
                ORDER BY SUM(opportunities_with_employment_type_count) DESC;
                """;

            using var multi = await connection.QueryMultipleAsync(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            return new WorkModesAndEmploymentInsightDto
            {
                WorkModes = (await multi.ReadAsync<WorkModeBucketDto>()).ToList(),
                EmploymentTypes = (await multi.ReadAsync<EmploymentTypeBucketDto>()).ToList()
            };
        });
    }

    public async Task<IReadOnlyList<SourceInsightDto>> GetSourcesAsync(CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    source_name AS SourceName,
                    source_display_name AS SourceDisplayName,
                    source_authority_rank AS SourceAuthorityRank,
                    total_source_listings AS TotalSourceListings,
                    canonical_opportunities_contributed AS CanonicalOpportunitiesContributed,
                    primary_canonical_opportunities AS PrimaryCanonicalOpportunities,
                    multi_source_listings AS MultiSourceListings,
                    primary_active_opportunities AS PrimaryActiveOpportunities
                FROM gold.mart_opportunities_by_source
                WHERE is_active_collection = TRUE
                ORDER BY source_authority_rank ASC;
                """;

            var rows = await connection.QueryAsync<SourceInsightDto>(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }
}
