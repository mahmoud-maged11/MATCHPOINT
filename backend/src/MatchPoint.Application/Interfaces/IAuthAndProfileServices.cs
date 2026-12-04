using MatchPoint.Application.DTOs.Auth;
using MatchPoint.Application.DTOs.Users;

namespace MatchPoint.Application.Interfaces;

public interface IAuthService
{
    Task<AuthResponseDto> RegisterAsync(RegisterRequest request, CancellationToken cancellationToken = default);
    Task<AuthResponseDto> LoginAsync(LoginRequest request, CancellationToken cancellationToken = default);
    Task<AuthResponseDto> RefreshTokenAsync(RefreshTokenRequest request, CancellationToken cancellationToken = default);
    Task LogoutAsync(Guid userId, LogoutRequest request, CancellationToken cancellationToken = default);
    Task<UserSummaryDto> GetCurrentUserAsync(Guid userId, CancellationToken cancellationToken = default);
}

public interface IUserProfileService
{
    Task<CareerProfileDto> GetProfileAsync(Guid userId, CancellationToken cancellationToken = default);
    Task<CareerProfileDto> UpdateProfileAsync(Guid userId, UpdateCareerProfileRequest request, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<UserSkillDto>> GetSkillsAsync(Guid userId, CancellationToken cancellationToken = default);
    Task<UserSkillDto> AddSkillAsync(Guid userId, AddUserSkillRequest request, CancellationToken cancellationToken = default);
    Task RemoveSkillAsync(Guid userId, string skillKey, CancellationToken cancellationToken = default);
}

public interface ITaxonomyRepository
{
    Task<IReadOnlyList<SkillCatalogDto>> SearchSkillsAsync(string? query, int limit = 50, CancellationToken cancellationToken = default);
    Task<SkillCatalogDto?> FindSkillByKeyOrNameAsync(string keyOrName, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<CategoryCatalogDto>> SearchCategoriesAsync(string? query, int limit = 50, CancellationToken cancellationToken = default);
}
