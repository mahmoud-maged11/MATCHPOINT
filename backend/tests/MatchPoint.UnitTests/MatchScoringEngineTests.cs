using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Services;

namespace MatchPoint.UnitTests;

public class MatchScoringEngineTests
{
    private readonly MatchScoringEngine _engine = new();

    [Fact]
    public void Score_CompleteProfileAndOpportunity_ReturnsDeterministicExplainableScore()
    {
        var profile = new CareerProfileDto
        {
            UserId = Guid.NewGuid(),
            FullName = "Mahmoud",
            ExperienceLevel = "mid_level",
            PreferredLocation = "Cairo",
            PreferredWorkModes = ["remote", "hybrid"],
            CareerInterests = ["Data Engineering"],
            TargetRoles = ["Backend Engineer"],
            Skills =
            [
                new UserSkillDto { SkillKey = "k1", SkillName = "Python" },
                new UserSkillDto { SkillKey = "k2", SkillName = "SQL" }
            ]
        };

        var opp = new OpportunitySummaryDto
        {
            OpportunityId = Guid.NewGuid(),
            Title = "Backend Engineer",
            Categories = ["Software Engineering"],
            RequiredSkills = ["Python", "SQL", "Docker"],
            WorkModes = ["hybrid"],
            Experience = new OpportunityExperienceDto { Level = "mid_level" },
            Location = new OpportunityLocationDto { Display = "Cairo, Egypt", City = "Cairo", Country = "Egypt" }
        };

        var match1 = _engine.Score(profile, opp);
        var match2 = _engine.Score(profile, opp);

        Assert.True(match1.IsEvaluable);
        Assert.Equal(1.0, match1.AppliedWeightTotal);
        Assert.Equal(match1.OverallScore, match2.OverallScore); // deterministic
        Assert.Equal(["Python", "SQL"], match1.MatchingSkills);
        Assert.Equal(["Docker"], match1.MissingSkills);
        Assert.True(match1.Factors.Experience.Score == 1.0);
        Assert.True(match1.Factors.Location.Score == 1.0);
        Assert.True(match1.Factors.WorkMode.Score == 1.0);
        Assert.NotEmpty(match1.RecommendationReasons);
        Assert.Empty(match1.UnknownInformation);
    }

    [Fact]
    public void Score_UnknownOpportunityFields_ExcludesWeightsInsteadOfPenalizing()
    {
        var profile = new CareerProfileDto
        {
            ExperienceLevel = "junior",
            PreferredLocation = "Cairo",
            PreferredWorkModes = ["remote"],
            Skills = [new UserSkillDto { SkillKey = "k1", SkillName = "C#" }]
        };

        var opp = new OpportunitySummaryDto
        {
            OpportunityId = Guid.NewGuid(),
            Title = "Junior C# Developer",
            RequiredSkills = ["C#"],
            WorkModes = null, // unknown
            Experience = new OpportunityExperienceDto { Level = "unknown" },
            Location = new OpportunityLocationDto { Display = null }
        };

        var match = _engine.Score(profile, opp);

        Assert.True(match.IsEvaluable);
        Assert.Equal(0.45, match.AppliedWeightTotal); // only skills evaluated!
        Assert.Equal(1.0, match.OverallScore); // not penalized by unknown fields
        Assert.False(match.Factors.Experience.IsEvaluated);
        Assert.False(match.Factors.Location.IsEvaluated);
        Assert.False(match.Factors.WorkMode.IsEvaluated);
        Assert.NotEmpty(match.UnknownInformation);
    }

    [Fact]
    public void HasSufficientProfile_EmptyProfile_ReturnsFalse()
    {
        var emptyProfile = new CareerProfileDto { UserId = Guid.NewGuid(), FullName = "New User" };
        Assert.False(_engine.HasSufficientProfileForPersonalization(emptyProfile));
    }

    [Fact]
    public void CalculateSkillGap_ComputesAccurateMatchingAndMissing()
    {
        var profile = new CareerProfileDto
        {
            Skills =
            [
                new UserSkillDto { SkillKey = "k1", SkillName = "Python" },
                new UserSkillDto { SkillKey = "k2", SkillName = "PostgreSQL" }
            ]
        };

        var opp = new OpportunitySummaryDto
        {
            OpportunityId = Guid.NewGuid(),
            Title = "Data Engineer",
            RequiredSkills = ["Python", "SQL", "Airflow", "PostgreSQL"]
        };

        var gap = _engine.CalculateSkillGap(profile, opp);

        Assert.True(gap.HasRequiredSkillsData);
        Assert.Equal(4, gap.TotalRequiredSkills);
        Assert.Equal(2, gap.MatchingCount);
        Assert.Equal(2, gap.MissingCount);
        Assert.Equal(0.5, gap.CoverageRatio);
        Assert.Equal(["Python", "PostgreSQL"], gap.MatchingSkills);
        Assert.Equal(["SQL", "Airflow"], gap.MissingSkills);
    }

    [Fact]
    public void CalculateSkillGap_NullRequiredSkills_PreservesMissingMetadata()
    {
        var profile = new CareerProfileDto
        {
            Skills = [new UserSkillDto { SkillKey = "k1", SkillName = "Python" }]
        };

        var opp = new OpportunitySummaryDto
        {
            OpportunityId = Guid.NewGuid(),
            Title = "Training Program",
            RequiredSkills = null
        };

        var gap = _engine.CalculateSkillGap(profile, opp);

        Assert.False(gap.HasRequiredSkillsData);
        Assert.Null(gap.CoverageRatio);
        Assert.Empty(gap.MissingSkills);
        Assert.NotNull(gap.Note);
    }
}
