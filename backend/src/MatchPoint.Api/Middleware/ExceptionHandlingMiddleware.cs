using System.Text.Json;
using MatchPoint.Application.Common;
using MatchPoint.Domain.Exceptions;

namespace MatchPoint.Api.Middleware;

public class ExceptionHandlingMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<ExceptionHandlingMiddleware> _logger;
    private readonly IHostEnvironment _env;

    public ExceptionHandlingMiddleware(
        RequestDelegate next,
        ILogger<ExceptionHandlingMiddleware> logger,
        IHostEnvironment env)
    {
        _next = next;
        _logger = logger;
        _env = env;
    }

    public async Task InvokeAsync(HttpContext context)
    {
        try
        {
            await _next(context);
        }
        catch (Exception ex)
        {
            await HandleExceptionAsync(context, ex);
        }
    }

    private async Task HandleExceptionAsync(HttpContext context, Exception exception)
    {
        var (statusCode, errorCode, message, details) = exception switch
        {
            ValidationException vex => (
                vex.StatusCode,
                vex.ErrorCode,
                vex.Message,
                (object?)vex.Errors.ToDictionary(
                    pair => JsonNamingPolicy.SnakeCaseLower.ConvertName(pair.Key),
                    pair => pair.Value)),

            FluentValidation.ValidationException fvex => (
                StatusCodes.Status400BadRequest,
                "VALIDATION_ERROR",
                "One or more validation errors occurred.",
                (object?)fvex.Errors
                    .GroupBy(e => e.PropertyName)
                    .ToDictionary(
                        g => JsonNamingPolicy.SnakeCaseLower.ConvertName(g.Key),
                        g => g.Select(e => e.ErrorMessage).ToArray())),

            AppException appEx => (
                appEx.StatusCode,
                appEx.ErrorCode,
                appEx.Message,
                (object?)null),

            _ => (
                StatusCodes.Status500InternalServerError,
                "INTERNAL_SERVER_ERROR",
                _env.IsDevelopment() ? exception.Message : "An unexpected error occurred.",
                (object?)null)
        };

        if (statusCode >= 500)
        {
            _logger.LogError(exception, "Unhandled server exception for {Method} {Path}",
                context.Request.Method, context.Request.Path);
        }
        else
        {
            _logger.LogWarning("Handled application exception ({ErrorCode}): {Message}", errorCode, message);
        }

        context.Response.StatusCode = statusCode;
        context.Response.ContentType = "application/json";

        var response = ApiResponse<object>.Fail(errorCode, message, details);
        var json = JsonSerializer.Serialize(response, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
        });

        await context.Response.WriteAsync(json);
    }
}
