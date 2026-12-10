using System.IdentityModel.Tokens.Jwt;
using MatchPoint.Application.DTOs.Auth;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Validators;
using MatchPoint.Domain.Entities;
using MatchPoint.Infrastructure.Authentication;
using MatchPoint.Infrastructure.Configuration;
using Microsoft.Extensions.Options;

namespace MatchPoint.UnitTests;

public class AuthAndProfileTests
{
    private readonly RegisterRequestValidator _registerValidator = new();
    private readonly UpdateCareerProfileRequestValidator _profileValidator = new();

    [Fact]
    public void RegisterValidator_ValidRequest_Passes()
    {
        var req = new RegisterRequest
        {
            Email = "mahmoud@example.com",
            Password = "Password123",
            FullName = "Mahmoud Hassan"
        };

        Assert.True(_registerValidator.Validate(req).IsValid);
    }

    [Theory]
    [InlineData("invalid-email", "Password123", "Mahmoud")]
    [InlineData("a@b.com", "weak", "Mahmoud")]
    [InlineData("a@b.com", "password123", "Mahmoud")] // missing uppercase
    [InlineData("a@b.com", "Password123", "")] // missing name
    public void RegisterValidator_InvalidRequest_Fails(string email, string password, string fullName)
    {
        var req = new RegisterRequest { Email = email, Password = password, FullName = fullName };
        Assert.False(_registerValidator.Validate(req).IsValid);
    }

    [Fact]
    public void ProfileValidator_ValidWorkModesAndExperience_Passes()
    {
        var req = new UpdateCareerProfileRequest
        {
            FullName = "Mahmoud",
            ExperienceLevel = "mid_level",
            PreferredWorkModes = ["remote", "hybrid"],
            PreferredEmploymentTypes = ["full_time"],
            PreferredOpportunityTypes = ["job", "internship"],
            LinkedInUrl = "https://www.linkedin.com/in/example"
        };

        Assert.True(_profileValidator.Validate(req).IsValid);
    }

    [Fact]
    public void ProfileValidator_GrantPreference_Passes()
    {
        var req = new UpdateCareerProfileRequest { PreferredOpportunityTypes = ["grant"] };
        Assert.True(_profileValidator.Validate(req).IsValid);
    }

    [Fact]
    public void ProfileValidator_InvalidExperienceLevelOrUrl_Fails()
    {
        var req = new UpdateCareerProfileRequest
        {
            ExperienceLevel = "super_guru",
            LinkedInUrl = "not-a-url"
        };

        var result = _profileValidator.Validate(req);
        Assert.False(result.IsValid);
        Assert.Equal(2, result.Errors.Count);
    }

    [Fact]
    public void JwtTokenService_GeneratesValidJwtAndUniqueRefreshTokens()
    {
        var options = Options.Create(new JwtOptions
        {
            SecretKey = "unit-test-secret-key-at-least-32-characters-long!",
            Issuer = "MatchPoint.Api",
            Audience = "MatchPoint.Client",
            AccessTokenExpirationMinutes = 30
        });

        var svc = new JwtTokenService(options);
        var user = new ApplicationUser { Id = Guid.NewGuid(), Email = "user@matchpoint.dev" };

        var (accessToken, expiresAt) = svc.GenerateAccessToken(user, "Test User");
        var refresh1 = svc.GenerateRefreshToken();
        var refresh2 = svc.GenerateRefreshToken();

        var jwt = new JwtSecurityTokenHandler().ReadJwtToken(accessToken);
        Assert.Equal(user.Id.ToString(), jwt.Subject);
        Assert.Equal("user@matchpoint.dev", jwt.Claims.First(c => c.Type == JwtRegisteredClaimNames.Email).Value);
        Assert.Equal("Test User", jwt.Claims.First(c => c.Type == "full_name").Value);
        Assert.True(expiresAt > DateTimeOffset.UtcNow);
        Assert.NotEqual(refresh1, refresh2);
    }

    [Fact]
    public void RefreshTokenHasher_UsesStableSha256HexDigest()
    {
        const string token = "high-entropy-refresh-token-fixture";

        var hash = RefreshTokenHasher.Hash(token);

        Assert.Equal(64, hash.Length);
        Assert.All(hash, c => Assert.True(Uri.IsHexDigit(c)));
        Assert.Equal(hash, RefreshTokenHasher.Hash(token));
        Assert.NotEqual(hash, RefreshTokenHasher.Hash(token + "x"));
        Assert.NotEqual(token, hash);
    }
}
