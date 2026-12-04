namespace MatchPoint.Application.DTOs.Opportunities;

public class OpportunitySearchRequest
{
    public string? Q { get; set; }
    public string[]? OpportunityTypes { get; set; }
    public string[]? CategoryKeys { get; set; }
    public string[]? OrganizationKeys { get; set; }
    public string[]? LocationKeys { get; set; }
    public string[]? WorkModes { get; set; }
    public string[]? EmploymentTypes { get; set; }
    public string[]? ExperienceLevels { get; set; }
    public string[]? SkillKeys { get; set; }
    public string[]? Sources { get; set; }
    public string[]? Statuses { get; set; }
    public DateTimeOffset? PublishedFrom { get; set; }
    public DateTimeOffset? PublishedTo { get; set; }
    public decimal? SalaryMin { get; set; }
    public decimal? SalaryMax { get; set; }
    public string? Currency { get; set; }
    public bool? HasDisclosedSalary { get; set; }
    public string Sort { get; set; } = "newest";
    public int Page { get; set; } = 1;
    public int PageSize { get; set; } = 20;
}

public class OpportunitySummaryDto
{
    public Guid OpportunityId { get; set; }
    public Guid PrimarySourceListingId { get; set; }
    public string Title { get; set; } = string.Empty;
    public string? Organization { get; set; }
    public string? OrganizationKey { get; set; }
    public string OpportunityType { get; set; } = string.Empty;
    public OpportunityLocationDto Location { get; set; } = new();
    public string? ApplicantEligibilityRaw { get; set; }
    public List<string>? WorkModes { get; set; }
    public List<string>? EmploymentTypes { get; set; }
    public List<string>? Categories { get; set; }
    public List<string>? RequiredSkills { get; set; }
    public OpportunityExperienceDto Experience { get; set; } = new();
    public OpportunitySalaryDto Salary { get; set; } = new();
    public OpportunityDatesDto Dates { get; set; } = new();
    public OpportunityLifecycleDto Lifecycle { get; set; } = new();
    public string PrimarySourceName { get; set; } = string.Empty;
    public string PrimarySourceUrl { get; set; } = string.Empty;
    public long SourceCount { get; set; }
    public bool IsMultiSource { get; set; }
    public List<string> SourceNames { get; set; } = new();
    public DateTimeOffset FirstSeenAt { get; set; }
    public DateTimeOffset LastSeenAt { get; set; }
    public DateTimeOffset LatestCollectedAt { get; set; }
}

public class OpportunityDetailDto : OpportunitySummaryDto
{
    public string? Description { get; set; }
    public string? Requirements { get; set; }
    public string? EducationLevel { get; set; }
    public OpportunitySourcesSummaryDto Sources { get; set; } = new();
}

public class OpportunityLocationDto
{
    public string? LocationKey { get; set; }
    public string? Display { get; set; }
    public string? City { get; set; }
    public string? Governorate { get; set; }
    public string? Country { get; set; }
    public string? CountryCode { get; set; }
    public bool IsOnlineLocationLabel { get; set; }
}

public class OpportunityExperienceDto
{
    public string? Level { get; set; }
    public string? LevelRaw { get; set; }
    public decimal? YearsMin { get; set; }
    public decimal? YearsMax { get; set; }
}

public class OpportunitySalaryDto
{
    public decimal? Min { get; set; }
    public decimal? Max { get; set; }
    public decimal? Midpoint { get; set; }
    public string? Currency { get; set; }
    public string? Period { get; set; }
    public bool HasDisclosedSalary { get; set; }
}

public class OpportunityDatesDto
{
    public DateTimeOffset? PublishedAt { get; set; }
    public string? PublishedAtRaw { get; set; }
    public string? PublishedAtPrecision { get; set; }
    public DateTimeOffset? Deadline { get; set; }
    public string? DeadlineRaw { get; set; }
    public string? DeadlinePrecision { get; set; }
    public bool IsDeadlineReliable { get; set; }
}

