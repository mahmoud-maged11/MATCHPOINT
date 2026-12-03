using MatchPoint.Application.DTOs.Auth;
using MatchPoint.Application.Interfaces;
using MatchPoint.Domain.Entities;
using MatchPoint.Domain.Exceptions;
using MatchPoint.Infrastructure.Authentication;
using MatchPoint.Infrastructure.Configuration;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.Extensions.Options;

namespace MatchPoint.Infrastructure.Services;

public class AuthService : IAuthService
{
    private readonly UserManager<ApplicationUser> _userManager;
    private readonly ApplicationDbContext _dbContext;
    private readonly IJwtTokenService _jwtTokenService;
    private readonly JwtOptions _jwtOptions;

    public AuthService(
        UserManager<ApplicationUser> userManager,
        ApplicationDbContext dbContext,
        IJwtTokenService jwtTokenService,
        IOptions<JwtOptions> jwtOptions)
    {
        _userManager = userManager;
        _dbContext = dbContext;
        _jwtTokenService = jwtTokenService;
        _jwtOptions = jwtOptions.Value;
    }

    public async Task<AuthResponseDto> RegisterAsync(RegisterRequest request, CancellationToken cancellationToken = default)
    {
        var normalizedEmail = request.Email.Trim().ToLowerInvariant();
        var existingUser = await _userManager.Users
            .AsNoTracking()
            .FirstOrDefaultAsync(
                user => user.NormalizedEmail == normalizedEmail.ToUpperInvariant(),
                cancellationToken);
        if (existingUser is not null)
        {
            throw new ConflictException("An account with this email already exists.", "EMAIL_ALREADY_EXISTS");
        }

        if (!_dbContext.Database.IsRelational())
            return await RegisterCoreAsync(normalizedEmail, request, cancellationToken);

        var strategy = _dbContext.Database.CreateExecutionStrategy();
        return await strategy.ExecuteAsync(
            async () => await RegisterCoreAsync(normalizedEmail, request, cancellationToken));
    }

    private async Task<AuthResponseDto> RegisterCoreAsync(
        string normalizedEmail,
        RegisterRequest request,
        CancellationToken cancellationToken)
    {
        await using var transaction = _dbContext.Database.IsRelational()
            ? await _dbContext.Database.BeginTransactionAsync(cancellationToken)
            : null;

        var existingUser = await _userManager.Users
            .FirstOrDefaultAsync(
                user => user.NormalizedEmail == normalizedEmail.ToUpperInvariant(),
                cancellationToken);
        if (existingUser is not null)
            throw new ConflictException("An account with this email already exists.", "EMAIL_ALREADY_EXISTS");

        var now = DateTimeOffset.UtcNow;
        var fullName = request.FullName.Trim();
        var user = new ApplicationUser
        {
            Id = Guid.NewGuid(),
            Email = normalizedEmail,
            UserName = normalizedEmail,
            CreatedAt = now,
            LastLoginAt = now,
            IsActive = true
        };

        var createResult = await _userManager.CreateAsync(user, request.Password);
        if (!createResult.Succeeded)
        {
            var errors = createResult.Errors
                .GroupBy(e => e.Code)
                .ToDictionary(g => g.Key, g => g.Select(e => e.Description).ToArray());
            throw new ValidationException(errors);
        }

        _dbContext.UserProfiles.Add(new UserProfile
        {
            UserId = user.Id,
            FullName = fullName,
            CreatedAt = now,
            UpdatedAt = now
        });
        _dbContext.UserPreferences.Add(new UserPreference
        {
            UserId = user.Id,
            UpdatedAt = now
        });

        var refreshTokenValue = _jwtTokenService.GenerateRefreshToken();
        _dbContext.RefreshTokens.Add(CreateRefreshToken(user.Id, refreshTokenValue, now));
        await _dbContext.SaveChangesAsync(cancellationToken);
        if (transaction is not null)
            await transaction.CommitAsync(cancellationToken);

        var (accessToken, expiresAt) = _jwtTokenService.GenerateAccessToken(user, fullName);
        return new AuthResponseDto
        {
            AccessToken = accessToken,
            RefreshToken = refreshTokenValue,
            ExpiresAt = expiresAt,
            User = MapUserSummary(user, fullName)
        };
    }

