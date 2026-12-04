using Microsoft.AspNetCore.Identity;

namespace MatchPoint.Domain.Entities;

public class ApplicationUser : IdentityUser<Guid>
{
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? LastLoginAt { get; set; }
    public bool IsActive { get; set; } = true;

    public UserProfile? Profile { get; set; }
    public UserPreference? Preferences { get; set; }
    public ICollection<UserSkill> Skills { get; set; } = new List<UserSkill>();
    public ICollection<SavedOpportunity> SavedOpportunities { get; set; } = new List<SavedOpportunity>();
    public ICollection<RefreshToken> RefreshTokens { get; set; } = new List<RefreshToken>();
}
