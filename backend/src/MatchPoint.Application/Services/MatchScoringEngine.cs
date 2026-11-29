using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.Recommendations;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;

namespace MatchPoint.Application.Services;

public class MatchScoringEngine : IMatchScoringEngine
{
    private const double SkillsWeight = 0.45;
    private const double CareerInterestWeight = 0.20;
    private const double ExperienceWeight = 0.15;
    private const double LocationWeight = 0.10;
    private const double WorkModeWeight = 0.10;

    private static readonly Dictionary<string, int> ExperienceRank = new(StringComparer.OrdinalIgnoreCase)
    {
        ["entry_level"] = 0,
        ["junior"] = 1,
        ["mid_level"] = 2,
        ["senior"] = 3,
        ["lead"] = 4,
        ["manager"] = 5,
        ["executive"] = 6
    };

    public bool HasSufficientProfileForPersonalization(CareerProfileDto profile) =>
        profile.Skills.Count > 0 ||
        profile.CareerInterests.Count > 0 ||
        profile.TargetRoles.Count > 0 ||
        profile.PreferredCategoryKeys.Count > 0 ||
        (!string.IsNullOrWhiteSpace(profile.ExperienceLevel) &&
         !profile.ExperienceLevel.Equals("unknown", StringComparison.OrdinalIgnoreCase)) ||
        !string.IsNullOrWhiteSpace(profile.PreferredLocation) ||
        profile.PreferredWorkModes.Count > 0;

    public OpportunityMatchDto Score(CareerProfileDto profile, OpportunitySummaryDto opportunity)
    {
        var reasons = new List<string>();
        var unknownInfo = new List<string>();

        var userSkillNames = profile.Skills
            .Select(s => s.SkillName.Trim())
            .Where(s => !string.IsNullOrEmpty(s))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);

        // 1. Skills Alignment (45%)
        var reqSkills = opportunity.RequiredSkills?
            .Where(s => !string.IsNullOrWhiteSpace(s))
            .Select(s => s.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var matchingSkills = new List<string>();
        var missingSkills = new List<string>();
        MatchFactorDetailDto skillsFactor;

        if (reqSkills is { Count: > 0 })
        {
            foreach (var req in reqSkills)
            {
                if (userSkillNames.Contains(req))
                    matchingSkills.Add(req);
                else
                    missingSkills.Add(req);
            }

            if (userSkillNames.Count > 0)
            {
                var score = Math.Round((double)matchingSkills.Count / reqSkills.Count, 4);
                var reason = matchingSkills.Count > 0
                    ? $"Matches {matchingSkills.Count} of {reqSkills.Count} required skills ({string.Join(", ", matchingSkills.Take(5))})."
                    : $"0 of {reqSkills.Count} required skills matched.";
                skillsFactor = new MatchFactorDetailDto
                {
                    Weight = SkillsWeight,
                    Score = score,
                    IsEvaluated = true,
                    Reason = reason
                };
                if (matchingSkills.Count > 0)
                    reasons.Add(reason);
            }
            else
            {
                skillsFactor = new MatchFactorDetailDto { Weight = SkillsWeight, IsEvaluated = false };
                unknownInfo.Add("Your profile has no skills listed yet.");
            }
        }
        else
        {
            skillsFactor = new MatchFactorDetailDto { Weight = SkillsWeight, IsEvaluated = false };
            unknownInfo.Add("Opportunity does not list structured required skills.");
        }

        // 2. Career Interest / Category / Target Roles (20%)
        var interestFactor = EvaluateCareerInterest(profile, opportunity, reasons, unknownInfo);

        // 3. Experience Alignment (15%)
        var experienceFactor = EvaluateExperience(profile, opportunity, reasons, unknownInfo);

        // 4. Location Preference (10%)
        var locationFactor = EvaluateLocation(profile, opportunity, reasons, unknownInfo);

        // 5. Work Mode Preference (10%)
        var workModeFactor = EvaluateWorkMode(profile, opportunity, reasons, unknownInfo);

        var factors = new[] { skillsFactor, interestFactor, experienceFactor, locationFactor, workModeFactor };
        var appliedWeight = Math.Round(factors.Where(f => f.IsEvaluated).Sum(f => f.Weight), 4);
        var weightedSum = factors
            .Where(f => f.IsEvaluated && f.Score.HasValue)
            .Sum(f => f.Score!.Value * f.Weight);

        double? overallScore = appliedWeight > 0
            ? Math.Round(weightedSum / appliedWeight, 4)
            : null;

        return new OpportunityMatchDto
        {
            OpportunityId = opportunity.OpportunityId,
            OverallScore = overallScore,
            IsEvaluable = appliedWeight > 0,
            AppliedWeightTotal = appliedWeight,
            Factors = new MatchFactorsDto
            {
                Skills = skillsFactor,
                CareerInterest = interestFactor,
                Experience = experienceFactor,
                Location = locationFactor,
                WorkMode = workModeFactor
            },
            MatchingSkills = matchingSkills,
            MissingSkills = missingSkills,
            RecommendationReasons = reasons,
            UnknownInformation = unknownInfo
        };
    }

