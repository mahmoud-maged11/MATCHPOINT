using MatchPoint.Application.DTOs.Opportunities;

namespace MatchPoint.Application.DTOs.SavedOpportunities;

public class SaveOpportunityRequest
{
    public string? Notes { get; set; }
    public string? ApplicationStatus { get; set; }
}

public class SavedOpportunityDto
{
    public Guid Id { get; set; }
    public Guid OpportunityId { get; set; }
    public Guid PrimarySourceListingId { get; set; }
    public DateTimeOffset SavedAt { get; set; }
    public string? Notes { get; set; }
    public string ApplicationStatus { get; set; } = "saved";
    public bool CanonicalIdShifted { get; set; }
    public OpportunityDetailDto? Opportunity { get; set; }
}
