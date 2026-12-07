using FluentValidation;
using MatchPoint.Application.DTOs.Users;

namespace MatchPoint.Application.Validators;

public class UpdateCareerProfileRequestValidator : AbstractValidator<UpdateCareerProfileRequest>
{
    private static readonly string[] ValidExperienceLevels =
        ["entry_level", "junior", "mid_level", "senior", "lead", "manager", "executive", "unknown"];

    private static readonly string[] ValidWorkModes =
        ["on_site", "remote", "hybrid", "unknown"];

    private static readonly string[] ValidEmploymentTypes =
        ["full_time", "part_time", "contract", "temporary", "freelance", "unknown"];

    private static readonly string[] ValidOpportunityTypes =
        ["job", "internship", "graduate_program", "training", "scholarship", "grant", "competition", "hackathon", "freelance", "volunteering", "event"];

    public UpdateCareerProfileRequestValidator()
    {
        RuleFor(x => x.FullName)
            .NotEmpty().WithMessage("Full name cannot be empty.")
            .MaximumLength(200)
            .When(x => x.FullName is not null);

        RuleFor(x => x.ExperienceLevel)
            .Must(v => ValidExperienceLevels.Contains(v!.ToLowerInvariant()))
            .WithMessage($"Experience level must be one of: {string.Join(", ", ValidExperienceLevels)}.")
            .When(x => !string.IsNullOrWhiteSpace(x.ExperienceLevel));

        RuleFor(x => x.PreferredLocation).MaximumLength(200);
        RuleFor(x => x.EducationLevel).MaximumLength(200);
        RuleFor(x => x.AboutMe).MaximumLength(2000);

        RuleFor(x => x.LinkedInUrl)
            .Must(BeAValidHttpUrl).WithMessage("LinkedIn URL must be a valid HTTP/HTTPS URL.")
            .MaximumLength(500)
            .When(x => !string.IsNullOrWhiteSpace(x.LinkedInUrl));

        RuleFor(x => x.PortfolioUrl)
            .Must(BeAValidHttpUrl).WithMessage("Portfolio URL must be a valid HTTP/HTTPS URL.")
            .MaximumLength(500)
            .When(x => !string.IsNullOrWhiteSpace(x.PortfolioUrl));

        RuleForEach(x => x.PreferredWorkModes)
            .Must(m => ValidWorkModes.Contains(m.ToLowerInvariant()))
            .WithMessage($"Work mode must be one of: {string.Join(", ", ValidWorkModes)}.")
            .When(x => x.PreferredWorkModes is not null);

        RuleForEach(x => x.PreferredEmploymentTypes)
            .Must(t => ValidEmploymentTypes.Contains(t.ToLowerInvariant()))
            .WithMessage($"Employment type must be one of: {string.Join(", ", ValidEmploymentTypes)}.")
            .When(x => x.PreferredEmploymentTypes is not null);

        RuleForEach(x => x.PreferredOpportunityTypes)
            .Must(t => ValidOpportunityTypes.Contains(t.ToLowerInvariant()))
            .WithMessage($"Opportunity type must be one of: {string.Join(", ", ValidOpportunityTypes)}.")
            .When(x => x.PreferredOpportunityTypes is not null);
    }

    private static bool BeAValidHttpUrl(string? url) =>
        Uri.TryCreate(url, UriKind.Absolute, out var uri) &&
        (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps);
}

public class AddUserSkillRequestValidator : AbstractValidator<AddUserSkillRequest>
{
    public AddUserSkillRequestValidator()
    {
        RuleFor(x => x.SkillKeyOrName)
            .NotEmpty().WithMessage("Skill key or name is required.")
            .MaximumLength(200);

        RuleFor(x => x.ProficiencyLevel)
            .MaximumLength(50);
    }
}
