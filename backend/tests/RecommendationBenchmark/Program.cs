using System.Diagnostics;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using MatchPoint.Application.Services;
using MatchPoint.Infrastructure.Persistence.Warehouse;
using MatchPoint.Infrastructure.Repositories;
using Microsoft.Extensions.Configuration;
using Npgsql;

var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var connectionString = configuration.GetConnectionString("WarehouseDatabase")
    ?? throw new InvalidOperationException("ConnectionStrings__WarehouseDatabase is required.");

var (skills, categories) = await LoadRepresentativeKeysAsync(connectionString);
if (skills.Count == 0 || categories.Count == 0)
    throw new InvalidOperationException("Acceptance warehouse did not provide representative skills and categories.");

var connectionFactory = new NpgsqlWarehouseConnectionFactory(configuration);
var repository = new WarehouseOpportunityRepository(connectionFactory);
var scoring = new MatchScoringEngine();
var profiles = new[]
{
    new BenchmarkProfile("skills", [skills[0]], [], "", ""),
    new BenchmarkProfile("category", [], [categories[0]], "", ""),
    new BenchmarkProfile("mixed", [skills[0], skills[Math.Min(1, skills.Count - 1)]], [categories[0]], "mid_level", "Cairo")
};

var measurements = new List<object>();
foreach (var profileCase in profiles)
{
    var profile = CreateProfile(profileCase);
    var skillKeysForQuery = profileCase.Skills.Select(x => x.Key).ToArray();
    var categoryKeysForQuery = profileCase.Categories.Select(x => x.Key).ToArray();
    _ = await repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 300);
    _ = await repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 100_000);

    var boundedRuns = await MeasureAsync(() => repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 300));
    var exhaustiveRuns = await MeasureAsync(() => repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 100_000));
    var bounded = await repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 300);
    var candidateRuns = await MeasureAsync(() => repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 1_000));
    var candidate = await repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 1_000);
    var exhaustive = await repository.GetRecommendationCandidatesAsync(skillKeysForQuery, categoryKeysForQuery, null, null, false, 100_000);

    var boundedTop = Rank(profile, bounded, scoring, 20);
    var exhaustiveTop = Rank(profile, exhaustive, scoring, 20);
    var boundedIds = bounded.Select(x => x.OpportunityId).ToHashSet();
    var topRecall = exhaustiveTop.Count == 0 ? 1d : exhaustiveTop.Count(x => boundedIds.Contains(x)) / (double)exhaustiveTop.Count;
    var topAgreement = exhaustiveTop.Zip(boundedTop).Count(pair => pair.First == pair.Second) / (double)Math.Max(1, exhaustiveTop.Count);
    var candidateIds = candidate.Select(x => x.OpportunityId).ToHashSet();
    var candidateTop = Rank(profile, candidate, scoring, 20);
    var candidateRecall = exhaustiveTop.Count == 0 ? 1d : exhaustiveTop.Count(x => candidateIds.Contains(x)) / (double)exhaustiveTop.Count;
    var candidateAgreement = exhaustiveTop.Zip(candidateTop).Count(pair => pair.First == pair.Second) / (double)Math.Max(1, exhaustiveTop.Count);

    measurements.Add(new
    {
        profile = profileCase.Name,
        bounded_candidates = bounded.Count,
        exhaustive_candidates = exhaustive.Count,
        top20_candidate_recall = Math.Round(topRecall, 4),
        top20_position_agreement = Math.Round(topAgreement, 4),
        bounded_latency_ms = Summarize(boundedRuns),
        candidate_limit = 1_000,
        candidate_top20_recall = Math.Round(candidateRecall, 4),
        candidate_top20_position_agreement = Math.Round(candidateAgreement, 4),
        candidate_latency_ms = Summarize(candidateRuns),
        exhaustive_latency_ms = Summarize(exhaustiveRuns)
    });
}

Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
{
    benchmark = "recommendation-candidate-quality",
    warmup_runs = 2,
    measured_runs = 5,
    profiles = measurements
}, new System.Text.Json.JsonSerializerOptions { WriteIndented = true }));

