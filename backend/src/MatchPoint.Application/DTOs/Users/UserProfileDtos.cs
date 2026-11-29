namespace MatchPoint.Application.DTOs.Users;

public class CareerProfileDto
{
    public Guid UserId { get; set; }
    public string FullName { get; set; } = string.Empty;
    public string? ExperienceLevel { get; set; }
    public string? PreferredLocation { get; set; }
    public string? EducationLevel { get; set; }
    public string? AboutMe { get; set; }
    public string? LinkedInUrl { get; set; }
    public string? PortfolioUrl { get; set; }
    public List<string> PreferredWorkModes { get; set; } = [];
    public List<string> PreferredEmploymentTypes { get; set; } = [];
    public List<string> PreferredOpportunityTypes { get; set; } = [];
    public List<string> CareerInterests { get; set; } = [];
    public List<string> TargetRoles { get; set; } = [];
    public List<string> PreferredCategoryKeys { get; set; } = [];
    public List<UserSkillDto> Skills { get; set; } = [];
    public DateTimeOffset UpdatedAt { get; set; }
}

public class UpdateCareerProfileRequest
{
    public string? FullName { get; set; }
    public string? ExperienceLevel { get; set; }
    public string? PreferredLocation { get; set; }
    public string? EducationLevel { get; set; }
    public string? AboutMe { get; set; }
    public string? LinkedInUrl { get; set; }
    public string? PortfolioUrl { get; set; }
    public List<string>? PreferredWorkModes { get; set; }
    public List<string>? PreferredEmploymentTypes { get; set; }
    public List<string>? PreferredOpportunityTypes { get; set; }
    public List<string>? CareerInterests { get; set; }
    public List<string>? TargetRoles { get; set; }
    public List<string>? PreferredCategoryKeys { get; set; }
}

public class UserSkillDto
{
    public string SkillKey { get; set; } = string.Empty;
    public string SkillName { get; set; } = string.Empty;
    public string? ProficiencyLevel { get; set; }
    public DateTimeOffset AddedAt { get; set; }
}

public class AddUserSkillRequest
{
    public string SkillKeyOrName { get; set; } = string.Empty;
    public string? ProficiencyLevel { get; set; }
}

public class SkillCatalogDto
{
    public string SkillKey { get; set; } = string.Empty;
    public string SkillName { get; set; } = string.Empty;
    public string? SkillGroup { get; set; }
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}

public class CategoryCatalogDto
{
    public string CategoryKey { get; set; } = string.Empty;
    public string CategoryName { get; set; } = string.Empty;
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}