public class OpportunityLifecycleDto
{
    public string EffectiveStatus { get; set; } = string.Empty;
    public string PrimaryEffectiveStatus { get; set; } = string.Empty;
    public DateTimeOffset LifecycleEvaluatedAt { get; set; }
}

public class OpportunitySourcesSummaryDto
{
    public string PrimarySourceName { get; set; } = string.Empty;
    public string PrimarySourceUrl { get; set; } = string.Empty;
    public long SourceCount { get; set; }
    public List<OpportunitySourceLinkDto> AllSourceUrls { get; set; } = new();
    public bool HasSourceAttributeConflicts { get; set; }
    public List<string> ConflictingAttributes { get; set; } = new();
}

public class OpportunitySourceLinkDto
{
    public string SourceName { get; set; } = string.Empty;
    public Guid SourceListingId { get; set; }
    public string SourceUrl { get; set; } = string.Empty;
    public bool IsPrimarySource { get; set; }
    public string MatchMethod { get; set; } = string.Empty;
    public string EffectiveStatus { get; set; } = string.Empty;
}

public class OpportunitySourceDetailDto
{
    public Guid SourceListingId { get; set; }
    public Guid OpportunityId { get; set; }
    public string SourceName { get; set; } = string.Empty;
    public string SourceDisplayName { get; set; } = string.Empty;
    public string SourceOpportunityId { get; set; } = string.Empty;
    public string SourceUrl { get; set; } = string.Empty;
    public string? ExternalApplicationUrlRaw { get; set; }
    public string MatchMethod { get; set; } = string.Empty;
    public bool IsPrimarySource { get; set; }
    public int SourceAuthorityRank { get; set; }
    public string SourceTitle { get; set; } = string.Empty;
    public string? SourceOrganization { get; set; }
    public string SourceOpportunityType { get; set; } = string.Empty;
    public string? SourceLocationDisplay { get; set; }
    public string ObservedStatus { get; set; } = string.Empty;
    public string EffectiveStatus { get; set; } = string.Empty;
    public DateTimeOffset FirstSeenAt { get; set; }
    public DateTimeOffset LastSeenAt { get; set; }
}

public class OpportunityFiltersMetadataDto
{
    public IReadOnlyList<SourceFilterOptionDto> Sources { get; set; } = Array.Empty<SourceFilterOptionDto>();
    public IReadOnlyList<FilterCountOptionDto> OpportunityTypes { get; set; } = Array.Empty<FilterCountOptionDto>();
    public IReadOnlyList<FilterCountOptionDto> WorkModes { get; set; } = Array.Empty<FilterCountOptionDto>();
    public IReadOnlyList<FilterCountOptionDto> EmploymentTypes { get; set; } = Array.Empty<FilterCountOptionDto>();
    public IReadOnlyList<FilterCountOptionDto> ExperienceLevels { get; set; } = Array.Empty<FilterCountOptionDto>();
    public IReadOnlyList<FilterCountOptionDto> Statuses { get; set; } = Array.Empty<FilterCountOptionDto>();
    public IReadOnlyList<KeyedFilterOptionDto> Categories { get; set; } = Array.Empty<KeyedFilterOptionDto>();
    public IReadOnlyList<KeyedFilterOptionDto> Locations { get; set; } = Array.Empty<KeyedFilterOptionDto>();
    public IReadOnlyList<KeyedFilterOptionDto> Organizations { get; set; } = Array.Empty<KeyedFilterOptionDto>();
    public IReadOnlyList<KeyedFilterOptionDto> Skills { get; set; } = Array.Empty<KeyedFilterOptionDto>();
}

public class SourceFilterOptionDto
{
    public string SourceName { get; set; } = string.Empty;
    public string DisplayName { get; set; } = string.Empty;
    public long CanonicalCount { get; set; }
}

public class FilterCountOptionDto
{
    public string Value { get; set; } = string.Empty;
    public long Count { get; set; }
}

public class KeyedFilterOptionDto
{
    public string Key { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public long ActiveCount { get; set; }
    public long TotalCount { get; set; }
}
