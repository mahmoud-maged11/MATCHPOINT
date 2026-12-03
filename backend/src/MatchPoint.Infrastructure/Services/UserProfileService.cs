using System.Text.Json;
using MatchPoint.Application.DTOs.Users;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Entities;
using MatchPoint.Domain.Exceptions;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.EntityFrameworkCore;
using Npgsql;

namespace MatchPoint.Infrastructure.Services;

public class UserProfileService : IUserProfileService
{
    private readonly ApplicationDbContext _dbContext;
    private readonly ITaxonomyRepository _taxonomyRepository;

    public UserProfileService(
        ApplicationDbContext dbContext,
        ITaxonomyRepository taxonomyRepository)
    {
        _dbContext = dbContext;
        _taxonomyRepository = taxonomyRepository;
    }

    public async Task<CareerProfileDto> GetProfileAsync(Guid userId, CancellationToken cancellationToken = default)
    {
        var user = await _dbContext.Users
            .AsNoTracking()
            .Include(u => u.Profile)
            .Include(u => u.Preferences)
            .Include(u => u.Skills)
            .FirstOrDefaultAsync(u => u.Id == userId, cancellationToken)
            ?? throw new NotFoundException("User not found.", "USER_NOT_FOUND");

        return MapCareerProfile(user);
    }

    public async Task<CareerProfileDto> UpdateProfileAsync(
        Guid userId,
        UpdateCareerProfileRequest request,
        CancellationToken cancellationToken = default)
    {
        var user = await _dbContext.Users
            .Include(u => u.Profile)
            .Include(u => u.Preferences)
            .Include(u => u.Skills)
            .FirstOrDefaultAsync(u => u.Id == userId, cancellationToken)
            ?? throw new NotFoundException("User not found.", "USER_NOT_FOUND");

        var now = DateTimeOffset.UtcNow;

        if (user.Profile is null)
        {
            user.Profile = new UserProfile { UserId = userId, CreatedAt = now };
            _dbContext.UserProfiles.Add(user.Profile);
        }

        if (request.FullName is not null)
            user.Profile.FullName = request.FullName.Trim();
        if (request.ExperienceLevel is not null)
            user.Profile.ExperienceLevel = request.ExperienceLevel.Trim().ToLowerInvariant();
        if (request.PreferredLocation is not null)
            user.Profile.PreferredLocation = request.PreferredLocation.Trim();
        if (request.EducationLevel is not null)
            user.Profile.EducationLevel = request.EducationLevel.Trim();
        if (request.AboutMe is not null)
            user.Profile.AboutMe = request.AboutMe.Trim();
        if (request.LinkedInUrl is not null)
            user.Profile.LinkedInUrl = request.LinkedInUrl.Trim();
        if (request.PortfolioUrl is not null)
            user.Profile.PortfolioUrl = request.PortfolioUrl.Trim();
        user.Profile.UpdatedAt = now;

        if (user.Preferences is null)
        {
            user.Preferences = new UserPreference { UserId = userId };
            _dbContext.UserPreferences.Add(user.Preferences);
        }

        if (request.PreferredWorkModes is not null)
            user.Preferences.PreferredWorkModesJson = SerializeDistinctLower(request.PreferredWorkModes);
        if (request.PreferredEmploymentTypes is not null)
            user.Preferences.PreferredEmploymentTypesJson = SerializeDistinctLower(request.PreferredEmploymentTypes);
        if (request.PreferredOpportunityTypes is not null)
            user.Preferences.PreferredOpportunityTypesJson = SerializeDistinctLower(request.PreferredOpportunityTypes);
        if (request.CareerInterests is not null)
            user.Preferences.CareerInterestsJson = SerializeDistinctTrimmed(request.CareerInterests);
        if (request.TargetRoles is not null)
            user.Preferences.TargetRolesJson = SerializeDistinctTrimmed(request.TargetRoles);
        if (request.PreferredCategoryKeys is not null)
            user.Preferences.PreferredCategoryKeysJson = SerializeDistinctTrimmed(request.PreferredCategoryKeys);
        user.Preferences.UpdatedAt = now;

        await _dbContext.SaveChangesAsync(cancellationToken);

        return MapCareerProfile(user);
    }

    public async Task<IReadOnlyList<UserSkillDto>> GetSkillsAsync(Guid userId, CancellationToken cancellationToken = default)
    {
        return await _dbContext.UserSkills
            .AsNoTracking()
            .Where(s => s.UserId == userId)
            .OrderBy(s => s.SkillName)
            .Select(s => new UserSkillDto
            {
                SkillKey = s.SkillKey,
                SkillName = s.SkillName,
                ProficiencyLevel = s.ProficiencyLevel,
                AddedAt = s.AddedAt
            })
            .ToListAsync(cancellationToken);
    }

