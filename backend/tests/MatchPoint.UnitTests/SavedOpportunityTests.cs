using MatchPoint.Application.DTOs.SavedOpportunities;
using MatchPoint.Application.Validators;

namespace MatchPoint.UnitTests;

public class SavedOpportunityTests
{
    private readonly SaveOpportunityRequestValidator _validator = new();

    [Theory]
    [InlineData("saved")]
    [InlineData("applied")]
    [InlineData("interviewing")]
    [InlineData("offered")]
    [InlineData("rejected")]
    [InlineData("withdrawn")]
    public void SaveValidator_ValidStatus_Passes(string status)
    {
        var req = new SaveOpportunityRequest { ApplicationStatus = status, Notes = "Great role" };
        Assert.True(_validator.Validate(req).IsValid);
    }

    [Fact]
    public void SaveValidator_InvalidStatus_Fails()
    {
        var req = new SaveOpportunityRequest { ApplicationStatus = "invalid_status" };
        Assert.False(_validator.Validate(req).IsValid);
    }

    [Fact]
    public void SaveValidator_NotesTooLong_Fails()
    {
        var req = new SaveOpportunityRequest { Notes = new string('a', 2001) };
        Assert.False(_validator.Validate(req).IsValid);
    }
}
