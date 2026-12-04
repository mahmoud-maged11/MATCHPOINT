using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using MatchPoint.Domain.Exceptions;

namespace MatchPoint.Api.Extensions;

public static class ClaimsPrincipalExtensions
{
    public static Guid GetRequiredUserId(this ClaimsPrincipal user)
    {
        var rawId = user.FindFirstValue(ClaimTypes.NameIdentifier)
            ?? user.FindFirstValue(JwtRegisteredClaimNames.Sub);

        if (!Guid.TryParse(rawId, out var userId))
        {
            throw new UnauthorizedException("Invalid or missing user identity claim.", "INVALID_TOKEN");
        }

        return userId;
    }
}
