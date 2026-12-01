using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Microsoft.IdentityModel.Tokens;

namespace Atlas.Kit.Testing;

/// <summary>Tokeny JWT podpisane kluczem z appsettings serwisów, tak jak wydaje je serwis Użytkownicy.</summary>
public static class TestJwt
{
    public const string SigningKey = "dev-only-signing-key-change-me-0123456789abcdef";

    public static string For(Guid userId, string userName, bool moderator = false)
    {
        var credentials = new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(SigningKey)), SecurityAlgorithms.HmacSha256);
        var token = new JwtSecurityToken(
            issuer: "atlas-users",
            audience: "atlas",
            claims:
            [
                new Claim(JwtRegisteredClaimNames.Sub, userId.ToString()),
                new Claim(JwtRegisteredClaimNames.UniqueName, userName),
                new Claim(ClaimTypes.Role, moderator ? "Moderator" : "Member"),
            ],
            expires: DateTime.UtcNow.AddHours(1),
            signingCredentials: credentials);
        return new JwtSecurityTokenHandler().WriteToken(token);
    }
}
