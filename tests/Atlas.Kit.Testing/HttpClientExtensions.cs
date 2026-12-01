using System.Net.Http.Headers;

namespace Atlas.Kit.Testing;

public static class HttpClientExtensions
{
    public static HttpClient As(this HttpClient client, Guid userId, string userName, bool moderator = false)
    {
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", TestJwt.For(userId, userName, moderator));
        return client;
    }
}