    public SkillGapDto CalculateSkillGap(CareerProfileDto profile, OpportunitySummaryDto opportunity)
    {
        var userSkills = profile.Skills
            .Select(s => s.SkillName.Trim())
            .Where(s => !string.IsNullOrEmpty(s))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(s => s)
            .ToList();

        var userSkillSet = userSkills.ToHashSet(StringComparer.OrdinalIgnoreCase);

        var reqSkills = opportunity.RequiredSkills?
            .Where(s => !string.IsNullOrWhiteSpace(s))
            .Select(s => s.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        if (reqSkills is null || reqSkills.Count == 0)
        {
            return new SkillGapDto
            {
                OpportunityId = opportunity.OpportunityId,
                OpportunityTitle = opportunity.Title,
                HasRequiredSkillsData = false,
                TotalRequiredSkills = 0,
                MatchingCount = 0,
                MissingCount = 0,
                CoverageRatio = null,
                MatchingSkills = [],
                MissingSkills = [],
                UserSkills = userSkills,
                Note = opportunity.RequiredSkills is null
                    ? "Required skills were not provided by the source for this opportunity."
                    : "This opportunity explicitly lists no required skills."
            };
        }

        var matching = new List<string>();
        var missing = new List<string>();

        foreach (var req in reqSkills)
        {
            if (userSkillSet.Contains(req))
                matching.Add(req);
            else
                missing.Add(req);
        }

        return new SkillGapDto
        {
            OpportunityId = opportunity.OpportunityId,
            OpportunityTitle = opportunity.Title,
            HasRequiredSkillsData = true,
            TotalRequiredSkills = reqSkills.Count,
            MatchingCount = matching.Count,
            MissingCount = missing.Count,
            CoverageRatio = Math.Round((double)matching.Count / reqSkills.Count, 4),
            MatchingSkills = matching,
            MissingSkills = missing,
            UserSkills = userSkills,
            Note = null
        };
    }

    private static MatchFactorDetailDto EvaluateCareerInterest(
        CareerProfileDto profile,
        OpportunitySummaryDto opportunity,
        List<string> reasons,
        List<string> unknownInfo)
    {
        var userInterests = profile.CareerInterests
            .Concat(profile.TargetRoles)
            .Where(x => !string.IsNullOrWhiteSpace(x))
            .Select(x => x.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var oppCategories = opportunity.Categories ?? [];
        var hasOppSignals = oppCategories.Count > 0 || !string.IsNullOrWhiteSpace(opportunity.Title);

        if (userInterests.Count == 0 && profile.PreferredCategoryKeys.Count == 0)
        {
            unknownInfo.Add("No career interests or target roles configured in your profile.");
            return new MatchFactorDetailDto { Weight = CareerInterestWeight, IsEvaluated = false };
        }

        if (!hasOppSignals)
        {
            unknownInfo.Add("Opportunity category information is unavailable.");
            return new MatchFactorDetailDto { Weight = CareerInterestWeight, IsEvaluated = false };
        }

        var title = opportunity.Title;
        var matchedTerms = userInterests
            .Where(term =>
                title.Contains(term, StringComparison.OrdinalIgnoreCase) ||
                oppCategories.Any(c => c.Contains(term, StringComparison.OrdinalIgnoreCase) ||
                                       term.Contains(c, StringComparison.OrdinalIgnoreCase)))
            .ToList();

        var score = matchedTerms.Count > 0
            ? Math.Min(1.0, 0.6 + 0.2 * matchedTerms.Count)
            : 0.0;

        var reason = matchedTerms.Count > 0
            ? $"Aligns with your interests/roles: {string.Join(", ", matchedTerms.Take(3))}."
            : "No direct overlap with your target roles or career interests.";

        if (score > 0)
            reasons.Add(reason);

        return new MatchFactorDetailDto
        {
            Weight = CareerInterestWeight,
            Score = Math.Round(score, 4),
            IsEvaluated = true,
            Reason = reason
        };
    }

    private static MatchFactorDetailDto EvaluateExperience(
        CareerProfileDto profile,
        OpportunitySummaryDto opportunity,
        List<string> reasons,
        List<string> unknownInfo)
    {
        var userLevel = profile.ExperienceLevel;
        var oppLevel = opportunity.Experience.Level;

        if (string.IsNullOrWhiteSpace(userLevel) || !ExperienceRank.TryGetValue(userLevel, out var userRank))
        {
            unknownInfo.Add("Your experience level is not specified.");
            return new MatchFactorDetailDto { Weight = ExperienceWeight, IsEvaluated = false };
        }

        if (string.IsNullOrWhiteSpace(oppLevel) || !ExperienceRank.TryGetValue(oppLevel, out var oppRank))
        {
            unknownInfo.Add("Opportunity experience level is not specified by the source.");
            return new MatchFactorDetailDto { Weight = ExperienceWeight, IsEvaluated = false };
        }

        var diff = Math.Abs(userRank - oppRank);
        var score = diff switch
        {
            0 => 1.0,
            1 => 0.65,
            2 => 0.30,
            _ => 0.0
        };

        var reason = diff == 0
            ? $"Exact experience level match ({oppLevel})."
            : $"Experience level '{oppLevel}' compared to your '{userLevel}' profile.";

        if (score >= 0.65)
            reasons.Add(reason);

        return new MatchFactorDetailDto
        {
            Weight = ExperienceWeight,
            Score = score,
            IsEvaluated = true,
            Reason = reason
        };
    }

    private static MatchFactorDetailDto EvaluateLocation(
        CareerProfileDto profile,
        OpportunitySummaryDto opportunity,
        List<string> reasons,
        List<string> unknownInfo)
    {
        if (string.IsNullOrWhiteSpace(profile.PreferredLocation))
        {
            unknownInfo.Add("Your preferred location is not set.");
            return new MatchFactorDetailDto { Weight = LocationWeight, IsEvaluated = false };
        }

        var loc = opportunity.Location;
        var hasLocation = loc.IsOnlineLocationLabel ||
                          !string.IsNullOrWhiteSpace(loc.Display) ||
                          !string.IsNullOrWhiteSpace(loc.City) ||
                          !string.IsNullOrWhiteSpace(loc.Governorate) ||
                          !string.IsNullOrWhiteSpace(loc.Country);

        if (!hasLocation)
        {
            unknownInfo.Add("Opportunity location is not specified by the source.");
            return new MatchFactorDetailDto { Weight = LocationWeight, IsEvaluated = false };
        }

        var pref = profile.PreferredLocation.Trim();
        var isRemoteOrOnline = loc.IsOnlineLocationLabel ||
                               (opportunity.WorkModes?.Contains("remote", StringComparer.OrdinalIgnoreCase) ?? false);

        var matchesLocation =
            (!string.IsNullOrWhiteSpace(loc.Display) && loc.Display.Contains(pref, StringComparison.OrdinalIgnoreCase)) ||
            (!string.IsNullOrWhiteSpace(loc.City) && loc.City.Contains(pref, StringComparison.OrdinalIgnoreCase)) ||
            (!string.IsNullOrWhiteSpace(loc.Governorate) && loc.Governorate.Contains(pref, StringComparison.OrdinalIgnoreCase)) ||
            (!string.IsNullOrWhiteSpace(loc.Country) && loc.Country.Contains(pref, StringComparison.OrdinalIgnoreCase));

        double score;
        string reason;
        if (matchesLocation)
        {
            score = 1.0;
            reason = $"Location matches your preference ({loc.Display ?? pref}).";
            reasons.Add(reason);
        }
        else if (isRemoteOrOnline)
        {
            score = 0.85;
            reason = "Available online/remotely regardless of preferred city.";
            reasons.Add(reason);
        }
        else
        {
            score = 0.0;
            reason = $"Location ({loc.Display}) differs from your preferred location ({pref}).";
        }

        return new MatchFactorDetailDto
        {
            Weight = LocationWeight,
            Score = score,
            IsEvaluated = true,
            Reason = reason
        };
    }

    private static MatchFactorDetailDto EvaluateWorkMode(
        CareerProfileDto profile,
        OpportunitySummaryDto opportunity,
        List<string> reasons,
        List<string> unknownInfo)
    {
        if (profile.PreferredWorkModes.Count == 0)
        {
            unknownInfo.Add("Your preferred work modes are not set.");
            return new MatchFactorDetailDto { Weight = WorkModeWeight, IsEvaluated = false };
        }

        var oppModes = opportunity.WorkModes?
            .Where(m => !string.Equals(m, "unknown", StringComparison.OrdinalIgnoreCase))
            .ToList();

        if (oppModes is null || oppModes.Count == 0)
        {
            unknownInfo.Add("Opportunity work mode is not specified by the source.");
            return new MatchFactorDetailDto { Weight = WorkModeWeight, IsEvaluated = false };
        }

        var overlap = oppModes
            .Where(m => profile.PreferredWorkModes.Contains(m, StringComparer.OrdinalIgnoreCase))
            .ToList();

        var score = overlap.Count > 0 ? 1.0 : 0.0;
        var reason = overlap.Count > 0
            ? $"Supports your preferred work mode ({string.Join(", ", overlap)})."
            : $"Work mode ({string.Join(", ", oppModes)}) does not match your preferences.";

        if (score > 0)
            reasons.Add(reason);

        return new MatchFactorDetailDto
        {
            Weight = WorkModeWeight,
            Score = score,
            IsEvaluated = true,
            Reason = reason
        };
    }
}