    public async Task<UserSkillDto> AddSkillAsync(
        Guid userId,
        AddUserSkillRequest request,
        CancellationToken cancellationToken = default)
    {
        var input = request.SkillKeyOrName.Trim();

        // A missing taxonomy row is a valid custom skill; infrastructure failures are not.
        SkillCatalogDto? warehouseSkill;
        try
        {
            warehouseSkill = await _taxonomyRepository.FindSkillByKeyOrNameAsync(input, cancellationToken);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (NpgsqlException)
        {
            throw new ServiceUnavailableException(
                "Skill taxonomy is temporarily unavailable.",
                "TAXONOMY_UNAVAILABLE");
        }
        catch (TimeoutException)
        {
            throw new ServiceUnavailableException(
                "Skill taxonomy is temporarily unavailable.",
                "TAXONOMY_UNAVAILABLE");
        }

        var skillKey = warehouseSkill?.SkillKey ?? $"custom:{input.ToLowerInvariant()}";
        var skillName = warehouseSkill?.SkillName ?? input;

        var existing = await _dbContext.UserSkills
            .FirstOrDefaultAsync(s => s.UserId == userId && s.SkillKey == skillKey, cancellationToken);

        if (existing is not null)
        {
            throw new ConflictException($"Skill '{skillName}' is already in your profile.", "SKILL_ALREADY_EXISTS");
        }

        var entity = new UserSkill
        {
            UserId = userId,
            SkillKey = skillKey,
            SkillName = skillName,
            ProficiencyLevel = request.ProficiencyLevel?.Trim(),
            AddedAt = DateTimeOffset.UtcNow
        };

        _dbContext.UserSkills.Add(entity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        return new UserSkillDto
        {
            SkillKey = entity.SkillKey,
            SkillName = entity.SkillName,
            ProficiencyLevel = entity.ProficiencyLevel,
            AddedAt = entity.AddedAt
        };
    }

    public async Task RemoveSkillAsync(Guid userId, string skillKey, CancellationToken cancellationToken = default)
    {
        var entity = await _dbContext.UserSkills
            .FirstOrDefaultAsync(s => s.UserId == userId && s.SkillKey == skillKey, cancellationToken)
            ?? throw new NotFoundException($"Skill '{skillKey}' was not found in your profile.", "SKILL_NOT_FOUND");

        _dbContext.UserSkills.Remove(entity);
        await _dbContext.SaveChangesAsync(cancellationToken);
    }

    private static CareerProfileDto MapCareerProfile(ApplicationUser user)
    {
        var p = user.Profile;
        var pref = user.Preferences;

        return new CareerProfileDto
        {
            UserId = user.Id,
            FullName = p?.FullName ?? string.Empty,
            ExperienceLevel = p?.ExperienceLevel,
            PreferredLocation = p?.PreferredLocation,
            EducationLevel = p?.EducationLevel,
            AboutMe = p?.AboutMe,
            LinkedInUrl = p?.LinkedInUrl,
            PortfolioUrl = p?.PortfolioUrl,
            PreferredWorkModes = DeserializeList(pref?.PreferredWorkModesJson),
            PreferredEmploymentTypes = DeserializeList(pref?.PreferredEmploymentTypesJson),
            PreferredOpportunityTypes = DeserializeList(pref?.PreferredOpportunityTypesJson),
            CareerInterests = DeserializeList(pref?.CareerInterestsJson),
            TargetRoles = DeserializeList(pref?.TargetRolesJson),
            PreferredCategoryKeys = DeserializeList(pref?.PreferredCategoryKeysJson),
            Skills = user.Skills
                .OrderBy(s => s.SkillName)
                .Select(s => new UserSkillDto
                {
                    SkillKey = s.SkillKey,
                    SkillName = s.SkillName,
                    ProficiencyLevel = s.ProficiencyLevel,
                    AddedAt = s.AddedAt
                })
                .ToList(),
            UpdatedAt = p?.UpdatedAt ?? user.CreatedAt
        };
    }

    private static List<string> DeserializeList(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return [];

        return JsonSerializer.Deserialize<List<string>>(json) ?? [];
    }

    private static string SerializeDistinctLower(IEnumerable<string> values) =>
        JsonSerializer.Serialize(values
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v.Trim().ToLowerInvariant())
            .Distinct()
            .ToList());

    private static string SerializeDistinctTrimmed(IEnumerable<string> values) =>
        JsonSerializer.Serialize(values
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList());
}