    public async Task<AuthResponseDto> LoginAsync(LoginRequest request, CancellationToken cancellationToken = default)
    {
        var email = request.Email.Trim().ToLowerInvariant();
        var user = await _userManager.Users
            .Include(u => u.Profile)
            .FirstOrDefaultAsync(u => u.NormalizedEmail == email.ToUpperInvariant(), cancellationToken);

        if (user is null || !user.IsActive)
        {
            throw new UnauthorizedException("Invalid email or password.", "INVALID_CREDENTIALS");
        }

        if (await _userManager.IsLockedOutAsync(user))
        {
            throw new UnauthorizedException("Account is temporarily locked due to too many failed login attempts.", "ACCOUNT_LOCKED");
        }

        var isPasswordValid = await _userManager.CheckPasswordAsync(user, request.Password);
        if (!isPasswordValid)
        {
            await _userManager.AccessFailedAsync(user);
            throw new UnauthorizedException("Invalid email or password.", "INVALID_CREDENTIALS");
        }

        await _userManager.ResetAccessFailedCountAsync(user);

        var now = DateTimeOffset.UtcNow;
        user.LastLoginAt = now;

        var refreshTokenValue = _jwtTokenService.GenerateRefreshToken();
        var refreshToken = CreateRefreshToken(user.Id, refreshTokenValue, now);

        _dbContext.RefreshTokens.Add(refreshToken);
        await _dbContext.SaveChangesAsync(cancellationToken);

        var fullName = user.Profile?.FullName ?? string.Empty;
        var (accessToken, expiresAt) = _jwtTokenService.GenerateAccessToken(user, fullName);

        return new AuthResponseDto
        {
            AccessToken = accessToken,
            RefreshToken = refreshTokenValue,
            ExpiresAt = expiresAt,
            User = MapUserSummary(user, fullName)
        };
    }

    public async Task<AuthResponseDto> RefreshTokenAsync(RefreshTokenRequest request, CancellationToken cancellationToken = default)
    {
        if (!_dbContext.Database.IsRelational())
            return await RefreshTokenCoreAsync(request, cancellationToken);

        var strategy = _dbContext.Database.CreateExecutionStrategy();
        return await strategy.ExecuteAsync(
            async () => await RefreshTokenCoreAsync(request, cancellationToken));
    }

    private async Task<AuthResponseDto> RefreshTokenCoreAsync(RefreshTokenRequest request, CancellationToken cancellationToken)
    {
        var tokenHash = RefreshTokenHasher.Hash(request.RefreshToken);
        await using var transaction = _dbContext.Database.IsRelational()
            ? await _dbContext.Database.BeginTransactionAsync(cancellationToken)
            : null;

        var existingToken = await FindRefreshTokenForUpdateAsync(request.RefreshToken, tokenHash, cancellationToken);
        if (existingToken is not null)
        {
            await _dbContext.Entry(existingToken).Reference(rt => rt.User).LoadAsync(cancellationToken);
            await _dbContext.Entry(existingToken.User).Reference(user => user.Profile).LoadAsync(cancellationToken);
        }

        if (existingToken is null)
        {
            throw new UnauthorizedException("Invalid refresh token.", "INVALID_REFRESH_TOKEN");
        }

        if (existingToken.IsRevoked)
        {
            // Potential token reuse attack — revoke all active tokens for this user
            var activeTokens = await _dbContext.RefreshTokens
                .Where(rt => rt.UserId == existingToken.UserId && !rt.IsRevoked)
                .ToListAsync(cancellationToken);

            var nowRevoke = DateTimeOffset.UtcNow;
            foreach (var token in activeTokens)
            {
                token.IsRevoked = true;
                token.RevokedAt = nowRevoke;
            }
            await _dbContext.SaveChangesAsync(cancellationToken);
            if (transaction is not null)
                await transaction.CommitAsync(cancellationToken);

            throw new UnauthorizedException("Refresh token has been revoked.", "TOKEN_REVOKED");
        }

        if (existingToken.ExpiresAt <= DateTimeOffset.UtcNow)
        {
            throw new UnauthorizedException("Refresh token has expired.", "TOKEN_EXPIRED");
        }

        if (!existingToken.User.IsActive)
        {
            throw new UnauthorizedException("User account is inactive.", "ACCOUNT_INACTIVE");
        }

        var now = DateTimeOffset.UtcNow;
        var newRefreshTokenValue = _jwtTokenService.GenerateRefreshToken();

        existingToken.IsRevoked = true;
        existingToken.RevokedAt = now;
        existingToken.ReplacedByToken = null;
        existingToken.ReplacedByTokenHash = RefreshTokenHasher.Hash(newRefreshTokenValue);

        var newRefreshToken = CreateRefreshToken(existingToken.UserId, newRefreshTokenValue, now);

        _dbContext.RefreshTokens.Add(newRefreshToken);
        await _dbContext.SaveChangesAsync(cancellationToken);
        if (transaction is not null)
            await transaction.CommitAsync(cancellationToken);

        var fullName = existingToken.User.Profile?.FullName ?? string.Empty;
        var (accessToken, expiresAt) = _jwtTokenService.GenerateAccessToken(existingToken.User, fullName);

        return new AuthResponseDto
        {
            AccessToken = accessToken,
            RefreshToken = newRefreshTokenValue,
            ExpiresAt = expiresAt,
            User = MapUserSummary(existingToken.User, fullName)
        };
    }

