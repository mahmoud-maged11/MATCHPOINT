using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;

namespace MatchPoint.Application.DTOs.Recommendations;

public class RecommendationQueryRequest
{
    public string[]? OpportunityTypes { get; set; }
    public string[]? WorkModes { get; set; }
    public bool IncludeUnknownStatus { get; set; } = false;
    public int Page { get; set; } = 1;
    public int PageSize { get; set; } = 20;
}

public class RecommendedOpportunityDto
{
    public OpportunitySummaryDto Opportunity { get; set; } = new();
    public OpportunityMatchDto Match { get; set; } = new();
}

public class RecommendationFeedDto
{
    public bool IsPersonalized { get; set; }
    public string? FallbackReason { get; set; }
    public PagedResult<RecommendedOpportunityDto> Results { get; set; } = new();
}

public class OpportunityMatchDto
{
    public Guid OpportunityId { get; set; }
    public double? OverallScore { get; set; }
    public bool IsEvaluable { get; set; }
    public double AppliedWeightTotal { get; set; }
    public MatchFactorsDto Factors { get; set; } = new();
    public List<string> MatchingSkills { get; set; } = [];
    public List<string> MissingSkills { get; set; } = [];
    public List<string> RecommendationReasons { get; set; } = [];
    public List<string> UnknownInformation { get; set; } = [];
}

public class MatchFactorsDto
{
    public MatchFactorDetailDto Skills { get; set; } = new() { Weight = 0.45 };
    public MatchFactorDetailDto CareerInterest { get; set; } = new() { Weight = 0.20 };
    public MatchFactorDetailDto Experience { get; set; } = new() { Weight = 0.15 };
    public MatchFactorDetailDto Location { get; set; } = new() { Weight = 0.10 };
    public MatchFactorDetailDto WorkMode { get; set; } = new() { Weight = 0.10 };
}

public class MatchFactorDetailDto
{
    public double? Score { get; set; }
    public double Weight { get; set; }
    public bool IsEvaluated { get; set; }
    public string? Reason { get; set; }
}

public class SkillGapDto
{
    public Guid OpportunityId { get; set; }
    public string OpportunityTitle { get; set; } = string.Empty;
    public bool HasRequiredSkillsData { get; set; }
    public int TotalRequiredSkills { get; set; }
    public int MatchingCount { get; set; }
    public int MissingCount { get; set; }
    public double? CoverageRatio { get; set; }
    public List<string> MatchingSkills { get; set; } = [];
    public List<string> MissingSkills { get; set; } = [];
    public List<string> UserSkills { get; set; } = [];
    public string? Note { get; set; }
}
