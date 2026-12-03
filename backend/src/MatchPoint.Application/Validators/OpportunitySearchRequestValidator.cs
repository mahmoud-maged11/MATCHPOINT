using FluentValidation;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;

namespace MatchPoint.Application.Validators;

public class OpportunitySearchRequestValidator : AbstractValidator<OpportunitySearchRequest>
{
    private static readonly string[] AllowedSortValues = ["newest", "relevance", "recently_collected"];
    private static readonly string[] AllowedStatuses = ["active", "expired", "closed", "unknown", "all"];
    private readonly ApiProtectionOptions _limits;

    public OpportunitySearchRequestValidator(ApiProtectionOptions? limits = null)
    {
        _limits = limits ?? new ApiProtectionOptions();

        RuleFor(x => x.Page)
            .InclusiveBetween(1, _limits.MaxPage)
            .WithMessage($"Page must be between 1 and {_limits.MaxPage}.");

        RuleFor(x => x.PageSize)
            .InclusiveBetween(1, 50)
            .WithMessage("Page size must be between 1 and 50.");

        RuleFor(x => x.Q)
            .MaximumLength(_limits.MaxSearchQueryLength)
            .WithMessage($"Search query cannot exceed {_limits.MaxSearchQueryLength} characters.");

        RuleFor(x => x.OpportunityTypes).Must(ValidFilterValues).WithMessage("Opportunity type filters are invalid or too numerous.");
        RuleFor(x => x.CategoryKeys).Must(ValidFilterValues).WithMessage("Category filters are invalid or too numerous.");
        RuleFor(x => x.OrganizationKeys).Must(ValidFilterValues).WithMessage("Organization filters are invalid or too numerous.");
        RuleFor(x => x.LocationKeys).Must(ValidFilterValues).WithMessage("Location filters are invalid or too numerous.");
        RuleFor(x => x.WorkModes).Must(ValidFilterValues).WithMessage("Work mode filters are invalid or too numerous.");
        RuleFor(x => x.EmploymentTypes).Must(ValidFilterValues).WithMessage("Employment type filters are invalid or too numerous.");
        RuleFor(x => x.ExperienceLevels).Must(ValidFilterValues).WithMessage("Experience filters are invalid or too numerous.");
        RuleFor(x => x.SkillKeys).Must(ValidFilterValues).WithMessage("Skill filters are invalid or too numerous.");
        RuleFor(x => x.Sources).Must(ValidFilterValues).WithMessage("Source filters are invalid or too numerous.");

        RuleFor(x => x.Sort)
            .Must(s => AllowedSortValues.Contains(s.ToLowerInvariant()))
            .WithMessage($"Sort must be one of: {string.Join(", ", AllowedSortValues)}.");

        RuleFor(x => x.Statuses)
            .Must(statuses => statuses == null || statuses.All(s => AllowedStatuses.Contains(s.ToLowerInvariant())))
            .WithMessage($"Status values must be from: {string.Join(", ", AllowedStatuses)}.");

        RuleFor(x => x.SalaryMin)
            .GreaterThanOrEqualTo(0)
            .When(x => x.SalaryMin.HasValue)
            .WithMessage("Minimum salary cannot be negative.");

        RuleFor(x => x.SalaryMax)
            .GreaterThanOrEqualTo(0)
            .When(x => x.SalaryMax.HasValue)
            .WithMessage("Maximum salary cannot be negative.");

        RuleFor(x => x)
            .Must(x => !x.SalaryMin.HasValue || !x.SalaryMax.HasValue || x.SalaryMin <= x.SalaryMax)
            .WithMessage("Minimum salary cannot exceed maximum salary.");

        RuleFor(x => x)
            .Must(x => !x.PublishedFrom.HasValue || !x.PublishedTo.HasValue || x.PublishedFrom <= x.PublishedTo)
            .WithMessage("PublishedFrom date cannot be after PublishedTo date.");

        RuleFor(x => x.Currency)
            .Length(3)
            .When(x => !string.IsNullOrWhiteSpace(x.Currency))
            .WithMessage("Currency must be a 3-letter ISO 4217 code.");
    }

    private bool ValidFilterValues(string[]? values) =>
        values is null
        || (values.Length <= _limits.MaxFilterValues
            && values.All(value => !string.IsNullOrWhiteSpace(value)
                && value.Length <= _limits.MaxFilterValueLength));
}
