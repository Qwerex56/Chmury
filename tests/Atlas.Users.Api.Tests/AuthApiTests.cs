using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using Atlas.Contracts.Users;
using Atlas.Kit.Testing;
using MassTransit.Testing;
using Microsoft.Extensions.DependencyInjection;

namespace Atlas.Users.Api.Tests;

public sealed class AuthApiTests(PostgisContainer postgres) : IAsyncLifetime
{
    private readonly UsersApiFactory _factory = new(postgres);

    public ValueTask InitializeAsync() => ValueTask.CompletedTask;

    public ValueTask DisposeAsync() => _factory.DisposeAsync();

    [Fact]
    public async Task Register_returns_token_and_publishes_UserRegistered()
    {
        var client = _factory.CreateClient();
        var email = $"{Guid.NewGuid():N}@atlas.pl";

        var response = await client.PostAsJsonAsync(
            "/auth/register", new { email, userName = $"u{Guid.NewGuid():N}"[..20], password = "Grzybek123!" }, TestContext.Current.CancellationToken);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var token = await response.Content.ReadFromJsonAsync<TokenDto>(TestContext.Current.CancellationToken);
        Assert.False(string.IsNullOrEmpty(token!.AccessToken));

        var harness = _factory.Services.GetRequiredService<ITestHarness>();
        Assert.True(await harness.Published.Any<UserRegistered>(m => m.Context.Message.Email == email, TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task Register_twice_with_same_email_is_conflict()
    {
        var client = _factory.CreateClient();
        var body = new { email = $"{Guid.NewGuid():N}@atlas.pl", userName = $"u{Guid.NewGuid():N}"[..20], password = "Grzybek123!" };

        await client.PostAsJsonAsync("/auth/register", body, TestContext.Current.CancellationToken);
        var second = await client.PostAsJsonAsync("/auth/register", body with { }, TestContext.Current.CancellationToken);

        Assert.Equal(HttpStatusCode.Conflict, second.StatusCode);
    }

    [Fact]
    public async Task Demo_account_logs_in_with_fixed_id_and_moderator_role()
    {
        var client = _factory.CreateClient();

        var response = await client.PostAsJsonAsync(
            "/auth/login", new { email = DemoAccount.Email, password = DemoAccount.Password }, TestContext.Current.CancellationToken);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var token = await response.Content.ReadFromJsonAsync<TokenDto>(TestContext.Current.CancellationToken);
        Assert.Equal(DemoAccount.Id, token!.User.Id);
        Assert.Equal("Moderator", token.User.Role);
    }

    [Fact]
    public async Task Wrong_password_is_unauthorized()
    {
        var response = await _factory.CreateClient().PostAsJsonAsync(
            "/auth/login", new { email = DemoAccount.Email, password = "zle-haslo" }, TestContext.Current.CancellationToken);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Me_and_change_password_work_with_issued_token()
    {
        var client = _factory.CreateClient();
        var email = $"{Guid.NewGuid():N}@atlas.pl";
        var register = await client.PostAsJsonAsync(
            "/auth/register", new { email, userName = $"u{Guid.NewGuid():N}"[..20], password = "Grzybek123!" }, TestContext.Current.CancellationToken);
        var token = await register.Content.ReadFromJsonAsync<TokenDto>(TestContext.Current.CancellationToken);
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token!.AccessToken);

        var me = await client.GetFromJsonAsync<UserDto>("/me", TestContext.Current.CancellationToken);
        var wrong = await client.PutAsJsonAsync(
            "/me/password", new { currentPassword = "zle", newPassword = "Nowe12345!" }, TestContext.Current.CancellationToken);
        var changed = await client.PutAsJsonAsync(
            "/me/password", new { currentPassword = "Grzybek123!", newPassword = "Nowe12345!" }, TestContext.Current.CancellationToken);
        var login = await client.PostAsJsonAsync("/auth/login", new { email, password = "Nowe12345!" }, TestContext.Current.CancellationToken);

        Assert.Equal(email, me!.Email);
        Assert.Equal(HttpStatusCode.BadRequest, wrong.StatusCode);
        Assert.Equal(HttpStatusCode.NoContent, changed.StatusCode);
        Assert.Equal(HttpStatusCode.OK, login.StatusCode);
    }

    [Fact]
    public async Task Me_without_token_is_unauthorized()
    {
        var response = await _factory.CreateClient().GetAsync("/me", TestContext.Current.CancellationToken);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }
}
