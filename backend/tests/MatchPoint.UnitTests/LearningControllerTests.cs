using MatchPoint.Api.Controllers;
using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.Interfaces;
using MatchPoint.Application.Validators;
using MatchPoint.Domain.Exceptions;
using Microsoft.AspNetCore.Mvc;

namespace MatchPoint.UnitTests;

public class LearningControllerTests
{
    [Fact]
    public async Task Search_ForcesTrainingOpportunityType_AndForwardsSupportedFilters()
    {
        var repository = new RecordingOpportunityRepository();
        var controller = new LearningController(repository, new OpportunitySearchRequestValidator());

        var result = await controller.Search(
            q: "python",
            categoryKeys: ["data_science"],
            sources: ["egyincs"],
            workModes: ["remote"],
            page: 2,
            pageSize: 15,
            sort: "newest");

        var okResult = Assert.IsType<OkObjectResult>(result);
        var envelope = Assert.IsType<ApiResponse<PagedResult<OpportunitySummaryDto>>>(okResult.Value);
        Assert.True(envelope.Success);
        Assert.NotNull(repository.LastSearchRequest);
        Assert.Equal(["training"], repository.LastSearchRequest!.OpportunityTypes);
        Assert.Equal("python", repository.LastSearchRequest.Q);
        Assert.Equal(["data_science"], repository.LastSearchRequest.CategoryKeys);
        Assert.Equal(["egyincs"], repository.LastSearchRequest.Sources);
        Assert.Equal(["remote"], repository.LastSearchRequest.WorkModes);
        Assert.Equal(2, repository.LastSearchRequest.Page);
        Assert.Equal(15, repository.LastSearchRequest.PageSize);
    }

    [Fact]
    public async Task GetById_ReturnsTrainingRecord_WhenTypeIsTraining()
    {
        var trainingId = Guid.NewGuid();
        var repository = new RecordingOpportunityRepository
        {
            ByIdResult = new OpportunityDetailDto
            {
                OpportunityId = trainingId,
                Title = "Data Analytics Bootcamp",
                OpportunityType = "training",
                PrimarySourceName = "egyincs",
                PrimarySourceUrl = "https://egyincs.com/courses/1"
            }
        };
        var controller = new LearningController(repository, new OpportunitySearchRequestValidator());

        var result = await controller.GetById(trainingId, CancellationToken.None);

        var okResult = Assert.IsType<OkObjectResult>(result);
        var envelope = Assert.IsType<ApiResponse<OpportunityDetailDto>>(okResult.Value);
        Assert.True(envelope.Success);
        Assert.Equal(trainingId, envelope.Data?.OpportunityId);
    }

    [Theory]
    [InlineData("job")]
    [InlineData("internship")]
    [InlineData("graduate_program")]
    public async Task GetById_ThrowsLearningNotFound_ForNonTrainingRecord(string nonTrainingType)
    {
        var id = Guid.NewGuid();
        var repository = new RecordingOpportunityRepository
        {
            ByIdResult = new OpportunityDetailDto
            {
                OpportunityId = id,
                Title = "Software Engineer",
                OpportunityType = nonTrainingType
            }
        };
        var controller = new LearningController(repository, new OpportunitySearchRequestValidator());

        var ex = await Assert.ThrowsAsync<NotFoundException>(() => controller.GetById(id, CancellationToken.None));
        Assert.Equal("LEARNING_OPPORTUNITY_NOT_FOUND", ex.ErrorCode);
    }

    [Fact]
    public async Task GetById_ThrowsLearningNotFound_WhenMissing()
    {
        var controller = new LearningController(
            new RecordingOpportunityRepository { ByIdResult = null },
            new OpportunitySearchRequestValidator());

        var ex = await Assert.ThrowsAsync<NotFoundException>(() => controller.GetById(Guid.NewGuid(), CancellationToken.None));
        Assert.Equal("LEARNING_OPPORTUNITY_NOT_FOUND", ex.ErrorCode);
    }

    [Fact]
    public async Task GetSources_ThrowsLearningNotFound_ForNonTrainingRecord()
    {
        var id = Guid.NewGuid();
        var repository = new RecordingOpportunityRepository
        {
            ByIdResult = new OpportunityDetailDto
            {
                OpportunityId = id,
                Title = "Backend Engineer",
                OpportunityType = "job"
            },
            SourcesResult =
            [
                new OpportunitySourceDetailDto
                {
                    OpportunityId = id,
                    SourceName = "wuzzuf",
                    SourceUrl = "https://wuzzuf.net/jobs/1"
                }
            ]
        };
        var controller = new LearningController(repository, new OpportunitySearchRequestValidator());

        var ex = await Assert.ThrowsAsync<NotFoundException>(() => controller.GetSources(id, CancellationToken.None));
        Assert.Equal("LEARNING_OPPORTUNITY_NOT_FOUND", ex.ErrorCode);
    }

    private sealed class RecordingOpportunityRepository : IOpportunityRepository
    {
        public OpportunitySearchRequest? LastSearchRequest { get; private set; }
        public OpportunityDetailDto? ByIdResult { get; set; }
        public IReadOnlyList<OpportunitySourceDetailDto>? SourcesResult { get; set; }

        public Task<PagedResult<OpportunitySummaryDto>> SearchAsync(
            OpportunitySearchRequest request,
            CancellationToken cancellationToken = default)
        {
            LastSearchRequest = request;
            return Task.FromResult(new PagedResult<OpportunitySummaryDto>
            {
                Items = [],
                Total = 0,
                Page = request.Page,
                PageSize = request.PageSize
            });
        }

        public Task<OpportunityDetailDto?> GetByIdAsync(Guid opportunityId, CancellationToken cancellationToken = default) =>
            Task.FromResult(ByIdResult);

        public Task<IReadOnlyList<OpportunitySourceDetailDto>?> GetSourcesByOpportunityIdAsync(
            Guid opportunityId,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(SourcesResult);

        public Task<OpportunityFiltersMetadataDto> GetFiltersMetadataAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(new OpportunityFiltersMetadataDto());

        public Task<IReadOnlyDictionary<Guid, OpportunityDetailDto>> GetBatchWithFallbackAsync(
            IReadOnlyCollection<(Guid OpportunityId, Guid PrimarySourceListingId)> references,
            CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyDictionary<Guid, OpportunityDetailDto>>(new Dictionary<Guid, OpportunityDetailDto>());

        public Task<IReadOnlyList<OpportunitySummaryDto>> GetRecommendationCandidatesAsync(
            string[] skillKeys,
            string[] categoryKeys,
            string[]? opportunityTypes,
            string[]? workModes,
            bool includeUnknownStatus,
            int maxCandidates = 300,
            CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<OpportunitySummaryDto>>([]);
    }
}
