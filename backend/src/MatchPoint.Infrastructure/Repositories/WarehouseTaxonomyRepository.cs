using Dapper;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using MatchPoint.Infrastructure.Persistence.Warehouse;

namespace MatchPoint.Infrastructure.Repositories;

public class WarehouseTaxonomyRepository : ITaxonomyRepository
{
    private readonly IWarehouseConnectionFactory _connectionFactory;

    public WarehouseTaxonomyRepository(IWarehouseConnectionFactory connectionFactory)
    {
        _connectionFactory = connectionFactory;
    }

    public async Task<IReadOnlyList<SkillCatalogDto>> SearchSkillsAsync(
        string? query,
        int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 200);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var hasQuery = !string.IsNullOrWhiteSpace(query);
            var sql = hasQuery
                ? """
                  SELECT
                      skill_key AS SkillKey,
                      skill_name AS SkillName,
                      skill_group AS SkillGroup,
                      canonical_opportunity_count AS CanonicalOpportunityCount,
                      active_opportunity_count AS ActiveOpportunityCount
                  FROM gold.dim_skills
                  WHERE skill_name ILIKE @Pattern
                     OR skill_group ILIKE @Pattern
                  ORDER BY active_opportunity_count DESC, canonical_opportunity_count DESC, skill_name ASC
                  LIMIT @Limit;
                  """
                : """
                  SELECT
                      skill_key AS SkillKey,
                      skill_name AS SkillName,
                      skill_group AS SkillGroup,
                      canonical_opportunity_count AS CanonicalOpportunityCount,
                      active_opportunity_count AS ActiveOpportunityCount
                  FROM gold.dim_skills
                  ORDER BY active_opportunity_count DESC, canonical_opportunity_count DESC, skill_name ASC
                  LIMIT @Limit;
                  """;

            var rows = await connection.QueryAsync<SkillCatalogDto>(
                new CommandDefinition(
                    sql,
                    new { Pattern = hasQuery ? $"%{query!.Trim()}%" : null, Limit = boundedLimit },
                    commandTimeout: 5,
                    cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }

    public async Task<SkillCatalogDto?> FindSkillByKeyOrNameAsync(
        string keyOrName,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(keyOrName))
            return null;

        var trimmed = keyOrName.Trim();

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            const string sql = """
                SELECT
                    skill_key AS SkillKey,
                    skill_name AS SkillName,
                    skill_group AS SkillGroup,
                    canonical_opportunity_count AS CanonicalOpportunityCount,
                    active_opportunity_count AS ActiveOpportunityCount
                FROM gold.dim_skills
                WHERE skill_key = @Input
                   OR LOWER(skill_name) = LOWER(@Input)
                LIMIT 1;
                """;

            return await connection.QuerySingleOrDefaultAsync<SkillCatalogDto>(
                new CommandDefinition(sql, new { Input = trimmed }, commandTimeout: 5, cancellationToken: cancellationToken));
        });
    }

    public async Task<IReadOnlyList<CategoryCatalogDto>> SearchCategoriesAsync(
        string? query,
        int limit = 50,
        CancellationToken cancellationToken = default)
    {
        var boundedLimit = Math.Clamp(limit, 1, 200);

        return await WarehouseQueryHelper.ExecuteWithLockRetryAsync(async () =>
        {
            using var connection = await _connectionFactory.CreateReadOnlyConnectionAsync(cancellationToken);

            var hasQuery = !string.IsNullOrWhiteSpace(query);
            var sql = hasQuery
                ? """
                  SELECT
                      category_key AS CategoryKey,
                      category_name AS CategoryName,
                      canonical_opportunity_count AS CanonicalOpportunityCount,
                      active_opportunity_count AS ActiveOpportunityCount
                  FROM gold.dim_categories
                  WHERE category_name ILIKE @Pattern
                  ORDER BY active_opportunity_count DESC, canonical_opportunity_count DESC, category_name ASC
                  LIMIT @Limit;
                  """
                : """
                  SELECT
                      category_key AS CategoryKey,
                      category_name AS CategoryName,
                      canonical_opportunity_count AS CanonicalOpportunityCount,
                      active_opportunity_count AS ActiveOpportunityCount
                  FROM gold.dim_categories
                  ORDER BY active_opportunity_count DESC, canonical_opportunity_count DESC, category_name ASC
                  LIMIT @Limit;
                  """;

            var rows = await connection.QueryAsync<CategoryCatalogDto>(
                new CommandDefinition(
                    sql,
                    new { Pattern = hasQuery ? $"%{query!.Trim()}%" : null, Limit = boundedLimit },
                    commandTimeout: 5,
                    cancellationToken: cancellationToken));

            return rows.ToList();
        });
    }
}
