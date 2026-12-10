using MatchPoint.Application.DTOs.Insights;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.ClickHouse;

namespace MatchPoint.Infrastructure.Repositories;

public sealed class ClickHouseInsightsRepository(ClickHouseAnalyticsClient client) : IInsightsRepository
{
    public async Task<InsightsOverviewDto> GetOverviewAsync(string? categoryKey = null, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        var fact = client.Table(release, "fct_opportunities");
        var filter = CategoryFilter(client, release, categoryKey);
        var summary = (await client.QueryAsync<InsightsOverviewDto>($"""
            SELECT count() AS TotalCanonicalOpportunities,
                   countIf(is_active AND is_operationally_eligible) AS ActiveCanonicalOpportunities,
                   countIf(is_expired) AS ExpiredCanonicalOpportunities,
                   countIf(is_closed) AS ClosedCanonicalOpportunities,
                   countIf(is_unknown_status) AS UnknownStatusCanonicalOpportunities,
                   sum(source_count) AS TotalSourceListings,
                   countIf(is_multi_source) AS MultiSourceOpportunities,
                   countIf(has_disclosed_salary) AS DisclosedSalaryOpportunities
            FROM {fact} {filter}
            """, cancellationToken)).Single();
        summary.ByOpportunityType = await client.QueryAsync<CategoryBreakdownDto>($"SELECT opportunity_type AS Label, count() AS CanonicalCount, countIf(is_active AND is_operationally_eligible) AS ActiveCount FROM {fact} {filter} GROUP BY opportunity_type ORDER BY CanonicalCount DESC", cancellationToken);
        summary.ByExperienceLevel = await client.QueryAsync<CategoryBreakdownDto>($"SELECT ifNull(experience_level, 'unknown') AS Label, count() AS CanonicalCount, countIf(is_active AND is_operationally_eligible) AS ActiveCount FROM {fact} {filter} GROUP BY experience_level ORDER BY CanonicalCount DESC", cancellationToken);
        return summary;
    }

    public async Task<IReadOnlyList<SkillDemandInsightDto>> GetTopSkillsAsync(string? categoryKey = null, int limit = 30, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        var mart = client.Table(release, "mart_skill_demand");
        if (string.IsNullOrWhiteSpace(categoryKey))
            return await client.QueryAsync<SkillDemandInsightDto>($"SELECT skill_key AS SkillKey, skill_name AS SkillName, skill_group AS SkillGroup, is_candidate_skill AS IsCandidateSkill, canonical_opportunity_count AS CanonicalOpportunityCount, active_opportunity_count AS ActiveOpportunityCount, share_of_opportunities_with_skills AS ShareOfOpportunitiesWithSkills FROM {mart} ORDER BY canonical_opportunity_count DESC, skill_name ASC LIMIT {Math.Clamp(limit, 1, 100)}", cancellationToken);
        var fact = client.Table(release, "fct_opportunities");
        var bridge = client.Table(release, "bridge_opportunity_skills");
        var categories = client.Table(release, "bridge_opportunity_categories");
        return await client.QueryAsync<SkillDemandInsightDto>($"""
            SELECT ds.skill_key AS SkillKey, ds.skill_name AS SkillName, ds.skill_group AS SkillGroup,
                   ds.is_candidate_skill AS IsCandidateSkill, countDistinct(bs.opportunity_id) AS CanonicalOpportunityCount,
                   countDistinctIf(bs.opportunity_id, fo.is_active AND fo.is_operationally_eligible) AS ActiveOpportunityCount,
                   CAST(NULL, 'Nullable(Decimal(6,4))') AS ShareOfOpportunitiesWithSkills
            FROM {client.Table(release, "dim_skills")} ds
            INNER JOIN {bridge} bs ON ds.skill_key = bs.skill_key
            INNER JOIN {fact} fo ON bs.opportunity_id = fo.opportunity_id
            WHERE bs.opportunity_id IN (SELECT opportunity_id FROM {categories} WHERE category_key = '{client.Literal(categoryKey.Trim())}')
            GROUP BY ds.skill_key, ds.skill_name, ds.skill_group, ds.is_candidate_skill
            ORDER BY CanonicalOpportunityCount DESC, ds.skill_name ASC LIMIT {Math.Clamp(limit, 1, 100)}
            """, cancellationToken);
    }

    public async Task<IReadOnlyList<OrganizationInsightDto>> GetTopOrganizationsAsync(int limit = 30, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<OrganizationInsightDto>($"SELECT organization_key AS OrganizationKey, organization_name AS OrganizationName, canonical_opportunity_count AS CanonicalOpportunityCount, active_opportunity_count AS ActiveOpportunityCount FROM {client.Table(release, "dim_organizations")} WHERE has_canonical_opportunities ORDER BY canonical_opportunity_count DESC, organization_name ASC LIMIT {Math.Clamp(limit, 1, 100)}", cancellationToken);
    }

