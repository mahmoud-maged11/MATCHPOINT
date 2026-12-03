using System.Text.Json;
using MatchPoint.Application.Common;
using MatchPoint.Domain.Exceptions;

namespace MatchPoint.Api.Middleware;

public sealed class ExceptionHandlingMiddleware
{
    private static readonly HashSet<string> PublicErrorCodes =
    [
        "VALIDATION_ERROR", "EMAIL_ALREADY_EXISTS", "INVALID_CREDENTIALS", "ACCOUNT_LOCKED",
        "INVALID_REFRESH_TOKEN", "TOKEN_REVOKED", "TOKEN_EXPIRED", "ACCOUNT_INACTIVE",
        "USER_NOT_FOUND", "OPPORTUNITY_NOT_FOUND", "SKILL_ALREADY_EXISTS", "SKILL_NOT_FOUND",
        "TAXONOMY_UNAVAILABLE", "REQUEST_CANCELED", "UNAUTHORIZED", "FORBIDDEN", "NOT_FOUND",
        "BAD_REQUEST", "CONFLICT", "SERVICE_UNAVAILABLE", "RATE_LIMITED", "INTERNAL_SERVER_ERROR"
    ];

    private readonly RequestDelegate _next;
    private readonly ILogger<ExceptionHandlingMiddleware> _logger;

    public ExceptionHandlingMiddleware(RequestDelegate next, ILogger<ExceptionHandlingMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    public async Task InvokeAsync(HttpContext context)
    {
        try
        {
            await _next(context);
        }
        catch (Exception exception)
        {
            await HandleExceptionAsync(context, exception);
        }
    }

    private async Task HandleExceptionAsync(HttpContext context, Exception exception)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var (statusCode, errorCode, details) = MapException(exception);
        var category = GetDiagnosticCategory(exception);
        var endpoint = SafeMetadata(context.GetEndpoint()?.DisplayName, "unknown_endpoint");

        if (!context.Response.HasStarted)
        {
            context.Response.Headers["X-Correlation-ID"] = correlationId;
            context.Response.StatusCode = statusCode;
            context.Response.ContentType = "application/json";
        }

        var logMessage = statusCode >= 500
            ? "Unhandled server exception. CorrelationId={CorrelationId} ErrorCode={ErrorCode} Category={Category} Method={Method} Endpoint={Endpoint}"
            : "Handled application error. CorrelationId={CorrelationId} ErrorCode={ErrorCode} Category={Category} Method={Method} Endpoint={Endpoint}";
        if (statusCode >= 500)
        {
            _logger.LogError(logMessage, correlationId, errorCode, category, SafeHttpMethod(context.Request.Method), endpoint);
        }
        else
        {
            _logger.LogWarning(logMessage, correlationId, errorCode, category, SafeHttpMethod(context.Request.Method), endpoint);
        }

        var response = ApiResponse<object>.Fail(errorCode, PublicMessage(errorCode, statusCode), details);
        var json = JsonSerializer.Serialize(response, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
        });

        if (!context.Response.HasStarted)
            await context.Response.WriteAsync(json);
    }

    private static (int StatusCode, string ErrorCode, object? Details) MapException(Exception exception) => exception switch
    {
        ValidationException validation =>
            (validation.StatusCode, validation.ErrorCode, SafeValidationDetails(validation.Errors.Keys)),
        FluentValidation.ValidationException validation =>
            (StatusCodes.Status400BadRequest, "VALIDATION_ERROR", SafeValidationDetails(validation.Errors.Select(error => error.PropertyName))),
        AppException appException =>
            (appException.StatusCode, SafeErrorCode(appException.ErrorCode, appException.StatusCode), null),
        OperationCanceledException =>
            (499, "REQUEST_CANCELED", null),
        _ =>
            (StatusCodes.Status500InternalServerError, "INTERNAL_SERVER_ERROR", null)
    };

    private static object SafeValidationDetails(IEnumerable<string> propertyNames) =>
        propertyNames
            .Select(name => SafeMetadata(name, "request"))
            .Distinct(StringComparer.Ordinal)
            .ToDictionary(
                name => JsonNamingPolicy.SnakeCaseLower.ConvertName(name),
                _ => new[] { "Invalid value." });

    private static string SafeErrorCode(string? errorCode, int statusCode) =>
        errorCode is not null && PublicErrorCodes.Contains(errorCode)
            ? errorCode
            : statusCode >= 500 ? "INTERNAL_SERVER_ERROR" : "APPLICATION_ERROR";

    private static string SafeHttpMethod(string? method) => method switch
    {
        "GET" or "POST" or "PUT" or "PATCH" or "DELETE" or "HEAD" or "OPTIONS" => method,
        _ => "UNKNOWN"
    };

    private static string SafeMetadata(string? value, string fallback) =>
        !string.IsNullOrWhiteSpace(value)
        && value.Length <= 128
        && value.All(character => char.IsLetterOrDigit(character) || character is '_' or '.' or '-' or '/' or '{' or '}')
            ? value
            : fallback;

    private static string PublicMessage(string errorCode, int statusCode) => errorCode switch
    {
        "VALIDATION_ERROR" => "One or more validation errors occurred.",
        "EMAIL_ALREADY_EXISTS" => "An account with this email already exists.",
        "INVALID_CREDENTIALS" => "Invalid email or password.",
        "ACCOUNT_LOCKED" => "Account is temporarily locked due to too many failed login attempts.",
        "INVALID_REFRESH_TOKEN" => "Invalid refresh token.",
        "TOKEN_REVOKED" => "Refresh token has been revoked.",
        "TOKEN_EXPIRED" => "Refresh token has expired.",
        "ACCOUNT_INACTIVE" => "User account is inactive.",
        "USER_NOT_FOUND" => "User not found.",
        "OPPORTUNITY_NOT_FOUND" => "Opportunity was not found.",
        "SKILL_ALREADY_EXISTS" => "This skill is already in your profile.",
        "SKILL_NOT_FOUND" => "Skill was not found in your profile.",
        "TAXONOMY_UNAVAILABLE" => "Skill taxonomy is temporarily unavailable.",
        "REQUEST_CANCELED" => "The request was canceled.",
        _ when statusCode >= 500 => "An unexpected error occurred.",
        _ when statusCode == 401 => "Authentication is required.",
        _ when statusCode == 403 => "You do not have permission to perform this action.",
        _ when statusCode == 404 => "The requested resource was not found.",
        _ when statusCode == 409 => "The request conflicts with existing data.",
        _ => "The request could not be processed."
    };

    private static string GetDiagnosticCategory(Exception exception) => exception switch
    {
        OperationCanceledException => "cancellation",
        FluentValidation.ValidationException or ValidationException => "validation",
        AppException => "application",
        TimeoutException => "timeout",
        _ => "unexpected"
    };
}
