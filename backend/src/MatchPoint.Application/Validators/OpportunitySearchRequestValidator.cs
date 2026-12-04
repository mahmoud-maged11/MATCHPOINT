using FluentValidation;
using MatchPoint.Application.DTOs.Opportunities;

namespace MatchPoint.Application.Validators;

public class OpportunitySearchRequestValidator : AbstractValidator<OpportunitySearchRequest>
{
    private static readonly string[] AllowedSortValues = ["newest", "relevance", "recently_collected"];
    private static readonly string[] AllowedStatuses = ["active", "expired", "closed", "unknown", "all"];

    public OpportunitySearchRequestValidator()
    {
        RuleFor(x => x.Page)
            .GreaterThanOrEqualTo(1)
            .WithMessage("Page must be at least 1.");

        RuleFor(x => x.PageSize)
            .InclusiveBetween(1, 50)
            .WithMessage("Page size must be between 1 and 50.");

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
}
