namespace MatchPoint.Application.Common;

public class ApiResponse<T>
{
    public bool Success { get; init; }
    public T? Data { get; init; }
    public ApiError? Error { get; init; }
    public ApiMeta Meta { get; init; } = new();

    public static ApiResponse<T> Ok(T data) => new()
    {
        Success = true,
        Data = data,
        Error = null
    };

    public static ApiResponse<T> Fail(string code, string message, object? details = null) => new()
    {
        Success = false,
        Data = default,
        Error = new ApiError(code, message, details)
    };
}

public record ApiError(string Code, string Message, object? Details = null);

public class ApiMeta
{
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;
}

public class PagedResult<T>
{
    public IReadOnlyList<T> Items { get; init; } = Array.Empty<T>();
    public long Total { get; init; }
    public int Page { get; init; }
    public int PageSize { get; init; }
    public bool HasNextPage => (long)Page * PageSize < Total;
}
