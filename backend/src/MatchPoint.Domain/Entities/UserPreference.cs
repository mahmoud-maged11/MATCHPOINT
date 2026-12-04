namespace MatchPoint.Domain.Entities;

public class UserPreference
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public string PreferredWorkModesJson { get; set; } = "[]";
    public string PreferredEmploymentTypesJson { get; set; } = "[]";
    public string PreferredOpportunityTypesJson { get; set; } = "[]";
    public string CareerInterestsJson { get; set; } = "[]";
    public string TargetRolesJson { get; set; } = "[]";
    public string PreferredCategoryKeysJson { get; set; } = "[]";
    public DateTimeOffset UpdatedAt { get; set; } = DateTimeOffset.UtcNow;

    public ApplicationUser User { get; set; } = null!;
}