static CareerProfileDto CreateProfile(BenchmarkProfile profile) => new()
{
    ExperienceLevel = string.IsNullOrWhiteSpace(profile.Experience) ? null : profile.Experience,
    PreferredLocation = string.IsNullOrWhiteSpace(profile.Location) ? null : profile.Location,
    PreferredCategoryKeys = profile.Categories.Select(x => x.Name).ToList(),
    CareerInterests = profile.Categories.Select(x => x.Name).ToList(),
    Skills = profile.Skills.Select((skill, index) => new UserSkillDto
    {
        SkillKey = skill.Key,
        SkillName = skill.Name,
        ProficiencyLevel = index == 0 ? "advanced" : "intermediate"
    }).ToList()
};

static List<Guid> Rank(CareerProfileDto profile, IReadOnlyList<MatchPoint.Application.DTOs.Opportunities.OpportunitySummaryDto> opportunities, IMatchScoringEngine scoring, int take) => opportunities
    .Select(opportunity => new { opportunity.OpportunityId, Match = scoring.Score(profile, opportunity), opportunity.Dates.PublishedAt, opportunity.FirstSeenAt })
    .OrderByDescending(x => x.Match.OverallScore ?? -1d)
    .ThenByDescending(x => x.Match.MatchingSkills.Count)
    .ThenByDescending(x => x.PublishedAt ?? x.FirstSeenAt)
    .ThenBy(x => x.OpportunityId)
    .Take(take)
    .Select(x => x.OpportunityId)
    .ToList();

static async Task<List<double>> MeasureAsync(Func<Task<IReadOnlyList<MatchPoint.Application.DTOs.Opportunities.OpportunitySummaryDto>>> operation)
{
    var values = new List<double>();
    for (var i = 0; i < 7; i++)
    {
        var stopwatch = Stopwatch.StartNew();
        _ = await operation();
        stopwatch.Stop();
        if (i >= 2) values.Add(stopwatch.Elapsed.TotalMilliseconds);
    }
    return values;
}

static object Summarize(IReadOnlyList<double> values)
{
    var ordered = values.OrderBy(x => x).ToArray();
    return new
    {
        count = ordered.Length,
        p50 = Math.Round(Percentile(ordered, 0.50), 2),
        p95 = Math.Round(Percentile(ordered, 0.95), 2),
        p99 = Math.Round(Percentile(ordered, 0.99), 2),
        max = Math.Round(ordered[^1], 2)
    };
}

static double Percentile(double[] values, double percentile)
{
    if (values.Length == 0) return 0;
    var index = Math.Clamp((int)Math.Ceiling(percentile * values.Length) - 1, 0, values.Length - 1);
    return values[index];
}

static async Task<(List<NamedKey> Skills, List<NamedKey> Categories)> LoadRepresentativeKeysAsync(string connectionString)
{
    await using var connection = new NpgsqlConnection(connectionString);
    await connection.OpenAsync();
    await using var command = new NpgsqlCommand("""
        SELECT skill_key, skill_name FROM gold.dim_skills WHERE active_opportunity_count > 0 ORDER BY active_opportunity_count DESC LIMIT 3;
        SELECT category_key, category_name FROM gold.dim_categories WHERE active_opportunity_count > 0 ORDER BY active_opportunity_count DESC LIMIT 2;
        """, connection);
    await using var reader = await command.ExecuteReaderAsync();
    var skills = new List<NamedKey>();
    while (await reader.ReadAsync()) skills.Add(new NamedKey(reader.GetString(0), reader.GetString(1)));
    await reader.NextResultAsync();
    var categories = new List<NamedKey>();
    while (await reader.ReadAsync()) categories.Add(new NamedKey(reader.GetString(0), reader.GetString(1)));
    return (skills, categories);
}

record NamedKey(string Key, string Name);
record BenchmarkProfile(string Name, NamedKey[] Skills, NamedKey[] Categories, string Experience, string Location);