    public async Task<IReadOnlyList<CategoryInsightDto>> GetCategoriesAsync(int limit = 50, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<CategoryInsightDto>($"SELECT category_key AS CategoryKey, category_name AS CategoryName, canonical_opportunity_count AS CanonicalOpportunityCount, active_opportunity_count AS ActiveOpportunityCount, expired_opportunity_count AS ExpiredOpportunityCount, closed_opportunity_count AS ClosedOpportunityCount, unknown_opportunity_count AS UnknownOpportunityCount, disclosed_salary_opportunity_count AS DisclosedSalaryOpportunityCount FROM {client.Table(release, "mart_opportunities_by_category")} ORDER BY canonical_opportunity_count DESC, category_name ASC LIMIT {Math.Clamp(limit, 1, 200)}", cancellationToken);
    }

    public async Task<IReadOnlyList<LocationInsightDto>> GetLocationsAsync(int limit = 50, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<LocationInsightDto>($"SELECT location_key AS LocationKey, location_display AS LocationDisplay, standardized_city AS StandardizedCity, standardized_governorate AS StandardizedGovernorate, standardized_country AS StandardizedCountry, country_code AS CountryCode, is_online_location_label AS IsOnlineLocationLabel, is_unreported_location AS IsUnreportedLocation, canonical_opportunity_count AS CanonicalOpportunityCount, active_opportunity_count AS ActiveOpportunityCount FROM {client.Table(release, "mart_opportunities_by_location")} ORDER BY canonical_opportunity_count DESC, location_display ASC LIMIT {Math.Clamp(limit, 1, 200)}", cancellationToken);
    }

    public async Task<IReadOnlyList<TrendPointDto>> GetTrendsAsync(int days = 90, CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<TrendPointDto>($"SELECT published_date AS PublishedDate, published_year AS PublishedYear, published_month AS PublishedMonth, opportunity_type AS OpportunityType, effective_status AS EffectiveStatus, canonical_opportunity_count AS CanonicalOpportunityCount, multi_source_opportunity_count AS MultiSourceOpportunityCount, disclosed_salary_opportunity_count AS DisclosedSalaryOpportunityCount FROM {client.Table(release, "mart_opportunity_lifecycle_trends")} WHERE published_date >= today() - INTERVAL {Math.Clamp(days, 1, 365)} DAY ORDER BY published_date ASC, opportunity_type ASC", cancellationToken);
    }

    public async Task<WorkModesAndEmploymentInsightDto> GetWorkModesAndEmploymentAsync(CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return new WorkModesAndEmploymentInsightDto
        {
            WorkModes = await client.QueryAsync<WorkModeBucketDto>($"SELECT work_mode AS WorkMode, {UnreportedBucketExpression("work_mode")}, opportunities_with_work_mode_count AS CanonicalOpportunityCount, active_opportunities_count AS ActiveOpportunityCount FROM {client.Table(release, "mart_opportunities_by_work_mode")} ORDER BY opportunities_with_work_mode_count DESC", cancellationToken),
            EmploymentTypes = await client.QueryAsync<EmploymentTypeBucketDto>($"SELECT employment_type AS EmploymentType, {UnreportedBucketExpression("employment_type")}, opportunities_with_employment_type_count AS CanonicalOpportunityCount, active_opportunities_count AS ActiveOpportunityCount FROM {client.Table(release, "mart_opportunities_by_employment_type")} ORDER BY opportunities_with_employment_type_count DESC", cancellationToken)
        };
    }

    public async Task<IReadOnlyList<SourceInsightDto>> GetSourcesAsync(CancellationToken cancellationToken = default)
    {
        var release = await RequiredRelease(cancellationToken);
        return await client.QueryAsync<SourceInsightDto>($"SELECT source_name AS SourceName, source_display_name AS SourceDisplayName, source_authority_rank AS SourceAuthorityRank, total_source_listings AS TotalSourceListings, canonical_opportunities_contributed AS CanonicalOpportunitiesContributed, primary_canonical_opportunities AS PrimaryCanonicalOpportunities, multi_source_listings AS MultiSourceListings, primary_active_opportunities AS PrimaryActiveOpportunities FROM {client.Table(release, "mart_opportunities_by_source")} WHERE is_analytics_eligible = true ORDER BY source_authority_rank ASC", cancellationToken);
    }

    private async Task<ClickHouseRelease> RequiredRelease(CancellationToken cancellationToken) => await client.GetActiveReleaseAsync(cancellationToken) ?? throw new InvalidOperationException("ClickHouse active release is unavailable.");

    private static string CategoryFilter(ClickHouseAnalyticsClient client, ClickHouseRelease release, string? categoryKey) => string.IsNullOrWhiteSpace(categoryKey) ? string.Empty : $"WHERE opportunity_id IN (SELECT opportunity_id FROM {client.Table(release, "bridge_opportunity_categories")} WHERE category_key = '{client.Literal(categoryKey.Trim())}')";

    internal static string UnreportedBucketExpression(string column) =>
        $"toBool(ifNull({column} = 'unreported', 0)) AS IsUnreportedBucket";
}
