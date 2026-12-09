using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace MatchPoint.IntegrationTests;

public class ApiEndToEndTests : IClassFixture<MatchPointWebApplicationFactory>
{
    private readonly HttpClient _client;
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public ApiEndToEndTests(MatchPointWebApplicationFactory factory)
    {
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task ProtectedEndpoints_WithoutToken_Return401()
    {
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync("/api/v1/users/me")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync("/api/v1/users/me/profile")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync("/api/v1/users/me/saved")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync("/api/v1/recommendations")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync("/api/v1/learning")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await _client.GetAsync($"/api/v1/learning/{MatchPointWebApplicationFactory.TrainingOpportunityId}")).StatusCode);
    }

    [Fact]
    public async Task Opportunities_PublicEndpoints_ReturnExpectedResponses()
    {
        var listResp = await _client.GetAsync("/api/v1/opportunities?page=1&page_size=10");
        Assert.Equal(HttpStatusCode.OK, listResp.StatusCode);

        var badListResp = await _client.GetAsync("/api/v1/opportunities?page=0&page_size=100");
        Assert.Equal(HttpStatusCode.BadRequest, badListResp.StatusCode);

        var filtersResp = await _client.GetAsync("/api/v1/opportunities/filters");
        Assert.Equal(HttpStatusCode.OK, filtersResp.StatusCode);

        var detailResp = await _client.GetAsync($"/api/v1/opportunities/{MatchPointWebApplicationFactory.ActiveOpportunityId}");
        Assert.Equal(HttpStatusCode.OK, detailResp.StatusCode);

        var sourcesResp = await _client.GetAsync($"/api/v1/opportunities/{MatchPointWebApplicationFactory.ActiveOpportunityId}/sources");
        Assert.Equal(HttpStatusCode.OK, sourcesResp.StatusCode);

        var missingResp = await _client.GetAsync($"/api/v1/opportunities/{Guid.NewGuid()}");
        Assert.Equal(HttpStatusCode.NotFound, missingResp.StatusCode);
    }

    [Fact]
    public async Task FullUserJourney_AuthProfileSavedRecommendations_AndUserIsolation()
    {
        // 1. Register User A
        var emailA = $"usera_{Guid.NewGuid():N}@matchpoint.dev";
        var regRespA = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = emailA,
            password = "Password123",
            full_name = "User Alpha"
        });
        Assert.Equal(HttpStatusCode.Created, regRespA.StatusCode);

        var regJsonA = await regRespA.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var tokenA = regJsonA.GetProperty("data").GetProperty("access_token").GetString()!;
        var refreshA = regJsonA.GetProperty("data").GetProperty("refresh_token").GetString()!;

        // 2. Duplicate registration rejected with 409
        var dupResp = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = emailA,
            password = "Password123",
            full_name = "User Alpha"
        });
        Assert.Equal(HttpStatusCode.Conflict, dupResp.StatusCode);

        // 3. Refresh token rotation & reuse detection
        var refreshResp = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = refreshA });
        Assert.Equal(HttpStatusCode.OK, refreshResp.StatusCode);
        var refreshJson = await refreshResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var rotatedAccessA = refreshJson.GetProperty("data").GetProperty("access_token").GetString()!;

        // Reusing old refresh token must fail with 401
        var reuseResp = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = refreshA });
        Assert.Equal(HttpStatusCode.Unauthorized, reuseResp.StatusCode);

        // 4. Authenticated profile, skill standardization, saved opportunity, and recommendations
        _client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", rotatedAccessA);

        var emptyRecsResp = await _client.GetAsync("/api/v1/recommendations");
        Assert.Equal(HttpStatusCode.OK, emptyRecsResp.StatusCode);
        var emptyRecsJson = await emptyRecsResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        Assert.False(emptyRecsJson.GetProperty("data").GetProperty("is_personalized").GetBoolean());

        var addSkillResp = await _client.PostAsJsonAsync("/api/v1/users/me/skills", new
        {
            skill_key_or_name = "C#",
            proficiency_level = "advanced"
        });
        Assert.Equal(HttpStatusCode.Created, addSkillResp.StatusCode);
        var addSkillJson = await addSkillResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        Assert.Equal("skill_csharp_sha256", addSkillJson.GetProperty("data").GetProperty("skill_key").GetString());

        var personalizedRecsResp = await _client.GetAsync("/api/v1/recommendations");
        Assert.Equal(HttpStatusCode.OK, personalizedRecsResp.StatusCode);
        var personalizedRecsJson = await personalizedRecsResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        Assert.True(personalizedRecsJson.GetProperty("data").GetProperty("is_personalized").GetBoolean());

        var matchResp = await _client.GetAsync($"/api/v1/opportunities/{MatchPointWebApplicationFactory.ActiveOpportunityId}/match");
        Assert.Equal(HttpStatusCode.OK, matchResp.StatusCode);

        var gapResp = await _client.GetAsync($"/api/v1/opportunities/{MatchPointWebApplicationFactory.ActiveOpportunityId}/skill-gap");
        Assert.Equal(HttpStatusCode.OK, gapResp.StatusCode);

        // Save both active and expired opportunities
        var saveActive = await _client.PutAsJsonAsync($"/api/v1/users/me/saved/{MatchPointWebApplicationFactory.ActiveOpportunityId}", new { notes = "Top pick" });
        Assert.Equal(HttpStatusCode.OK, saveActive.StatusCode);

        var saveExpired = await _client.PutAsJsonAsync($"/api/v1/users/me/saved/{MatchPointWebApplicationFactory.ExpiredOpportunityId}", new { notes = "Keep for reference" });
        Assert.Equal(HttpStatusCode.OK, saveExpired.StatusCode);

        var savedListA = await _client.GetFromJsonAsync<JsonElement>("/api/v1/users/me/saved", JsonOptions);
        Assert.Equal(2, savedListA.GetProperty("data").GetProperty("total").GetInt64());

        // 5. Register User B & verify strict isolation from User A's saved opportunities
        _client.DefaultRequestHeaders.Authorization = null;
        var regRespB = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"userb_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "User Beta"
        });
        var regJsonB = await regRespB.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var tokenB = regJsonB.GetProperty("data").GetProperty("access_token").GetString()!;

        _client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", tokenB);
        var savedListB = await _client.GetFromJsonAsync<JsonElement>("/api/v1/users/me/saved", JsonOptions);
        Assert.Equal(0, savedListB.GetProperty("data").GetProperty("total").GetInt64());

        var deleteAsB = await _client.DeleteAsync($"/api/v1/users/me/saved/{MatchPointWebApplicationFactory.ActiveOpportunityId}");
        Assert.Equal(HttpStatusCode.NotFound, deleteAsB.StatusCode);
    }

    [Fact]
    public async Task InsightsAndDataPulse_ReturnExpectedResponses()
    {
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/api/v1/insights/overview")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/api/v1/insights/skills")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/api/v1/insights/sources")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/api/v1/data-pulse")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/api/v1/data-pulse/freshness")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await _client.GetAsync("/health/data-freshness")).StatusCode);
    }

    [Fact]
    public async Task LearningEndpoints_ReturnTrainingOpportunities_AndRejectNonTrainingIds()
    {
        var regResp = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"learner_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "Learner User"
        });
        Assert.Equal(HttpStatusCode.Created, regResp.StatusCode);

        var regJson = await regResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var token = regJson.GetProperty("data").GetProperty("access_token").GetString()!;
        _client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);

        var listResp = await _client.GetAsync("/api/v1/learning?page=1&page_size=20");
        Assert.Equal(HttpStatusCode.OK, listResp.StatusCode);
        var listJson = await listResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var items = listJson.GetProperty("data").GetProperty("items");
        Assert.Equal(1, items.GetArrayLength());
        Assert.Equal("training", items[0].GetProperty("opportunity_type").GetString());

        var detailResp = await _client.GetAsync($"/api/v1/learning/{MatchPointWebApplicationFactory.TrainingOpportunityId}");
        Assert.Equal(HttpStatusCode.OK, detailResp.StatusCode);

        var sourcesResp = await _client.GetAsync($"/api/v1/learning/{MatchPointWebApplicationFactory.TrainingOpportunityId}/sources");
        Assert.Equal(HttpStatusCode.OK, sourcesResp.StatusCode);

        var nonTrainingResp = await _client.GetAsync($"/api/v1/learning/{MatchPointWebApplicationFactory.ActiveOpportunityId}");
        Assert.Equal(HttpStatusCode.NotFound, nonTrainingResp.StatusCode);
        var nonTrainingJson = await nonTrainingResp.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        Assert.Equal("LEARNING_OPPORTUNITY_NOT_FOUND", nonTrainingJson.GetProperty("error").GetProperty("code").GetString());

        var nonTrainingSourcesResp = await _client.GetAsync($"/api/v1/learning/{MatchPointWebApplicationFactory.ActiveOpportunityId}/sources");
        Assert.Equal(HttpStatusCode.NotFound, nonTrainingSourcesResp.StatusCode);
    }
}
