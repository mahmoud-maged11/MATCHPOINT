using MatchPoint.Domain.Enums;

namespace MatchPoint.Domain.Entities;

public class SavedOpportunity
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public Guid OpportunityId { get; set; }
    public Guid PrimarySourceListingId { get; set; }
    public DateTimeOffset SavedAt { get; set; } = DateTimeOffset.UtcNow;
    public string? Notes { get; set; }
    public ApplicationTrackingStatus ApplicationStatus { get; set; } = ApplicationTrackingStatus.Saved;

    public ApplicationUser User { get; set; } = null!;
}
