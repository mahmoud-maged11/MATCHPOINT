namespace MatchPoint.Domain.Entities;

public class RefreshToken
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public string Token { get; set; } = string.Empty;
    public DateTimeOffset ExpiresAt { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? RevokedAt { get; set; }
    public string? ReplacedByToken { get; set; }
    public bool IsRevoked { get; set; }

    public ApplicationUser User { get; set; } = null!;

    public bool IsActive => !IsRevoked && DateTimeOffset.UtcNow < ExpiresAt;
}
