using Microsoft.Data.SqlClient;

namespace MatchPoint.IntegrationTests;

public class SqlServerTestGuardTests
{
    private static string ValidCatalog =>
        SqlServerTestGuard.Prefix + Guid.NewGuid().ToString("N");

    private static SqlConnectionStringBuilder ValidConfiguration() => new()
    {
        DataSource = SqlServerTestGuard.Server + ",1433",
        InitialCatalog = ValidCatalog,
        UserID = "test_user",
        Password = "SyntheticTestOnly!123",
        TrustServerCertificate = true
    };

    [Fact]
    public void MissingConfiguration_SelectsInMemory()
    {
        Assert.Null(SqlServerTestGuard.Validate(null));
    }

    [Theory]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("invalid connection string")]
    [InlineData("Context Connection=true")]
    public void InvalidConfiguration_IsRejected(string value)
    {
        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(value));
    }

    [Theory]
    [InlineData("localhost,1433")]
    [InlineData("sql_server_container,1433")]
    [InlineData("remote-server,1433")]
    [InlineData("mp-ws06p00-sqlserver,1434")]
    public void UnauthorizedServer_IsRejected(string server)
    {
        var builder = ValidConfiguration();
        builder.DataSource = server;

        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(builder.ConnectionString));
    }

    [Theory]
    [InlineData("")]
    [InlineData("master")]
    [InlineData("model")]
    [InlineData("msdb")]
    [InlineData("tempdb")]
    [InlineData("MatchPointApp")]
    [InlineData("matchpoint_warehouse")]
    [InlineData("MatchPoint_WS06P00_Test_invalid")]
    public void UnauthorizedCatalog_IsRejected(string catalog)
    {
        var builder = ValidConfiguration();
        builder.InitialCatalog = catalog;

        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(builder.ConnectionString));
    }

    [Fact]
    public void IntegratedSecurity_IsRejected()
    {
        var builder = ValidConfiguration();
        builder.IntegratedSecurity = true;

        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(builder.ConnectionString));
    }

    [Fact]
    public void MissingPassword_IsRejected()
    {
        var builder = ValidConfiguration();
        builder.Password = "";

        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(builder.ConnectionString));
    }

    [Fact]
    public void AttachedDatabase_IsRejected()
    {
        var builder = ValidConfiguration();
        builder.AttachDBFilename = "/tmp/unauthorized.mdf";

        Assert.Throws<InvalidOperationException>(
            () => SqlServerTestGuard.Validate(builder.ConnectionString));
    }

    [Fact]
    public void ValidConfiguration_PreservesIsolatedTarget()
    {
        var builder = ValidConfiguration();
        var result = SqlServerTestGuard.Validate(builder.ConnectionString);

        Assert.NotNull(result);
        Assert.Equal(builder.DataSource, result.DataSource);
        Assert.Equal(builder.InitialCatalog, result.InitialCatalog);
        Assert.False(result.Pooling);
        Assert.False(result.PersistSecurityInfo);
        Assert.Equal(10, result.ConnectTimeout);
    }
}