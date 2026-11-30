using System.Security.Cryptography;
using System.Text;

namespace MatchPoint.Infrastructure.Authentication;

/// <summary>
/// Hashes high-entropy refresh tokens before persistence. SHA-256 is sufficient here:
/// tokens are generated with 512 random bits, so unlike passwords they do not need
/// a deliberately slow password KDF. A keyed HMAC would add secret-management and
/// pepper-rotation complexity without improving resistance to guessing these tokens.
/// </summary>
public static class RefreshTokenHasher
{
    public static string Hash(string token)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(token);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(token))).ToLowerInvariant();
    }
}
