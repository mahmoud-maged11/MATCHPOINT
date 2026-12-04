using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.Validators;
using MatchPoint.Infrastructure.Persistence.Warehouse;

namespace MatchPoint.UnitTests;

public class OpportunityValidationAndHelperTests
{
    private readonly OpportunitySearchRequestValidator _validator = new();

    [Fact]
    public void SearchValidator_DefaultRequest_IsValid()
    {
        var result = _validator.Validate(new OpportunitySearchRequest());
        Assert.True(result.IsValid);
    }

    [Theory]
    [InlineData(0, 20)]
    [InlineData(1, 0)]
    [InlineData(1, 51)]
    public void SearchValidator_InvalidPagination_Fails(int page, int pageSize)
    {
        var result = _validator.Validate(new OpportunitySearchRequest { Page = page, PageSize = pageSize });
        Assert.False(result.IsValid);
    }

    [Fact]
    public void SearchValidator_InvalidSort_Fails()
    {
        var result = _validator.Validate(new OpportunitySearchRequest { Sort = "random" });
        Assert.False(result.IsValid);
    }

    [Fact]
    public void SearchValidator_InvalidStatus_Fails()
    {
        var result = _validator.Validate(new OpportunitySearchRequest { Statuses = ["active", "deleted"] });
        Assert.False(result.IsValid);
    }

    [Fact]
    public void SearchValidator_SalaryMinGreaterThanMax_Fails()
    {
        var result = _validator.Validate(new OpportunitySearchRequest { SalaryMin = 20000, SalaryMax = 10000 });
        Assert.False(result.IsValid);
    }

    [Fact]
    public void SearchValidator_InvalidCurrencyLength_Fails()
    {
        var result = _validator.Validate(new OpportunitySearchRequest { Currency = "EG" });
        Assert.False(result.IsValid);
    }

    [Fact]
    public void ParseNullableStringList_PreservesNullVsEmptyArrayVsValues()
    {
        Assert.Null(WarehouseQueryHelper.ParseNullableStringList(null));

        var empty = WarehouseQueryHelper.ParseNullableStringList("[]");
        Assert.NotNull(empty);
        Assert.Empty(empty);

        var values = WarehouseQueryHelper.ParseNullableStringList("[\"remote\",\"hybrid\"]");
        Assert.NotNull(values);
        Assert.Equal(2, values.Count);
        Assert.Contains("remote", values);
        Assert.Contains("hybrid", values);
    }
}
