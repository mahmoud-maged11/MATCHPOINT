using MatchPoint.Application.Common;
using MatchPoint.Application.DTOs.Opportunities;
using MatchPoint.Application.DTOs.SavedOpportunities;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Entities;
using MatchPoint.Domain.Enums;
using MatchPoint.Domain.Exceptions;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.EntityFrameworkCore;

namespace MatchPoint.Infrastructure.Services;

public class SavedOpportunityService : ISavedOpportunityService
{
    private readonly ApplicationDbContext _dbContext;
    private readonly IOpportunityRepository _opportunityRepository;

    public SavedOpportunityService(
        ApplicationDbContext dbContext,
        IOpportunityRepository opportunityRepository)
    {
        _dbContext = dbContext;
        _opportunityRepository = opportunityRepository;
    }

    public async Task<PagedResult<SavedOpportunityDto>> GetSavedAsync(
        Guid userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        var boundedPage = Math.Max(1, page);
        var boundedPageSize = Math.Clamp(pageSize, 1, 50);

        var query = _dbContext.SavedOpportunities
            .AsNoTracking()
            .Where(s => s.UserId == userId);

        var total = await query.LongCountAsync(cancellationToken);
        if (total == 0)
        {
            return new PagedResult<SavedOpportunityDto>
            {
                Items = Array.Empty<SavedOpportunityDto>(),
                Total = 0,
                Page = boundedPage,
                PageSize = boundedPageSize
            };
        }

        var savedRows = await query
            .OrderByDescending(s => s.SavedAt)
            .Skip((boundedPage - 1) * boundedPageSize)
            .Take(boundedPageSize)
            .ToListAsync(cancellationToken);

        var refs = savedRows
            .Select(s => (s.OpportunityId, s.PrimarySourceListingId))
            .ToList();

        var detailsById = await _opportunityRepository.GetBatchWithFallbackAsync(refs, cancellationToken);

        var items = savedRows.Select(s =>
        {
            detailsById.TryGetValue(s.OpportunityId, out var detail);
            return MapDto(s, detail);
        }).ToList();

        return new PagedResult<SavedOpportunityDto>
        {
            Items = items,
            Total = total,
            Page = boundedPage,
            PageSize = boundedPageSize
        };
    }

    public async Task<SavedOpportunityDto?> GetSavedByOpportunityIdAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        var saved = await _dbContext.SavedOpportunities
            .AsNoTracking()
            .FirstOrDefaultAsync(s => s.UserId == userId && s.OpportunityId == opportunityId, cancellationToken);

        if (saved is null)
            return null;

        var detailsById = await _opportunityRepository.GetBatchWithFallbackAsync(
            [(saved.OpportunityId, saved.PrimarySourceListingId)],
            cancellationToken);

        detailsById.TryGetValue(saved.OpportunityId, out var detail);
        return MapDto(saved, detail);
    }

    public async Task<SavedOpportunityDto> SaveAsync(
        Guid userId,
        Guid opportunityId,
        SaveOpportunityRequest? request,
        CancellationToken cancellationToken = default)
    {
        var existing = await _dbContext.SavedOpportunities
            .FirstOrDefaultAsync(s => s.UserId == userId && s.OpportunityId == opportunityId, cancellationToken);

        var oppDetail = await _opportunityRepository.GetByIdAsync(opportunityId, cancellationToken);

        if (existing is not null)
        {
            if (request?.Notes is not null)
                existing.Notes = request.Notes.Trim();

            if (!string.IsNullOrWhiteSpace(request?.ApplicationStatus) &&
                Enum.TryParse<ApplicationTrackingStatus>(request.ApplicationStatus, ignoreCase: true, out var parsedStatus))
            {
                existing.ApplicationStatus = parsedStatus;
            }

            await _dbContext.SaveChangesAsync(cancellationToken);
            return MapDto(existing, oppDetail);
        }

        if (oppDetail is null)
        {
            throw new NotFoundException($"Opportunity '{opportunityId}' was not found.", "OPPORTUNITY_NOT_FOUND");
        }

        var status = ApplicationTrackingStatus.Saved;
        if (!string.IsNullOrWhiteSpace(request?.ApplicationStatus) &&
            Enum.TryParse<ApplicationTrackingStatus>(request.ApplicationStatus, ignoreCase: true, out var initialStatus))
        {
            status = initialStatus;
        }

        var entity = new SavedOpportunity
        {
            UserId = userId,
            OpportunityId = oppDetail.OpportunityId,
            PrimarySourceListingId = oppDetail.PrimarySourceListingId,
            SavedAt = DateTimeOffset.UtcNow,
            Notes = request?.Notes?.Trim(),
            ApplicationStatus = status
        };

        _dbContext.SavedOpportunities.Add(entity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        return MapDto(entity, oppDetail);
    }

    public async Task RemoveAsync(
        Guid userId,
        Guid opportunityId,
        CancellationToken cancellationToken = default)
    {
        var entity = await _dbContext.SavedOpportunities
            .FirstOrDefaultAsync(s => s.UserId == userId && s.OpportunityId == opportunityId, cancellationToken)
            ?? throw new NotFoundException($"Saved opportunity '{opportunityId}' was not found.", "SAVED_OPPORTUNITY_NOT_FOUND");

        _dbContext.SavedOpportunities.Remove(entity);
        await _dbContext.SaveChangesAsync(cancellationToken);
    }

    private static SavedOpportunityDto MapDto(SavedOpportunity saved, OpportunityDetailDto? detail) => new()
    {
        Id = saved.Id,
        OpportunityId = saved.OpportunityId,
        PrimarySourceListingId = saved.PrimarySourceListingId,
        SavedAt = saved.SavedAt,
        Notes = saved.Notes,
        ApplicationStatus = saved.ApplicationStatus.ToString().ToLowerInvariant(),
        CanonicalIdShifted = detail is not null && detail.OpportunityId != saved.OpportunityId,
        Opportunity = detail
    };
}
