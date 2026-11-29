namespace MatchPoint.Application.DTOs.Insights;

public class InsightsOverviewDto
{
    public long TotalCanonicalOpportunities { get; set; }
    public long ActiveCanonicalOpportunities { get; set; }
    public long ExpiredCanonicalOpportunities { get; set; }
    public long ClosedCanonicalOpportunities { get; set; }
    public long UnknownStatusCanonicalOpportunities { get; set; }
    public long TotalSourceListings { get; set; }
    public long MultiSourceOpportunities { get; set; }
    public long DisclosedSalaryOpportunities { get; set; }
    public string DatasetScopeNote { get; set; } =
        "Counts reflect canonical opportunities aggregated from the 8 supported MATCHPOINT sources and do not represent the entire Egyptian job market.";
    public IReadOnlyList<CategoryBreakdownDto> ByOpportunityType { get; set; } = [];
    public IReadOnlyList<CategoryBreakdownDto> ByExperienceLevel { get; set; } = [];
}

public class CategoryBreakdownDto
{
    public string Label { get; set; } = string.Empty;
    public long CanonicalCount { get; set; }
    public long ActiveCount { get; set; }
}

public class SkillDemandInsightDto
{
    public string SkillKey { get; set; } = string.Empty;
    public string SkillName { get; set; } = string.Empty;
    public string? SkillGroup { get; set; }
    public bool IsCandidateSkill { get; set; }
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
    public decimal? ShareOfOpportunitiesWithSkills { get; set; }
}

public class OrganizationInsightDto
{
    public string OrganizationKey { get; set; } = string.Empty;
    public string OrganizationName { get; set; } = string.Empty;
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}

public class CategoryInsightDto
{
    public string CategoryKey { get; set; } = string.Empty;
    public string CategoryName { get; set; } = string.Empty;
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
    public long ExpiredOpportunityCount { get; set; }
    public long ClosedOpportunityCount { get; set; }
    public long UnknownOpportunityCount { get; set; }
    public long DisclosedSalaryOpportunityCount { get; set; }
}

public class LocationInsightDto
{
    public string LocationKey { get; set; } = string.Empty;
    public string LocationDisplay { get; set; } = string.Empty;
    public string? StandardizedCity { get; set; }
    public string? StandardizedGovernorate { get; set; }
    public string? StandardizedCountry { get; set; }
    public string? CountryCode { get; set; }
    public bool IsOnlineLocationLabel { get; set; }
    public bool IsUnreportedLocation { get; set; }
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}

public class TrendPointDto
{
    public DateTime PublishedDate { get; set; }
    public int PublishedYear { get; set; }
    public int PublishedMonth { get; set; }
    public string OpportunityType { get; set; } = string.Empty;
    public string EffectiveStatus { get; set; } = string.Empty;
    public long CanonicalOpportunityCount { get; set; }
    public long MultiSourceOpportunityCount { get; set; }
    public long DisclosedSalaryOpportunityCount { get; set; }
}

public class WorkModesAndEmploymentInsightDto
{
    public IReadOnlyList<WorkModeBucketDto> WorkModes { get; set; } = [];
    public IReadOnlyList<EmploymentTypeBucketDto> EmploymentTypes { get; set; } = [];
}

public class WorkModeBucketDto
{
    public string WorkMode { get; set; } = string.Empty;
    public bool IsUnreportedBucket { get; set; }
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}

public class EmploymentTypeBucketDto
{
    public string EmploymentType { get; set; } = string.Empty;
    public bool IsUnreportedBucket { get; set; }
    public long CanonicalOpportunityCount { get; set; }
    public long ActiveOpportunityCount { get; set; }
}

public class SourceInsightDto
{
    public string SourceName { get; set; } = string.Empty;
    public string SourceDisplayName { get; set; } = string.Empty;
    public int SourceAuthorityRank { get; set; }
    public long TotalSourceListings { get; set; }
    public long CanonicalOpportunitiesContributed { get; set; }
    public long PrimaryCanonicalOpportunities { get; set; }
    public long MultiSourceListings { get; set; }
    public long PrimaryActiveOpportunities { get; set; }
}
