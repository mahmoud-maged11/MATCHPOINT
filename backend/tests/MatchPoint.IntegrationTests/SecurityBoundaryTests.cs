using System.Collections.Concurrent;
using System.Text;
using MatchPoint.Api.Middleware;
using MatchPoint.Domain.Exceptions;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace MatchPoint.IntegrationTests;

public sealed class SecurityBoundaryTests
{
    [Fact]
    public async Task Exception_middleware_does_not_return_or_log_exception_secret()
    {
        const string secret = "synthetic-secret-value-8f2d";
        var provider = new CapturingLoggerProvider();
        using var loggerFactory = LoggerFactory.Create(builder => builder.AddProvider(provider));
        var context = new DefaultHttpContext
        {
            Response = { Body = new MemoryStream() }
        };
        context.Request.Method = "GET";
        context.Request.Path = "/api/v1/private-resource";

        var middleware = new ExceptionHandlingMiddleware(
            _ => throw new InvalidOperationException(secret),
            loggerFactory.CreateLogger<ExceptionHandlingMiddleware>());

        await middleware.InvokeAsync(context);

        context.Response.Body.Position = 0;
        using var reader = new StreamReader(context.Response.Body, Encoding.UTF8);
        var responseBody = await reader.ReadToEndAsync();

        Assert.Equal(StatusCodes.Status500InternalServerError, context.Response.StatusCode);
        Assert.DoesNotContain(secret, responseBody, StringComparison.Ordinal);
        Assert.DoesNotContain(secret, provider.Messages, StringComparison.Ordinal);
        Assert.Matches("^[0-9a-f]{32}$", context.Response.Headers["X-Correlation-ID"].ToString());
    }

    [Fact]
    public async Task Exception_middleware_fails_closed_for_unallowlisted_error_codes()
    {
        const string secret = "synthetic-error-code-secret-41c";
        var provider = new CapturingLoggerProvider();
        using var loggerFactory = LoggerFactory.Create(builder => builder.AddProvider(provider));
        var context = new DefaultHttpContext
        {
            Response = { Body = new MemoryStream() }
        };

        var middleware = new ExceptionHandlingMiddleware(
            _ => throw new ConflictException(secret, secret),
            loggerFactory.CreateLogger<ExceptionHandlingMiddleware>());

        await middleware.InvokeAsync(context);

        context.Response.Body.Position = 0;
        using var reader = new StreamReader(context.Response.Body, Encoding.UTF8);
        var responseBody = await reader.ReadToEndAsync();

        Assert.Equal(StatusCodes.Status409Conflict, context.Response.StatusCode);
        Assert.DoesNotContain(secret, responseBody, StringComparison.Ordinal);
        Assert.DoesNotContain(secret, provider.Messages, StringComparison.Ordinal);
        Assert.Contains("APPLICATION_ERROR", responseBody, StringComparison.Ordinal);
    }

    private sealed class CapturingLoggerProvider : ILoggerProvider
    {
        private readonly ConcurrentQueue<string> _messages = new();

        public string Messages => string.Join("\n", _messages);

        public ILogger CreateLogger(string categoryName) => new CapturingLogger(_messages);

        public void Dispose() { }
    }

    private sealed class CapturingLogger(ConcurrentQueue<string> messages) : ILogger
    {
        public IDisposable BeginScope<TState>(TState state) where TState : notnull => NullScope.Instance;

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(
            LogLevel logLevel,
            EventId eventId,
            TState state,
            Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            messages.Enqueue(formatter(state, exception));
        }

        private sealed class NullScope : IDisposable
        {
            public static readonly NullScope Instance = new();
            public void Dispose() { }
        }
    }
}