    public async Task LogoutAsync(Guid userId, LogoutRequest request, CancellationToken cancellationToken = default)
    {
        var now = DateTimeOffset.UtcNow;

        if (!string.IsNullOrWhiteSpace(request.RefreshToken))
        {
            var tokenHash = RefreshTokenHasher.Hash(request.RefreshToken);
            var token = await _dbContext.RefreshTokens
                .FirstOrDefaultAsync(rt =>
                    rt.UserId == userId &&
                    (rt.TokenHash == tokenHash || (rt.TokenHash == null && rt.Token == request.RefreshToken)),
                    cancellationToken);

            if (token is not null && !token.IsRevoked)
            {
                token.IsRevoked = true;
                token.RevokedAt = now;
                token.TokenHash ??= token.Token is null ? null : RefreshTokenHasher.Hash(token.Token);
                token.Token = null;
                token.ReplacedByToken = null;
                await _dbContext.SaveChangesAsync(cancellationToken);
            }
            return;
        }

        var activeTokens = await _dbContext.RefreshTokens
            .Where(rt => rt.UserId == userId && !rt.IsRevoked)
            .ToListAsync(cancellationToken);

        foreach (var token in activeTokens)
        {
            token.IsRevoked = true;
            token.RevokedAt = now;
        }

        await _dbContext.SaveChangesAsync(cancellationToken);
    }

    public async Task<UserSummaryDto> GetCurrentUserAsync(Guid userId, CancellationToken cancellationToken = default)
    {
        var user = await _dbContext.Users
            .AsNoTracking()
            .Include(u => u.Profile)
            .FirstOrDefaultAsync(u => u.Id == userId, cancellationToken)
            ?? throw new NotFoundException("User not found.", "USER_NOT_FOUND");

        return MapUserSummary(user, user.Profile?.FullName ?? string.Empty);
    }

    private static UserSummaryDto MapUserSummary(ApplicationUser user, string fullName) => new()
    {
        Id = user.Id,
        Email = user.Email ?? string.Empty,
        FullName = fullName,
        CreatedAt = user.CreatedAt,
        LastLoginAt = user.LastLoginAt
    };

    private RefreshToken CreateRefreshToken(Guid userId, string tokenValue, DateTimeOffset now) => new()
    {
        UserId = userId,
        TokenHash = RefreshTokenHasher.Hash(tokenValue),
        CreatedAt = now,
        ExpiresAt = now.AddDays(_jwtOptions.RefreshTokenExpirationDays)
    };

    private async Task<RefreshToken?> FindRefreshTokenForUpdateAsync(
        string tokenValue,
        string tokenHash,
        CancellationToken cancellationToken)
    {
        if (!_dbContext.Database.IsRelational())
        {
            return await _dbContext.RefreshTokens
                .FirstOrDefaultAsync(rt =>
                    rt.TokenHash == tokenHash || (rt.TokenHash == null && rt.Token == tokenValue),
                    cancellationToken);
        }

        return await _dbContext.RefreshTokens
            .FromSqlInterpolated($"""
                SELECT *
                FROM app."RefreshTokens"
                WHERE "TokenHash" = {tokenHash}
                   OR ("TokenHash" IS NULL AND "Token" = {tokenValue})
                LIMIT 1
                FOR UPDATE
                """)
            .SingleOrDefaultAsync(cancellationToken);
    }
}
