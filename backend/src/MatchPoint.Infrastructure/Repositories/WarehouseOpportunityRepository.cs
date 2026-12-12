using System.Text;
using Dapper;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.Warehouse;

namespace MatchPoint.Infrastructure.Repositories;

public class WarehouseOpportunityRepository : IOpportunityRepository
{
    private readonly IWarehouseConnectionFactory _connectionFactory;

    public WarehouseOpportunityRepository(IWarehouseConnectionFactory connectionFactory)
    {
        _connectionFactory = connectionFactory;
    }

    public async Task<PagedResult<OpportunitySummaryDto>> SearchAsync(
        OpportunitySearchRequest request,
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var parameters = new DynamicParameters();
            // Search serves currently eligible opportunities only. Detail and saved-reference
            // lookups intentionally retain historical canonical IDs.
            var whereBuilder = new StringBuilder("WHERE fo.is_operationally_eligible = TRUE");

            // Status filter: default to 'active' unless 'all' or explicit statuses are provided
            var statuses = request.Statuses?
                .Select(s => s.Trim().ToLowerInvariant())
                .Where(s => !string.IsNullOrEmpty(s))
                .ToArray();

            if (statuses is { Length: > 0 })
            {
                if (!statuses.Contains("all"))
                {
                    whereBuilder.Append(" AND fo.effective_status = ANY(@Statuses)");
                    parameters.Add("Statuses", statuses);
                }
            }
            else
            {
                whereBuilder.Append(" AND fo.effective_status IN ('active', 'unknown')");
            }

            // Full-Text Search (Arabic + English via 'simple' config) + ILIKE fallback
            var hasQuery = !string.IsNullOrWhiteSpace(request.Q);
            if (hasQuery)
            {
                var queryText = request.Q!.Trim();
                parameters.Add("Query", queryText);
                parameters.Add("LikePattern", $"%{queryText}%");

                whereBuilder.Append("""
                     AND (
                        to_tsvector('simple',
                            COALESCE(fo.title, '') || ' ' ||
                            COALESCE(fo.organization, '') || ' ' ||
                            COALESCE(fo.description, '') || ' ' ||
                            COALESCE(fo.requirements, '')
                        ) @@ websearch_to_tsquery('simple', @Query)
                        OR fo.title ILIKE @LikePattern
                        OR fo.organization ILIKE @LikePattern
                     )
                    """);
            }

            if (request.OpportunityTypes is { Length: > 0 })
            {
                whereBuilder.Append(" AND fo.opportunity_type = ANY(@OpportunityTypes)");
                parameters.Add("OpportunityTypes", request.OpportunityTypes);
            }

            if (request.OrganizationKeys is { Length: > 0 })
            {
                whereBuilder.Append(" AND fo.organization_key = ANY(@OrganizationKeys)");
                parameters.Add("OrganizationKeys", request.OrganizationKeys);
            }

            if (request.LocationKeys is { Length: > 0 })
            {
                whereBuilder.Append(" AND fo.location_key = ANY(@LocationKeys)");
                parameters.Add("LocationKeys", request.LocationKeys);
            }

            if (request.ExperienceLevels is { Length: > 0 })
            {
                whereBuilder.Append(" AND fo.experience_level = ANY(@ExperienceLevels)");
                parameters.Add("ExperienceLevels", request.ExperienceLevels);
            }

            if (request.PublishedFrom.HasValue)
            {
                whereBuilder.Append(" AND fo.published_at >= @PublishedFrom");
                parameters.Add("PublishedFrom", request.PublishedFrom.Value);
            }

            if (request.PublishedTo.HasValue)
            {
                whereBuilder.Append(" AND fo.published_at <= @PublishedTo");
                parameters.Add("PublishedTo", request.PublishedTo.Value);
            }

            if (request.HasDisclosedSalary == true)
            {
                whereBuilder.Append(" AND fo.has_disclosed_salary = TRUE");
            }
            else if (request.HasDisclosedSalary == false)
            {
                whereBuilder.Append(" AND fo.has_disclosed_salary = FALSE");
            }

            if (!string.IsNullOrWhiteSpace(request.Currency))
            {
                whereBuilder.Append(" AND fo.currency = @Currency");
                parameters.Add("Currency", request.Currency.Trim().ToUpperInvariant());
            }

            if (request.SalaryMin.HasValue)
            {
                whereBuilder.Append(" AND fo.has_disclosed_salary = TRUE AND COALESCE(fo.salary_max, fo.salary_min) >= @SalaryMin");
                parameters.Add("SalaryMin", request.SalaryMin.Value);
            }

            if (request.SalaryMax.HasValue)
            {
                whereBuilder.Append(" AND fo.has_disclosed_salary = TRUE AND COALESCE(fo.salary_min, fo.salary_max) <= @SalaryMax");
                parameters.Add("SalaryMax", request.SalaryMax.Value);
            }

            // Multi-value bridge filters using EXISTS to prevent row multiplication
            if (request.SkillKeys is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.bridge_opportunity_skills bs
                        WHERE bs.opportunity_id = fo.opportunity_id
                          AND bs.skill_key = ANY(@SkillKeys)
                     )
                    """);
                parameters.Add("SkillKeys", request.SkillKeys);
            }

            if (request.CategoryKeys is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.bridge_opportunity_categories bc
                        WHERE bc.opportunity_id = fo.opportunity_id
                          AND bc.category_key = ANY(@CategoryKeys)
                     )
                    """);
                parameters.Add("CategoryKeys", request.CategoryKeys);
            }

            if (request.WorkModes is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.bridge_opportunity_work_modes bw
                        WHERE bw.opportunity_id = fo.opportunity_id
                          AND bw.work_mode = ANY(@WorkModes)
                     )
                    """);
                parameters.Add("WorkModes", request.WorkModes);
            }

            if (request.EmploymentTypes is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.bridge_opportunity_employment_types be
                        WHERE be.opportunity_id = fo.opportunity_id
                          AND be.employment_type = ANY(@EmploymentTypes)
                     )
                    """);
                parameters.Add("EmploymentTypes", request.EmploymentTypes);
            }

            if (request.Sources is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.fct_opportunity_sources os
                        WHERE os.opportunity_id = fo.opportunity_id
                          AND os.source_name = ANY(@Sources)
                          AND EXISTS (
                              SELECT 1 FROM gold.dim_sources active_source
                              WHERE active_source.source_name = os.source_name
                                AND active_source.is_active_collection = TRUE
                          )
                     )
                    """);
                parameters.Add("Sources", request.Sources);
            }

            var orderByClause = request.Sort.ToLowerInvariant() switch
            {
                "relevance" when hasQuery => """
                    ORDER BY CASE WHEN fo.effective_status = 'active' THEN 0 ELSE 1 END, ts_rank(
                        to_tsvector('simple', COALESCE(fo.title, '') || ' ' || COALESCE(fo.organization, '') || ' ' || COALESCE(fo.description, '')),
                        websearch_to_tsquery('simple', @Query)
                    ) DESC,
                    COALESCE(fo.published_at, fo.first_seen_at) DESC,
                    fo.opportunity_id ASC
                    """,
                "recently_collected" => "ORDER BY CASE WHEN fo.effective_status = 'active' THEN 0 ELSE 1 END, fo.latest_collected_at DESC, fo.opportunity_id ASC",
                _ => "ORDER BY CASE WHEN fo.effective_status = 'active' THEN 0 ELSE 1 END, COALESCE(fo.published_at, fo.first_seen_at) DESC, fo.opportunity_id ASC"
            };

            var offset = (request.Page - 1) * request.PageSize;
            parameters.Add("PageSize", request.PageSize);
            parameters.Add("Offset", offset);

            var whereSql = whereBuilder.ToString();

            var countSql = $"SELECT COUNT(*) FROM gold.fct_opportunities fo {whereSql};";
            var total = await connection.ExecuteScalarAsync<long>(
                new CommandDefinition(countSql, parameters, commandTimeout: 5, cancellationToken: cancellationToken));

            if (total == 0)
            {
                return new PagedResult<OpportunitySummaryDto>
                {
                    Items = Array.Empty<OpportunitySummaryDto>(),
                    Total = 0,
                    Page = request.Page,
                    PageSize = request.PageSize
                };
            }

            var dataSql = $"""
                SELECT
                    fo.opportunity_id AS OpportunityId,
                    fo.primary_source_listing_id AS PrimarySourceListingId,
                    fo.title AS Title,
                    fo.organization AS Organization,
                    fo.organization_key AS OrganizationKey,
                    fo.opportunity_type AS OpportunityType,
                    fo.location_key AS LocationKey,
                    fo.location_display AS LocationDisplay,
                    fo.standardized_city AS StandardizedCity,
                    fo.standardized_governorate AS StandardizedGovernorate,
                    fo.standardized_country AS StandardizedCountry,
                    fo.country_code AS CountryCode,
                    fo.is_online_location_label AS IsOnlineLocationLabel,
                    fo.applicant_eligibility_raw AS ApplicantEligibilityRaw,
                    fo.work_modes::text AS WorkModesJson,
                    fo.employment_types::text AS EmploymentTypesJson,
                    fo.categories::text AS CategoriesJson,
                    fo.required_skills::text AS RequiredSkillsJson,
                    fo.experience_level AS ExperienceLevel,
                    fo.experience_level_raw AS ExperienceLevelRaw,
                    fo.experience_years_min AS ExperienceYearsMin,
                    fo.experience_years_max AS ExperienceYearsMax,
                    fo.salary_min AS SalaryMin,
                    fo.salary_max AS SalaryMax,
                    fo.salary_midpoint AS SalaryMidpoint,
                    fo.currency AS Currency,
                    fo.salary_period AS SalaryPeriod,
                    fo.has_disclosed_salary AS HasDisclosedSalary,
                    fo.published_at AS PublishedAt,
                    fo.published_at_raw AS PublishedAtRaw,
                    fo.published_at_precision AS PublishedAtPrecision,
                    fo.deadline AS DeadlineIso,
                    fo.deadline_raw AS DeadlineRaw,
                    fo.deadline_precision AS DeadlinePrecision,
                    fo.is_deadline_reliable AS IsDeadlineReliable,
                    fo.effective_status AS EffectiveStatus,
                    fo.primary_effective_status AS PrimaryEffectiveStatus,
                    fo.lifecycle_evaluated_at AS LifecycleEvaluatedAt,
                    fo.primary_source_name AS PrimarySourceName,
                    fo.primary_source_url AS PrimarySourceUrl,
                    fo.source_count AS SourceCount,
                    fo.is_multi_source AS IsMultiSource,
                    fo.source_names::text AS SourceNamesJson,
                    fo.first_seen_at AS FirstSeenAt,
                    fo.last_seen_at AS LastSeenAt,
                    fo.latest_collected_at AS LatestCollectedAt
                FROM gold.fct_opportunities fo
                {whereSql}
                {orderByClause}
                LIMIT @PageSize OFFSET @Offset;
                """;

            var rows = await connection.QueryAsync<OpportunityRow>(
                new CommandDefinition(dataSql, parameters, commandTimeout: 5, cancellationToken: cancellationToken));

            var items = rows.Select(MapSummary).ToList();

            return new PagedResult<OpportunitySummaryDto>
            {
                Items = items,
                Total = total,
                Page = request.Page,
                PageSize = request.PageSize
            };
        });
    }

    public async Task<OpportunityDetailDto?> GetByIdAsync(
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    fo.opportunity_id AS OpportunityId,
                    fo.primary_source_listing_id AS PrimarySourceListingId,
                    fo.title AS Title,
                    fo.organization AS Organization,
                    fo.organization_key AS OrganizationKey,
                    fo.description AS Description,
                    fo.requirements AS Requirements,
                    fo.education_level AS EducationLevel,
                    fo.opportunity_type AS OpportunityType,
                    fo.location_key AS LocationKey,
                    fo.location_display AS LocationDisplay,
                    fo.standardized_city AS StandardizedCity,
                    fo.standardized_governorate AS StandardizedGovernorate,
                    fo.standardized_country AS StandardizedCountry,
                    fo.country_code AS CountryCode,
                    fo.is_online_location_label AS IsOnlineLocationLabel,
                    fo.applicant_eligibility_raw AS ApplicantEligibilityRaw,
                    fo.work_modes::text AS WorkModesJson,
                    fo.employment_types::text AS EmploymentTypesJson,
                    fo.categories::text AS CategoriesJson,
                    fo.required_skills::text AS RequiredSkillsJson,
                    fo.experience_level AS ExperienceLevel,
                    fo.experience_level_raw AS ExperienceLevelRaw,
                    fo.experience_years_min AS ExperienceYearsMin,
                    fo.experience_years_max AS ExperienceYearsMax,
                    fo.salary_min AS SalaryMin,
                    fo.salary_max AS SalaryMax,
                    fo.salary_midpoint AS SalaryMidpoint,
                    fo.currency AS Currency,
                    fo.salary_period AS SalaryPeriod,
                    fo.has_disclosed_salary AS HasDisclosedSalary,
                    fo.published_at AS PublishedAt,
                    fo.published_at_raw AS PublishedAtRaw,
                    fo.published_at_precision AS PublishedAtPrecision,
                    fo.deadline AS DeadlineIso,
                    fo.deadline_raw AS DeadlineRaw,
                    fo.deadline_precision AS DeadlinePrecision,
                    fo.is_deadline_reliable AS IsDeadlineReliable,
                    fo.effective_status AS EffectiveStatus,
                    fo.primary_effective_status AS PrimaryEffectiveStatus,
                    fo.lifecycle_evaluated_at AS LifecycleEvaluatedAt,
                    fo.primary_source_name AS PrimarySourceName,
                    fo.primary_source_url AS PrimarySourceUrl,
                    fo.source_count AS SourceCount,
                    fo.is_multi_source AS IsMultiSource,
                    fo.source_names::text AS SourceNamesJson,
                    fo.all_source_urls::text AS AllSourceUrlsJson,
                    fo.has_source_attribute_conflicts AS HasSourceAttributeConflicts,
                    fo.conflicting_attributes::text AS ConflictingAttributesJson,
                    fo.first_seen_at AS FirstSeenAt,
                    fo.last_seen_at AS LastSeenAt,
                    fo.latest_collected_at AS LatestCollectedAt
                FROM gold.fct_opportunities fo
                WHERE fo.opportunity_id = @OpportunityId;
                """;

            var row = await connection.QuerySingleOrDefaultAsync<OpportunityDetailRow>(
                new CommandDefinition(sql, new { OpportunityId = opportunityId }, commandTimeout: 5, cancellationToken: cancellationToken));

            return row is null ? null : MapDetail(row);
        });
    }

    public async Task<IReadOnlyDictionary<Guid, OpportunityDetailDto>> GetBatchWithFallbackAsync(
        IReadOnlyCollection<(Guid OpportunityId, Guid PrimarySourceListingId)> references,
        CancellationToken cancellationToken = default)
    {
        var result = new Dictionary<Guid, OpportunityDetailDto>();
        if (references.Count == 0)
            return result;

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var oppIds = references.Select(r => r.OpportunityId).Distinct().ToArray();

            const string directSql = """
                SELECT
                    fo.opportunity_id AS OpportunityId,
                    fo.primary_source_listing_id AS PrimarySourceListingId,
                    fo.title AS Title,
                    fo.organization AS Organization,
                    fo.organization_key AS OrganizationKey,
                    fo.description AS Description,
                    fo.requirements AS Requirements,
                    fo.education_level AS EducationLevel,
                    fo.opportunity_type AS OpportunityType,
                    fo.location_key AS LocationKey,
                    fo.location_display AS LocationDisplay,
                    fo.standardized_city AS StandardizedCity,
                    fo.standardized_governorate AS StandardizedGovernorate,
                    fo.standardized_country AS StandardizedCountry,
                    fo.country_code AS CountryCode,
                    fo.is_online_location_label AS IsOnlineLocationLabel,
                    fo.applicant_eligibility_raw AS ApplicantEligibilityRaw,
                    fo.work_modes::text AS WorkModesJson,
                    fo.employment_types::text AS EmploymentTypesJson,
                    fo.categories::text AS CategoriesJson,
                    fo.required_skills::text AS RequiredSkillsJson,
                    fo.experience_level AS ExperienceLevel,
                    fo.experience_level_raw AS ExperienceLevelRaw,
                    fo.experience_years_min AS ExperienceYearsMin,
                    fo.experience_years_max AS ExperienceYearsMax,
                    fo.salary_min AS SalaryMin,
                    fo.salary_max AS SalaryMax,
                    fo.salary_midpoint AS SalaryMidpoint,
                    fo.currency AS Currency,
                    fo.salary_period AS SalaryPeriod,
                    fo.has_disclosed_salary AS HasDisclosedSalary,
                    fo.published_at AS PublishedAt,
                    fo.published_at_raw AS PublishedAtRaw,
                    fo.published_at_precision AS PublishedAtPrecision,
                    fo.deadline AS DeadlineIso,
                    fo.deadline_raw AS DeadlineRaw,
                    fo.deadline_precision AS DeadlinePrecision,
                    fo.is_deadline_reliable AS IsDeadlineReliable,
                    fo.effective_status AS EffectiveStatus,
                    fo.primary_effective_status AS PrimaryEffectiveStatus,
                    fo.lifecycle_evaluated_at AS LifecycleEvaluatedAt,
                    fo.primary_source_name AS PrimarySourceName,
                    fo.primary_source_url AS PrimarySourceUrl,
                    fo.source_count AS SourceCount,
                    fo.is_multi_source AS IsMultiSource,
                    fo.source_names::text AS SourceNamesJson,
                    fo.all_source_urls::text AS AllSourceUrlsJson,
                    fo.has_source_attribute_conflicts AS HasSourceAttributeConflicts,
                    fo.conflicting_attributes::text AS ConflictingAttributesJson,
                    fo.first_seen_at AS FirstSeenAt,
                    fo.last_seen_at AS LastSeenAt,
                    fo.latest_collected_at AS LatestCollectedAt
                FROM gold.fct_opportunities fo
                WHERE fo.opportunity_id = ANY(@OppIds);
                """;

            var directRows = await connection.QueryAsync<OpportunityDetailRow>(
                new CommandDefinition(directSql, new { OppIds = oppIds }, commandTimeout: 5, cancellationToken: cancellationToken));

            foreach (var row in directRows)
            {
                result[row.OpportunityId] = MapDetail(row);
            }

            var missingRefs = references
                .Where(r => !result.ContainsKey(r.OpportunityId))
                .ToList();

            if (missingRefs.Count > 0)
            {
                var missingSourceIds = missingRefs.Select(r => r.PrimarySourceListingId).Distinct().ToArray();

                const string fallbackSql = """
                    SELECT
                        os.source_listing_id AS QueriedSourceListingId,
                        fo.opportunity_id AS OpportunityId,
                        fo.primary_source_listing_id AS PrimarySourceListingId,
                        fo.title AS Title,
                        fo.organization AS Organization,
                        fo.organization_key AS OrganizationKey,
                        fo.description AS Description,
                        fo.requirements AS Requirements,
                        fo.education_level AS EducationLevel,
                        fo.opportunity_type AS OpportunityType,
                        fo.location_key AS LocationKey,
                        fo.location_display AS LocationDisplay,
                        fo.standardized_city AS StandardizedCity,
                        fo.standardized_governorate AS StandardizedGovernorate,
                        fo.standardized_country AS StandardizedCountry,
                        fo.country_code AS CountryCode,
                        fo.is_online_location_label AS IsOnlineLocationLabel,
                        fo.applicant_eligibility_raw AS ApplicantEligibilityRaw,
                        fo.work_modes::text AS WorkModesJson,
                        fo.employment_types::text AS EmploymentTypesJson,
                        fo.categories::text AS CategoriesJson,
                        fo.required_skills::text AS RequiredSkillsJson,
                        fo.experience_level AS ExperienceLevel,
                        fo.experience_level_raw AS ExperienceLevelRaw,
                        fo.experience_years_min AS ExperienceYearsMin,
                        fo.experience_years_max AS ExperienceYearsMax,
                        fo.salary_min AS SalaryMin,
                        fo.salary_max AS SalaryMax,
                        fo.salary_midpoint AS SalaryMidpoint,
                        fo.currency AS Currency,
                        fo.salary_period AS SalaryPeriod,
                        fo.has_disclosed_salary AS HasDisclosedSalary,
                        fo.published_at AS PublishedAt,
                        fo.published_at_raw AS PublishedAtRaw,
                        fo.published_at_precision AS PublishedAtPrecision,
                        fo.deadline AS DeadlineIso,
                        fo.deadline_raw AS DeadlineRaw,
                        fo.deadline_precision AS DeadlinePrecision,
                        fo.is_deadline_reliable AS IsDeadlineReliable,
                        fo.effective_status AS EffectiveStatus,
                        fo.primary_effective_status AS PrimaryEffectiveStatus,
                        fo.lifecycle_evaluated_at AS LifecycleEvaluatedAt,
                        fo.primary_source_name AS PrimarySourceName,
                        fo.primary_source_url AS PrimarySourceUrl,
                        fo.source_count AS SourceCount,
                        fo.is_multi_source AS IsMultiSource,
                        fo.source_names::text AS SourceNamesJson,
                        fo.all_source_urls::text AS AllSourceUrlsJson,
                        fo.has_source_attribute_conflicts AS HasSourceAttributeConflicts,
                        fo.conflicting_attributes::text AS ConflictingAttributesJson,
                        fo.first_seen_at AS FirstSeenAt,
                        fo.last_seen_at AS LastSeenAt,
                        fo.latest_collected_at AS LatestCollectedAt
                    FROM gold.fct_opportunity_sources os
                    INNER JOIN gold.fct_opportunities fo
                        ON os.opportunity_id = fo.opportunity_id
                    WHERE os.source_listing_id = ANY(@MissingSourceIds);
                    """;

                var fallbackRows = await connection.QueryAsync<FallbackOpportunityDetailRow>(
                    new CommandDefinition(fallbackSql, new { MissingSourceIds = missingSourceIds }, commandTimeout: 5, cancellationToken: cancellationToken));

                var bySourceListingId = fallbackRows.ToDictionary(r => r.QueriedSourceListingId, MapDetail);

                foreach (var missing in missingRefs)
                {
                    if (bySourceListingId.TryGetValue(missing.PrimarySourceListingId, out var detail))
                    {
                        result[missing.OpportunityId] = detail;
                    }
                }
            }

            return (IReadOnlyDictionary<Guid, OpportunityDetailDto>)result;
        });
    }

    public async Task<IReadOnlyList<OpportunitySummaryDto>> GetRecommendationCandidatesAsync(
        string[] skillKeys,
        string[] categoryKeys,
        string[]? opportunityTypes,
        string[]? workModes,
        bool includeUnknownStatus,
        int maxCandidates = 300,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(maxCandidates, 1, 500);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var parameters = new DynamicParameters();
            parameters.Add("SkillKeys", skillKeys);
            parameters.Add("CategoryKeys", categoryKeys);
            parameters.Add("MaxCandidates", boundedLimit);

            var whereBuilder = new StringBuilder(includeUnknownStatus
                ? "WHERE fo.is_operationally_eligible = TRUE AND fo.effective_status IN ('active', 'unknown')"
                : "WHERE fo.is_operationally_eligible = TRUE AND fo.effective_status = 'active'");

            if (opportunityTypes is { Length: > 0 })
            {
                whereBuilder.Append(" AND fo.opportunity_type = ANY(@OpportunityTypes)");
                parameters.Add("OpportunityTypes", opportunityTypes);
            }

            if (workModes is { Length: > 0 })
            {
                whereBuilder.Append("""
                     AND EXISTS (
                        SELECT 1 FROM gold.bridge_opportunity_work_modes bw
                        WHERE bw.opportunity_id = fo.opportunity_id
                          AND bw.work_mode = ANY(@WorkModes)
                     )
                    """);
                parameters.Add("WorkModes", workModes);
            }

            var hasSkills = skillKeys.Length > 0;
            var hasCategories = categoryKeys.Length > 0;

            var skillPriorityExpr = hasSkills
                ? "CASE WHEN EXISTS (SELECT 1 FROM gold.bridge_opportunity_skills bs WHERE bs.opportunity_id = fo.opportunity_id AND bs.skill_key = ANY(@SkillKeys)) THEN 1 ELSE 0 END"
                : "0";

            var categoryPriorityExpr = hasCategories
                ? "CASE WHEN EXISTS (SELECT 1 FROM gold.bridge_opportunity_categories bc WHERE bc.opportunity_id = fo.opportunity_id AND bc.category_key = ANY(@CategoryKeys)) THEN 1 ELSE 0 END"
                : "0";

            var sql = $"""
                SELECT
                    fo.opportunity_id AS OpportunityId,
                    fo.primary_source_listing_id AS PrimarySourceListingId,
                    fo.title AS Title,
                    fo.organization AS Organization,
                    fo.organization_key AS OrganizationKey,
                    fo.opportunity_type AS OpportunityType,
                    fo.location_key AS LocationKey,
                    fo.location_display AS LocationDisplay,
                    fo.standardized_city AS StandardizedCity,
                    fo.standardized_governorate AS StandardizedGovernorate,
                    fo.standardized_country AS StandardizedCountry,
                    fo.country_code AS CountryCode,
                    fo.is_online_location_label AS IsOnlineLocationLabel,
                    fo.applicant_eligibility_raw AS ApplicantEligibilityRaw,
                    fo.work_modes::text AS WorkModesJson,
                    fo.employment_types::text AS EmploymentTypesJson,
                    fo.categories::text AS CategoriesJson,
                    fo.required_skills::text AS RequiredSkillsJson,
                    fo.experience_level AS ExperienceLevel,
                    fo.experience_level_raw AS ExperienceLevelRaw,
                    fo.experience_years_min AS ExperienceYearsMin,
                    fo.experience_years_max AS ExperienceYearsMax,
                    fo.salary_min AS SalaryMin,
                    fo.salary_max AS SalaryMax,
                    fo.salary_midpoint AS SalaryMidpoint,
                    fo.currency AS Currency,
                    fo.salary_period AS SalaryPeriod,
                    fo.has_disclosed_salary AS HasDisclosedSalary,
                    fo.published_at AS PublishedAt,
                    fo.published_at_raw AS PublishedAtRaw,
                    fo.published_at_precision AS PublishedAtPrecision,
                    fo.deadline AS DeadlineIso,
                    fo.deadline_raw AS DeadlineRaw,
                    fo.deadline_precision AS DeadlinePrecision,
                    fo.is_deadline_reliable AS IsDeadlineReliable,
                    fo.effective_status AS EffectiveStatus,
                    fo.primary_effective_status AS PrimaryEffectiveStatus,
                    fo.lifecycle_evaluated_at AS LifecycleEvaluatedAt,
                    fo.primary_source_name AS PrimarySourceName,
                    fo.primary_source_url AS PrimarySourceUrl,
                    fo.source_count AS SourceCount,
                    fo.is_multi_source AS IsMultiSource,
                    fo.source_names::text AS SourceNamesJson,
                    fo.first_seen_at AS FirstSeenAt,
                    fo.last_seen_at AS LastSeenAt,
                    fo.latest_collected_at AS LatestCollectedAt
                FROM gold.fct_opportunities fo
                {whereBuilder}
                ORDER BY
                    CASE WHEN fo.effective_status = 'active' THEN 0 ELSE 1 END, ({skillPriorityExpr} * 2 + {categoryPriorityExpr}) DESC,
                    COALESCE(fo.published_at, fo.first_seen_at) DESC,
                    fo.opportunity_id ASC
                LIMIT @MaxCandidates;
                """;

            var rows = await connection.QueryAsync<OpportunityRow>(
                new CommandDefinition(sql, parameters, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.Select(MapSummary).ToList();
        });
    }

    public async Task<IReadOnlyList<OpportunitySourceDetailDto>?> GetSourcesByOpportunityIdAsync(
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string existsSql = "SELECT EXISTS (SELECT 1 FROM gold.fct_opportunities WHERE opportunity_id = @OpportunityId);";
            var exists = await connection.ExecuteScalarAsync<bool>(
                new CommandDefinition(existsSql, new { OpportunityId = opportunityId }, commandTimeout: 5, cancellationToken: cancellationToken));

            if (!exists)
                return null;

            const string sql = """
                SELECT
                    os.source_listing_id AS SourceListingId,
                    os.opportunity_id AS OpportunityId,
                    os.source_name AS SourceName,
                    ds.source_display_name AS SourceDisplayName,
                    os.source_opportunity_id AS SourceOpportunityId,
                    os.source_url AS SourceUrl,
                    os.external_application_url_raw AS ExternalApplicationUrlRaw,
                    os.match_method AS MatchMethod,
                    os.is_primary_source AS IsPrimarySource,
                    os.source_authority_rank AS SourceAuthorityRank,
                    os.source_title AS SourceTitle,
                    os.source_organization AS SourceOrganization,
                    os.source_opportunity_type AS SourceOpportunityType,
                    os.source_location_display AS SourceLocationDisplay,
                    os.observed_status AS ObservedStatus,
                    os.effective_status AS EffectiveStatus,
                    os.first_seen_at AS FirstSeenAt,
                    os.last_seen_at AS LastSeenAt
                FROM gold.fct_opportunity_sources os
                INNER JOIN gold.dim_sources ds
                    ON os.source_name = ds.source_name
                WHERE os.opportunity_id = @OpportunityId
                ORDER BY os.is_primary_source DESC, os.source_authority_rank ASC;
                """;

            var rows = await connection.QueryAsync<OpportunitySourceDetailDto>(
                new CommandDefinition(sql, new { OpportunityId = opportunityId }, commandTimeout: 5, cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<OpportunityFiltersMetadataDto> GetFiltersMetadataAsync(
        CancellationToken cancellationToken = default)
    {
        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT source_name AS SourceName, source_display_name AS DisplayName, canonical_participating_count AS CanonicalCount
                FROM gold.dim_sources
                WHERE is_active_collection = TRUE
                ORDER BY source_authority_rank ASC;

                SELECT opportunity_type AS Value, COUNT(*) AS Count
                FROM gold.fct_opportunities
                GROUP BY opportunity_type
                ORDER BY Count DESC;

                SELECT work_mode AS Value, COUNT(DISTINCT opportunity_id) AS Count
                FROM gold.bridge_opportunity_work_modes
                GROUP BY work_mode
                ORDER BY Count DESC;

                SELECT employment_type AS Value, COUNT(DISTINCT opportunity_id) AS Count
                FROM gold.bridge_opportunity_employment_types
                GROUP BY employment_type
                ORDER BY Count DESC;

                SELECT COALESCE(experience_level, 'unknown') AS Value, COUNT(*) AS Count
                FROM gold.fct_opportunities
                GROUP BY COALESCE(experience_level, 'unknown')
                ORDER BY Count DESC;

                SELECT effective_status AS Value, COUNT(*) AS Count
                FROM gold.fct_opportunities
                GROUP BY effective_status
                ORDER BY Count DESC;

                SELECT category_key AS Key, category_name AS Name, active_opportunity_count AS ActiveCount, canonical_opportunity_count AS TotalCount
                FROM gold.dim_categories
                WHERE canonical_opportunity_count > 0
                ORDER BY canonical_opportunity_count DESC, category_name ASC;

                SELECT location_key AS Key, location_display AS Name, active_opportunity_count AS ActiveCount, canonical_opportunity_count AS TotalCount
                FROM gold.dim_locations
                WHERE has_canonical_opportunities = TRUE
                ORDER BY canonical_opportunity_count DESC, location_display ASC;

                SELECT organization_key AS Key, organization_name AS Name, active_opportunity_count AS ActiveCount, canonical_opportunity_count AS TotalCount
                FROM gold.dim_organizations
                WHERE has_canonical_opportunities = TRUE
                ORDER BY canonical_opportunity_count DESC, organization_name ASC
                LIMIT 200;

                SELECT skill_key AS Key, skill_name AS Name, active_opportunity_count AS ActiveCount, canonical_opportunity_count AS TotalCount
                FROM gold.dim_skills
                WHERE canonical_opportunity_count > 0
                ORDER BY canonical_opportunity_count DESC, skill_name ASC
                LIMIT 300;
                """;

            using var multi = await connection.QueryMultipleAsync(
                new CommandDefinition(sql, commandTimeout: 5, cancellationToken: cancellationToken));

            return new OpportunityFiltersMetadataDto
            {
                Sources = (await multi.ReadAsync<SourceFilterOptionDto>()).ToList(),
                OpportunityTypes = (await multi.ReadAsync<FilterCountOptionDto>()).ToList(),
                WorkModes = (await multi.ReadAsync<FilterCountOptionDto>()).ToList(),
                EmploymentTypes = (await multi.ReadAsync<FilterCountOptionDto>()).ToList(),
                ExperienceLevels = (await multi.ReadAsync<FilterCountOptionDto>()).ToList(),
                Statuses = (await multi.ReadAsync<FilterCountOptionDto>()).ToList(),
                Categories = (await multi.ReadAsync<KeyedFilterOptionDto>()).ToList(),
                Locations = (await multi.ReadAsync<KeyedFilterOptionDto>()).ToList(),
                Organizations = (await multi.ReadAsync<KeyedFilterOptionDto>()).ToList(),
                Skills = (await multi.ReadAsync<KeyedFilterOptionDto>()).ToList()
            };
        });
    }

    private static OpportunitySummaryDto MapSummary(OpportunityRow r) => new()
    {
        OpportunityId = r.OpportunityId,
        PrimarySourceListingId = r.PrimarySourceListingId,
        Title = r.Title,
        Organization = r.Organization,
        OrganizationKey = r.OrganizationKey,
        OpportunityType = r.OpportunityType,
        Location = new OpportunityLocationDto
        {
            LocationKey = r.LocationKey,
            Display = r.LocationDisplay,
            City = r.StandardizedCity,
            Governorate = r.StandardizedGovernorate,
            Country = r.StandardizedCountry,
            CountryCode = r.CountryCode,
            IsOnlineLocationLabel = r.IsOnlineLocationLabel
        },
        ApplicantEligibilityRaw = r.ApplicantEligibilityRaw,
        WorkModes = WarehouseQueryHelper.ParseNullableStringList(r.WorkModesJson),
        EmploymentTypes = WarehouseQueryHelper.ParseNullableStringList(r.EmploymentTypesJson),
        Categories = WarehouseQueryHelper.ParseNullableStringList(r.CategoriesJson),
        RequiredSkills = WarehouseQueryHelper.ParseNullableStringList(r.RequiredSkillsJson),
        Experience = new OpportunityExperienceDto
        {
            Level = r.ExperienceLevel,
            LevelRaw = r.ExperienceLevelRaw,
            YearsMin = r.ExperienceYearsMin,
            YearsMax = r.ExperienceYearsMax
        },
        Salary = new OpportunitySalaryDto
        {
            Min = r.SalaryMin,
            Max = r.SalaryMax,
            Midpoint = r.SalaryMidpoint,
            Currency = r.Currency,
            Period = r.SalaryPeriod,
            HasDisclosedSalary = r.HasDisclosedSalary
        },
        Dates = new OpportunityDatesDto
        {
            PublishedAt = r.PublishedAt,
            PublishedAtRaw = r.PublishedAtRaw,
            PublishedAtPrecision = r.PublishedAtPrecision,
            Deadline = r.DeadlineIso is null ? null : DateTimeOffset.Parse(r.DeadlineIso, System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.AssumeUniversal | System.Globalization.DateTimeStyles.AdjustToUniversal),
            DeadlineRaw = r.DeadlineRaw,
            DeadlinePrecision = r.DeadlinePrecision,
            IsDeadlineReliable = r.IsDeadlineReliable
        },
        Lifecycle = new OpportunityLifecycleDto
        {
            EffectiveStatus = r.EffectiveStatus,
            PrimaryEffectiveStatus = r.PrimaryEffectiveStatus,
            LifecycleEvaluatedAt = r.LifecycleEvaluatedAt
        },
        PrimarySourceName = r.PrimarySourceName,
        PrimarySourceUrl = r.PrimarySourceUrl,
        SourceCount = r.SourceCount,
        IsMultiSource = r.IsMultiSource,
        SourceNames = WarehouseQueryHelper.ParseStringList(r.SourceNamesJson),
        FirstSeenAt = r.FirstSeenAt,
        LastSeenAt = r.LastSeenAt,
        LatestCollectedAt = r.LatestCollectedAt
    };

    private static OpportunityDetailDto MapDetail(OpportunityDetailRow r)
    {
        var summary = MapSummary(r);
        return new OpportunityDetailDto
        {
            OpportunityId = summary.OpportunityId,
            PrimarySourceListingId = summary.PrimarySourceListingId,
            Title = summary.Title,
            Organization = summary.Organization,
            OrganizationKey = summary.OrganizationKey,
            OpportunityType = summary.OpportunityType,
            Location = summary.Location,
            ApplicantEligibilityRaw = summary.ApplicantEligibilityRaw,
            WorkModes = summary.WorkModes,
            EmploymentTypes = summary.EmploymentTypes,
            Categories = summary.Categories,
            RequiredSkills = summary.RequiredSkills,
            Experience = summary.Experience,
            Salary = summary.Salary,
            Dates = summary.Dates,
            Lifecycle = summary.Lifecycle,
            PrimarySourceName = summary.PrimarySourceName,
            PrimarySourceUrl = summary.PrimarySourceUrl,
            SourceCount = summary.SourceCount,
            IsMultiSource = summary.IsMultiSource,
            SourceNames = summary.SourceNames,
            FirstSeenAt = summary.FirstSeenAt,
            LastSeenAt = summary.LastSeenAt,
            LatestCollectedAt = summary.LatestCollectedAt,
            Description = r.Description,
            Requirements = r.Requirements,
            EducationLevel = r.EducationLevel,
            Sources = new OpportunitySourcesSummaryDto
            {
                PrimarySourceName = r.PrimarySourceName,
                PrimarySourceUrl = r.PrimarySourceUrl,
                SourceCount = r.SourceCount,
                AllSourceUrls = WarehouseQueryHelper.ParseObjectList<OpportunitySourceLinkDto>(r.AllSourceUrlsJson),
                HasSourceAttributeConflicts = r.HasSourceAttributeConflicts,
                ConflictingAttributes = WarehouseQueryHelper.ParseStringList(r.ConflictingAttributesJson)
            }
        };
    }

    private class OpportunityRow
    {
        public Guid OpportunityId { get; set; }
        public Guid PrimarySourceListingId { get; set; }
        public string Title { get; set; } = string.Empty;
        public string? Organization { get; set; }
        public string? OrganizationKey { get; set; }
        public string OpportunityType { get; set; } = string.Empty;
        public string? LocationKey { get; set; }
        public string? LocationDisplay { get; set; }
        public string? StandardizedCity { get; set; }
        public string? StandardizedGovernorate { get; set; }
        public string? StandardizedCountry { get; set; }
        public string? CountryCode { get; set; }
        public bool IsOnlineLocationLabel { get; set; }
        public string? ApplicantEligibilityRaw { get; set; }
        public string? WorkModesJson { get; set; }
        public string? EmploymentTypesJson { get; set; }
        public string? CategoriesJson { get; set; }
        public string? RequiredSkillsJson { get; set; }
        public string? ExperienceLevel { get; set; }
        public string? ExperienceLevelRaw { get; set; }
        public decimal? ExperienceYearsMin { get; set; }
        public decimal? ExperienceYearsMax { get; set; }
        public decimal? SalaryMin { get; set; }
        public decimal? SalaryMax { get; set; }
        public decimal? SalaryMidpoint { get; set; }
        public string? Currency { get; set; }
        public string? SalaryPeriod { get; set; }
        public bool HasDisclosedSalary { get; set; }
        public DateTimeOffset? PublishedAt { get; set; }
        public string? PublishedAtRaw { get; set; }
        public string? PublishedAtPrecision { get; set; }
        public string? DeadlineIso { get; set; }
        public string? DeadlineRaw { get; set; }
        public string? DeadlinePrecision { get; set; }
        public bool IsDeadlineReliable { get; set; }
        public string EffectiveStatus { get; set; } = string.Empty;
        public string PrimaryEffectiveStatus { get; set; } = string.Empty;
        public DateTimeOffset LifecycleEvaluatedAt { get; set; }
        public string PrimarySourceName { get; set; } = string.Empty;
        public string PrimarySourceUrl { get; set; } = string.Empty;
        public long SourceCount { get; set; }
        public bool IsMultiSource { get; set; }
        public string? SourceNamesJson { get; set; }
        public DateTimeOffset FirstSeenAt { get; set; }
        public DateTimeOffset LastSeenAt { get; set; }
        public DateTimeOffset LatestCollectedAt { get; set; }
    }

    private class OpportunityDetailRow : OpportunityRow
    {
        public string? Description { get; set; }
        public string? Requirements { get; set; }
        public string? EducationLevel { get; set; }
        public string? AllSourceUrlsJson { get; set; }
        public bool HasSourceAttributeConflicts { get; set; }
        public string? ConflictingAttributesJson { get; set; }
    }

    private class FallbackOpportunityDetailRow : OpportunityDetailRow
    {
        public Guid QueriedSourceListingId { get; set; }
    }
}
