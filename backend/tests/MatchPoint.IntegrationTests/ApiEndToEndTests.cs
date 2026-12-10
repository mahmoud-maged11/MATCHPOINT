using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using MatchPoint.Domain.Entities;
using MatchPoint.Infrastructure.Authentication;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace MatchPoint.IntegrationTests;

public class ApiEndToEndTests : IClassFixture<MatchPointWebApplicationFactory>
{
    private readonly HttpClient _client;
    private readonly MatchPointWebApplicationFactory _factory;
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public ApiEndToEndTests(MatchPointWebApplicationFactory factory)
    {
        _factory = factory;
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task Registration_PersistsOnlyRefreshTokenHash()
    {
        var response = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"hash_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "Hash Check"
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        var json = await response.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var token = json.GetProperty("data").GetProperty("refresh_token").GetString()!;
        var userId = Guid.Parse(json.GetProperty("data").GetProperty("user").GetProperty("id").GetString()!);

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var persisted = await db.RefreshTokens.SingleAsync(x => x.UserId == userId);

        Assert.Null(persisted.Token);
        Assert.Equal(RefreshTokenHasher.Hash(token), persisted.TokenHash);
    }

    [Fact]
    public async Task ExpiredRefreshToken_IsRejected_AndFailureLeavesDatabaseStateIntact()
    {
        var response = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"expired_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "Expiry Check"
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        var json = await response.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var token = json.GetProperty("data").GetProperty("refresh_token").GetString()!;
        var userId = Guid.Parse(json.GetProperty("data").GetProperty("user").GetProperty("id").GetString()!);

        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            var row = await db.RefreshTokens.SingleAsync(x => x.UserId == userId);
            row.ExpiresAt = DateTimeOffset.UtcNow.AddMinutes(-1);
            await db.SaveChangesAsync();
        }

        var expired = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = token });
        Assert.Equal(HttpStatusCode.Unauthorized, expired.StatusCode);

        using var verifyScope = _factory.Services.CreateScope();
        var verifyDb = verifyScope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var persisted = await verifyDb.RefreshTokens.SingleAsync(x => x.UserId == userId);
        Assert.False(persisted.IsRevoked);
        Assert.Null(persisted.RevokedAt);
        Assert.Null(persisted.Token);
        Assert.Equal(RefreshTokenHasher.Hash(token), persisted.TokenHash);
    }

    [Fact]
    public async Task FailedSuccessorInsert_RollsBackTokenRotation()
    {
        var response = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"rollback_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "Rollback Check"
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        var json = await response.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var token = json.GetProperty("data").GetProperty("refresh_token").GetString()!;
        var userId = Guid.Parse(json.GetProperty("data").GetProperty("user").GetProperty("id").GetString()!);

        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            await db.Database.ExecuteSqlRawAsync("""
                CREATE TRIGGER [TR_RefreshTokens_RejectInsert]
                ON [RefreshTokens]
                AFTER INSERT
                AS
                BEGIN
                    ;THROW 51001, 'Acceptance fixture rejects successor inserts.', 1;
                END;
                """);
        }

        try
        {
            var failedRefresh = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = token });
            Assert.Equal(HttpStatusCode.InternalServerError, failedRefresh.StatusCode);

            using var verifyScope = _factory.Services.CreateScope();
            var verifyDb = verifyScope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            var rows = await verifyDb.RefreshTokens.Where(x => x.UserId == userId).ToListAsync();
            var original = Assert.Single(rows);
            Assert.False(original.IsRevoked);
            Assert.Null(original.RevokedAt);
            Assert.Equal(RefreshTokenHasher.Hash(token), original.TokenHash);
        }
        finally
        {
            using var cleanupScope = _factory.Services.CreateScope();
            var cleanupDb = cleanupScope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            await cleanupDb.Database.ExecuteSqlRawAsync("DROP TRIGGER IF EXISTS [TR_RefreshTokens_RejectInsert]");
        }
    }

    [Fact]
    public async Task FreshDatabase_AppliesHashingMigration()
    {
        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var applied = await db.Database.GetAppliedMigrationsAsync();
        Assert.Contains("20261209120000_HashRefreshTokens", applied);
        Assert.Equal(0, await db.RefreshTokens.CountAsync(x => x.Token != null));
    }

    [Fact]
    public async Task ConcurrentRefreshRequests_OnlyOneRotationSucceeds_AndReplayRevokesSuccessor()
    {
        var response = await _client.PostAsJsonAsync("/api/v1/auth/register", new
        {
            email = $"race_{Guid.NewGuid():N}@matchpoint.dev",
            password = "Password123",
            full_name = "Concurrency Check"
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        var json = await response.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var token = json.GetProperty("data").GetProperty("refresh_token").GetString()!;

        using var start = new ManualResetEventSlim(false);
        async Task<HttpResponseMessage> RefreshAsync()
        {
            start.Wait();
            return await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = token });
        }

        var first = Task.Run(RefreshAsync);
        var second = Task.Run(RefreshAsync);
        start.Set();
        var responses = await Task.WhenAll(first, second);
        var success = Assert.Single(responses.Where(x => x.StatusCode == HttpStatusCode.OK));
        Assert.Single(responses.Where(x => x.StatusCode == HttpStatusCode.Unauthorized));

        var rotatedJson = await success.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var rotatedToken = rotatedJson.GetProperty("data").GetProperty("refresh_token").GetString()!;
        var replay = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = token });
        Assert.Equal(HttpStatusCode.Unauthorized, replay.StatusCode);
        var afterReplay = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = rotatedToken });
        Assert.Equal(HttpStatusCode.Unauthorized, afterReplay.StatusCode);

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var rows = await db.RefreshTokens.Where(x => x.TokenHash == RefreshTokenHasher.Hash(token)
            || x.TokenHash == RefreshTokenHasher.Hash(rotatedToken)).ToListAsync();
        Assert.Equal(2, rows.Count);
        Assert.All(rows, row => Assert.True(row.IsRevoked));
        Assert.All(rows, row => Assert.Null(row.Token));
    }

    [Fact]
    public async Task LogoutAndAccountIsolation_RejectForeignAndRevokedRefreshTokens()
    {
        async Task<(Guid UserId, string Access, string Refresh)> RegisterAsync(string prefix)
        {
            var response = await _client.PostAsJsonAsync("/api/v1/auth/register", new
            {
                email = $"{prefix}_{Guid.NewGuid():N}@matchpoint.dev",
                password = "Password123",
                full_name = prefix
            });
            Assert.Equal(HttpStatusCode.Created, response.StatusCode);
            var json = await response.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
            var data = json.GetProperty("data");
            return (Guid.Parse(data.GetProperty("user").GetProperty("id").GetString()!),
                data.GetProperty("access_token").GetString()!, data.GetProperty("refresh_token").GetString()!);
        }

        var userA = await RegisterAsync("logout_a");
        var userB = await RegisterAsync("logout_b");

        _client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", userB.Access);
        var foreignLogout = await _client.PostAsJsonAsync("/api/v1/auth/logout", new { refresh_token = userA.Refresh });
        Assert.Equal(HttpStatusCode.OK, foreignLogout.StatusCode);
        var userARefresh = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = userA.Refresh });
        Assert.Equal(HttpStatusCode.OK, userARefresh.StatusCode);

        var logoutJson = await userARefresh.Content.ReadFromJsonAsync<JsonElement>(JsonOptions);
        var successor = logoutJson.GetProperty("data").GetProperty("refresh_token").GetString()!;
        _client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", userA.Access);
        var logout = await _client.PostAsJsonAsync("/api/v1/auth/logout", new { refresh_token = successor });
        Assert.Equal(HttpStatusCode.OK, logout.StatusCode);
        var rejected = await _client.PostAsJsonAsync("/api/v1/auth/refresh", new { refresh_token = successor });
        Assert.Equal(HttpStatusCode.Unauthorized, rejected.StatusCode);

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        Assert.Equal(2, await db.RefreshTokens.CountAsync(x => x.UserId == userA.UserId));
        Assert.DoesNotContain(await db.RefreshTokens.Where(x => x.UserId == userB.UserId).ToListAsync(),
            row => row.TokenHash == RefreshTokenHasher.Hash(userA.Refresh));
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
