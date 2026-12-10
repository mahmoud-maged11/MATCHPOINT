namespace MatchPoint.Domain.Entities;

public class RefreshToken
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    // Token is retained as a nullable, cleared legacy column for upgrade compatibility.
    // New refresh tokens are represented only by their SHA-256 digest.
    public string? Token { get; set; }
    public string? TokenHash { get; set; }
    public DateTimeOffset ExpiresAt { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? RevokedAt { get; set; }
    public bool IsRevoked { get; set; }

    public ApplicationUser User { get; set; } = null!;

    public bool IsActive => !IsRevoked && DateTimeOffset.UtcNow < ExpiresAt;
}
