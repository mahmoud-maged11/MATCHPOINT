using FluentValidation;
using MatchPoint.Application.DTOs.SavedOpportunities;
using MatchPoint.Domain.Enums;

namespace MatchPoint.Application.Validators;

public class SaveOpportunityRequestValidator : AbstractValidator<SaveOpportunityRequest>
{
    public SaveOpportunityRequestValidator()
    {
        RuleFor(x => x.Notes)
            .MaximumLength(2000)
            .WithMessage("Notes cannot exceed 2000 characters.");

        RuleFor(x => x.ApplicationStatus)
            .Must(s => Enum.TryParse<ApplicationTrackingStatus>(s, ignoreCase: true, out _))
            .WithMessage("Invalid application status. Allowed values: saved, applied, interviewing, offered, rejected, withdrawn.")
            .When(x => !string.IsNullOrWhiteSpace(x.ApplicationStatus));
    }
}
