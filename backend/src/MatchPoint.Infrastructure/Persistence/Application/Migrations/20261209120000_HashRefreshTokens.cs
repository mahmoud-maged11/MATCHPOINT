using MatchPoint.Infrastructure.Persistence.Application;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace MatchPoint.Infrastructure.Persistence.Application.Migrations;

[DbContext(typeof(ApplicationDbContext))]
[Migration("20261209120000_HashRefreshTokens")]
public sealed class HashRefreshTokens : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropIndex(
            name: "IX_RefreshTokens_Token",
            table: "RefreshTokens");

        // Revoke and clear legacy bearer tokens in the same transaction as the schema
        // change. Users authenticate again to obtain tokens stored as SHA-256 digests.
        migrationBuilder.Sql("""
            UPDATE [RefreshTokens]
            SET [IsRevoked] = 1,
                [RevokedAt] = COALESCE([RevokedAt], SYSUTCDATETIME())
            WHERE [Token] IS NOT NULL;
            """);

        migrationBuilder.AlterColumn<string>(
            name: "Token", table: "RefreshTokens", type: "nvarchar(512)", maxLength: 512,
            nullable: true, oldClrType: typeof(string), oldType: "nvarchar(512)", oldMaxLength: 512);
        migrationBuilder.Sql("UPDATE [RefreshTokens] SET [Token] = NULL WHERE [Token] IS NOT NULL;");
        migrationBuilder.DropColumn("ReplacedByToken", "RefreshTokens");
        migrationBuilder.AddColumn<string>(
            name: "TokenHash", table: "RefreshTokens", type: "nvarchar(64)", maxLength: 64, nullable: true);
        migrationBuilder.CreateIndex(
            name: "IX_RefreshTokens_TokenHash", table: "RefreshTokens", column: "TokenHash",
            unique: true, filter: "[TokenHash] IS NOT NULL");
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql("""
            IF EXISTS (SELECT 1 FROM [RefreshTokens] WHERE [TokenHash] IS NOT NULL)
                THROW 51000, 'Cannot downgrade hashed refresh-token records.', 1;
            """);
        migrationBuilder.DropIndex("IX_RefreshTokens_TokenHash", "RefreshTokens");
        migrationBuilder.DropColumn("TokenHash", "RefreshTokens");
        migrationBuilder.AddColumn<string>(
            name: "ReplacedByToken", table: "RefreshTokens", type: "nvarchar(512)", maxLength: 512, nullable: true);
        migrationBuilder.AlterColumn<string>(
            name: "Token", table: "RefreshTokens", type: "nvarchar(512)", maxLength: 512,
            nullable: false, defaultValue: "", oldClrType: typeof(string), oldType: "nvarchar(512)",
            oldMaxLength: 512, oldNullable: true);
        throw new NotSupportedException(
            "Refresh-token hashes cannot be reversed; downgrade would not restore prior authentication state.");
    }
}
