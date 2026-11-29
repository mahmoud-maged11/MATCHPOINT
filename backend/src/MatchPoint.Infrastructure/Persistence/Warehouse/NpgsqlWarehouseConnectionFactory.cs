using System.Data;
using MatchPoint.Application.Interfaces;
using Microsoft.Extensions.Configuration;
using Npgsql;

namespace MatchPoint.Infrastructure.Persistence.Warehouse;

public class NpgsqlWarehouseConnectionFactory : IWarehouseConnectionFactory
{
    private readonly string _connectionString;

    public NpgsqlWarehouseConnectionFactory(IConfiguration configuration)
    {
        _connectionString = configuration.GetConnectionString("WarehouseDatabase")
            ?? throw new InvalidOperationException("Connection string 'WarehouseDatabase' is not configured.");
    }

    public async Task<IDbConnection> CreateReadOnlyConnectionAsync(CancellationToken cancellationToken = default)
    {
        var connection = new NpgsqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        await using var cmd = new NpgsqlCommand("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;", connection);
        await cmd.ExecuteNonQueryAsync(cancellationToken);

        return connection;
    }
}
