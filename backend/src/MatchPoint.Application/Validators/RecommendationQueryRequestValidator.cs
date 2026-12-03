using FluentValidation;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Recommendations;

namespace MatchPoint.Application.Validators;

public sealed class RecommendationQueryRequestValidator : AbstractValidator<RecommendationQueryRequest>
{
    private readonly ApiProtectionOptions _limits;

    public RecommendationQueryRequestValidator(ApiProtectionOptions? limits = null)
    {
        _limits = limits ?? new ApiProtectionOptions();
        RuleFor(x => x.Page)
            .InclusiveBetween(1, _limits.MaxPage)
            .WithMessage($"Page must be between 1 and {_limits.MaxPage}.");
        RuleFor(x => x.PageSize)
            .InclusiveBetween(1, 50)
            .WithMessage("Page size must be between 1 and 50.");
        RuleFor(x => x.OpportunityTypes)
            .Must(ValidFilterValues)
            .WithMessage("Opportunity type filters are invalid or too numerous.");
        RuleFor(x => x.WorkModes)
            .Must(ValidFilterValues)
            .WithMessage("Work mode filters are invalid or too numerous.");
    }

    private bool ValidFilterValues(string[]? values) =>
        values is null
        || (values.Length <= _limits.MaxFilterValues
            && values.All(value => !string.IsNullOrWhiteSpace(value)
                && value.Length <= _limits.MaxFilterValueLength));
}
