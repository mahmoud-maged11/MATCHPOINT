namespace MatchPoint.Domain.Entities;

public class RefreshToken
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    // Token is retained as a nullable, one-release migration field only. New tokens never populate it.
    public string? Token { get; set; }
    public string? TokenHash { get; set; }
    public DateTimeOffset ExpiresAt { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? RevokedAt { get; set; }
    // ReplacedByToken is retained only for migration compatibility; new rotations use the hash field.
    public string? ReplacedByToken { get; set; }
    public string? ReplacedByTokenHash { get; set; }
    public bool IsRevoked { get; set; }

    public ApplicationUser User { get; set; } = null!;

    public bool IsActive => !IsRevoked && DateTimeOffset.UtcNow < ExpiresAt;
}
