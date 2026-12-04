using MatchPoint.Application.Common;
using MatchPoint.Domain.Exceptions;

namespace MatchPoint.UnitTests;

public class FoundationTests
{
    [Fact]
    public void ApiResponse_Ok_SetsSuccessAndData()
    {
        var response = ApiResponse<string>.Ok("hello");

        Assert.True(response.Success);
        Assert.Equal("hello", response.Data);
        Assert.Null(response.Error);
    }

    [Fact]
    public void ApiResponse_Fail_SetsErrorAndClearsSuccess()
    {
        var response = ApiResponse<string>.Fail("NOT_FOUND", "Item missing");

        Assert.False(response.Success);
        Assert.Null(response.Data);
        Assert.NotNull(response.Error);
        Assert.Equal("NOT_FOUND", response.Error.Code);
        Assert.Equal("Item missing", response.Error.Message);
    }

    [Fact]
    public void PagedResult_HasNextPage_CalculatesCorrectly()
    {
        var page1 = new PagedResult<int> { Items = [1, 2], Total = 5, Page = 1, PageSize = 2 };
        var page3 = new PagedResult<int> { Items = [5], Total = 5, Page = 3, PageSize = 2 };

        Assert.True(page1.HasNextPage);
        Assert.False(page3.HasNextPage);
    }

    [Fact]
    public void DomainExceptions_HaveExpectedStatusCodes()
    {
        Assert.Equal(404, new NotFoundException("missing").StatusCode);
        Assert.Equal(400, new BadRequestException("bad").StatusCode);
        Assert.Equal(401, new UnauthorizedException().StatusCode);
        Assert.Equal(403, new ForbiddenException().StatusCode);
        Assert.Equal(409, new ConflictException("dup").StatusCode);
    }
}
