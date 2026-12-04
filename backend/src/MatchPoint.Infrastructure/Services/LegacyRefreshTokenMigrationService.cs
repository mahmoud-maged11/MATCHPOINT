using MatchPoint.Infrastructure.Authentication;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace MatchPoint.Infrastructure.Services;

/// <summary>
/// Converts the pre-hash refresh-token columns once at application startup.
/// It is intentionally idempotent and clears plaintext after hashing. The
/// nullable legacy columns are removed by a later cleanup migration after the
/// deployment has confirmed that no legacy rows remain.
/// </summary>
public sealed class LegacyRefreshTokenMigrationService : IHostedService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<LegacyRefreshTokenMigrationService> _logger;

    public LegacyRefreshTokenMigrationService(
        IServiceScopeFactory scopeFactory,
        ILogger<LegacyRefreshTokenMigrationService> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var legacyTokens = await db.RefreshTokens
            .Where(token => token.Token != null || token.ReplacedByToken != null)
            .ToListAsync(cancellationToken);

        if (legacyTokens.Count == 0)
            return;

        foreach (var token in legacyTokens)
        {
            if (string.IsNullOrWhiteSpace(token.TokenHash) && !string.IsNullOrWhiteSpace(token.Token))
                token.TokenHash = RefreshTokenHasher.Hash(token.Token);

            if (string.IsNullOrWhiteSpace(token.ReplacedByTokenHash) && !string.IsNullOrWhiteSpace(token.ReplacedByToken))
                token.ReplacedByTokenHash = RefreshTokenHasher.Hash(token.ReplacedByToken);

            token.Token = null;
            token.ReplacedByToken = null;
        }

        await db.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Migrated {Count} legacy refresh-token records to hashed storage.", legacyTokens.Count);
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
