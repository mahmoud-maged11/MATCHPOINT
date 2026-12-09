using Microsoft.Data.SqlClient;
using System.Text.RegularExpressions;

namespace MatchPoint.IntegrationTests;

internal static class SqlServerTestGuard
{
    internal const string Server = "mp-ws06p00-sqlserver";
    internal const string Prefix = "MatchPoint_WS06P00_Test_";

    internal static SqlConnectionStringBuilder? Validate(string? value)
    {
        if (value is null)
            return null;

        if (string.IsNullOrWhiteSpace(value))
            throw new InvalidOperationException("Empty SQL test configuration.");

        SqlConnectionStringBuilder builder;

        try
        {
            builder = new SqlConnectionStringBuilder(value);
        }
        catch (ArgumentException)
        {
            throw new InvalidOperationException("Invalid SQL test configuration.");
        }

        if (!string.Equals(
                builder.DataSource,
                Server + ",1433",
                StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Unauthorized SQL test server.");

        if (!Regex.IsMatch(
                builder.InitialCatalog,
                @"\AMatchPoint_WS06P00_Test_[a-f0-9]{32}\z",
                RegexOptions.CultureInvariant))
            throw new InvalidOperationException("Unauthorized SQL test catalog.");

        if (builder.IntegratedSecurity ||
            !string.IsNullOrEmpty(builder.AttachDBFilename) ||
            !string.IsNullOrEmpty(builder.FailoverPartner) ||
            builder.UserInstance ||
            string.IsNullOrWhiteSpace(builder.UserID) ||
            string.IsNullOrWhiteSpace(builder.Password))
            throw new InvalidOperationException("Unsupported SQL test configuration.");

        builder.Pooling = false;
        builder.ConnectTimeout = 10;
        builder.PersistSecurityInfo = false;

        return builder;
    }

    internal static string? Prepare(string? value)
    {
        var target = Validate(value);

        if (target is null)
            return null;

        try
        {
            var catalog = target.InitialCatalog;

            var master = new SqlConnectionStringBuilder(target.ConnectionString)
            {
                InitialCatalog = "master"
            };

            using var connection = new SqlConnection(master.ConnectionString);
            connection.Open();

            VerifyIdentity(connection, "master");

            using var check = connection.CreateCommand();

            check.CommandText = "SELECT DB_ID(@catalog)";
            check.Parameters.AddWithValue("@catalog", catalog);

            if (check.ExecuteScalar() is not DBNull)
                throw new InvalidOperationException("SQL test catalog already exists.");

            using var create = connection.CreateCommand();

            create.CommandText = $"CREATE DATABASE [{catalog}]";
            create.CommandTimeout = 60;
            create.ExecuteNonQuery();

            using var database = new SqlConnection(target.ConnectionString);
            database.Open();

            VerifyIdentity(database, catalog);

            return target.ConnectionString;
        }
        catch (SqlException)
        {
            throw new InvalidOperationException("Guarded SQL test provisioning failed.");
        }
    }

    private static void VerifyIdentity(SqlConnection connection, string catalog)
    {
        using var command = connection.CreateCommand();

        command.CommandText = """
            SELECT DB_NAME(),
                   CONVERT(nvarchar(128), SERVERPROPERTY('MachineName'))
            """;

        using var reader = command.ExecuteReader();

        if (!reader.Read() ||
            !string.Equals(reader.GetString(0), catalog, StringComparison.Ordinal) ||
            !string.Equals(reader.GetString(1), Server, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("SQL test identity verification failed.");
    }
}