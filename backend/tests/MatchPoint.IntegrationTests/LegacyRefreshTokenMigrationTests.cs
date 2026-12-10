using MatchPoint.Domain.Entities;
using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace MatchPoint.IntegrationTests;

public class LegacyRefreshTokenMigrationTests
{
    [Fact]
    public async Task Migration_RevokesAndClearsLegacyTokens_WhilePreservingUserData()
    {
        var connection = SqlServerTestGuard.Prepare(
            Environment.GetEnvironmentVariable("MATCHPOINT_TEST_SQLSERVER"));
        Assert.NotNull(connection);

        var options = new DbContextOptionsBuilder<ApplicationDbContext>()
            .UseSqlServer(connection, sql => sql.MigrationsAssembly(typeof(ApplicationDbContext).Assembly.FullName))
            .Options;
        await using var db = new ApplicationDbContext(options);
        var migrator = db.GetService<IMigrator>();
        await migrator.MigrateAsync("20261129053656_InitialCreate");

        var userId = Guid.NewGuid();
        var user = new ApplicationUser
        {
            Id = userId,
            UserName = "legacy-user@matchpoint.dev",
            NormalizedUserName = "LEGACY-USER@MATCHPOINT.DEV",
            Email = "legacy-user@matchpoint.dev",
            NormalizedEmail = "LEGACY-USER@MATCHPOINT.DEV",
            SecurityStamp = Guid.NewGuid().ToString(),
            ConcurrencyStamp = Guid.NewGuid().ToString(),
            CreatedAt = DateTimeOffset.UtcNow,
            IsActive = true
        };
        db.Users.Add(user);
        db.UserProfiles.Add(new UserProfile { UserId = userId, FullName = "Legacy Profile" });
        db.UserPreferences.Add(new UserPreference { UserId = userId });
        db.SavedOpportunities.Add(new SavedOpportunity
        {
            UserId = userId,
            OpportunityId = Guid.NewGuid(),
            PrimarySourceListingId = Guid.NewGuid(),
            Notes = "preserved fixture"
        });
        var legacyRowId = Guid.NewGuid();
        await db.SaveChangesAsync();

        // Seed the pre-migration schema directly: the current EF model includes
        // TokenHash, which does not exist until the migration under test is applied.
        await using (var legacyConnection = new SqlConnection(connection))
        {
            await legacyConnection.OpenAsync();
            await using var command = legacyConnection.CreateCommand();
            command.CommandText = """
                INSERT INTO [RefreshTokens]
                    ([Id], [UserId], [Token], [ExpiresAt], [CreatedAt], [RevokedAt], [ReplacedByToken], [IsRevoked])
                VALUES
                    (@id, @userId, @token, @expiresAt, @createdAt, NULL, NULL, 0);
                """;
            command.Parameters.AddWithValue("@id", legacyRowId);
            command.Parameters.AddWithValue("@userId", userId);
            command.Parameters.AddWithValue("@token", "legacy-plaintext-fixture");
            command.Parameters.AddWithValue("@expiresAt", DateTimeOffset.UtcNow.AddDays(5));
            command.Parameters.AddWithValue("@createdAt", DateTimeOffset.UtcNow);
            await command.ExecuteNonQueryAsync();
        }

        await migrator.MigrateAsync();
        db.ChangeTracker.Clear();

        Assert.Equal(1, await db.Users.CountAsync(x => x.Id == userId));
        Assert.Equal(1, await db.UserProfiles.CountAsync(x => x.UserId == userId));
        Assert.Equal(1, await db.UserPreferences.CountAsync(x => x.UserId == userId));
        Assert.Equal(1, await db.SavedOpportunities.CountAsync(x => x.UserId == userId));
        var migrated = await db.RefreshTokens.SingleAsync(x => x.Id == legacyRowId);
        Assert.Null(migrated.Token);
        Assert.Null(migrated.TokenHash);
        Assert.True(migrated.IsRevoked);
        Assert.NotNull(migrated.RevokedAt);
        Assert.Equal(0, await db.RefreshTokens.CountAsync(x => x.Token != null));
    }
}
