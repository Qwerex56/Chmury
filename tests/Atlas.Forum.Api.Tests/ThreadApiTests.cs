using System.Net;
using System.Net.Http.Json;
using Atlas.Contracts.Map;
using Atlas.Contracts.Users;
using Atlas.Kit.Testing;
using MassTransit.Testing;
using Microsoft.Extensions.DependencyInjection;

namespace Atlas.Forum.Api.Tests;

public sealed class ThreadApiTests(PostgisContainer postgres) : IAsyncLifetime
{
    private readonly ForumApiFactory _factory = new(postgres);
    private readonly Guid _author = Guid.NewGuid();

    private static CancellationToken Ct => TestContext.Current.CancellationToken;

    public ValueTask InitializeAsync() => ValueTask.CompletedTask;

    public ValueTask DisposeAsync() => _factory.DisposeAsync();

    [Fact]
    public async Task Seeded_threads_include_posts_of_demo_account()
    {
        var threads = await _factory.CreateClient().As(DemoAccount.Id, DemoAccount.UserName)
            .GetFromJsonAsync<List<ThreadSummaryDto>>("/threads?mine=true", Ct);

        Assert.Contains(threads!, t => t.Title.Contains("Sos kurkowy"));
    }

    [Fact]
    public async Task Author_creates_replies_and_edits_but_stranger_cannot()
    {
        var author = _factory.CreateClient().As(_author, "Kurka");
        var stranger = _factory.CreateClient().As(Guid.NewGuid(), "Obcy");

        var id = await CreateThreadAsync(author, "Kurki w Kampinosie");
        var reply = await author.PostAsJsonAsync($"/threads/{id}/posts", new { content = "Odpowiedź" }, Ct);
        var postId = (await reply.Content.ReadFromJsonAsync<IdDto>(Ct))!.Id;

        var strangerEdit = await stranger.PutAsJsonAsync($"/threads/{id}/posts/{postId}", new { content = "hack" }, Ct);
        var authorEdit = await author.PutAsJsonAsync($"/threads/{id}/posts/{postId}", new { content = "Poprawione" }, Ct);
        var thread = await author.GetFromJsonAsync<ThreadDto>($"/threads/{id}", Ct);

        Assert.Equal(HttpStatusCode.Forbidden, strangerEdit.StatusCode);
        Assert.Equal(HttpStatusCode.NoContent, authorEdit.StatusCode);
        Assert.Equal("Poprawione", thread!.Posts[1].Content);
        Assert.NotNull(thread.Posts[1].EditedAt);
    }

    [Fact]
    public async Task Opening_post_cannot_be_removed_but_moderator_can_delete_thread()
    {
        var author = _factory.CreateClient().As(_author, "Kurka");
        var moderator = _factory.CreateClient().As(Guid.NewGuid(), "Moderator", moderator: true);
        var id = await CreateThreadAsync(author, "Do usunięcia");
        var thread = await author.GetFromJsonAsync<ThreadDto>($"/threads/{id}", Ct);

        var removeOpening = await author.DeleteAsync($"/threads/{id}/posts/{thread!.Posts[0].Id}", Ct);
        var strangerDelete = await _factory.CreateClient().As(Guid.NewGuid(), "Obcy").DeleteAsync($"/threads/{id}", Ct);
        var moderatorDelete = await moderator.DeleteAsync($"/threads/{id}", Ct);
        var afterDelete = await author.GetAsync($"/threads/{id}", Ct);

        Assert.Equal(HttpStatusCode.BadRequest, removeOpening.StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, strangerDelete.StatusCode);
        Assert.Equal(HttpStatusCode.NoContent, moderatorDelete.StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, afterDelete.StatusCode);
    }

    [Fact]
    public async Task Search_finds_threads_by_post_content()
    {
        var author = _factory.CreateClient().As(_author, "Kurka");
        var phrase = $"rydze{Guid.NewGuid():N}"[..14];
        await CreateThreadAsync(author, "Gdzie szukać?", $"Szukam miejsc na {phrase} koło Lublina.");

        var found = await author.GetFromJsonAsync<List<ThreadSummaryDto>>($"/threads?q={phrase.ToUpperInvariant()}", Ct);

        Assert.Single(found!);
    }

    [Fact]
    public async Task Creating_thread_requires_login()
    {
        var response = await _factory.CreateClient().PostAsJsonAsync(
            "/threads", new { title = "Bez logowania", category = "Dyskusje", content = "x" }, Ct);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Finding_events_create_and_then_detach_a_thread()
    {
        var harness = _factory.Services.GetRequiredService<ITestHarness>();
        var client = _factory.CreateClient();
        var findingId = Guid.NewGuid();

        await harness.Bus.Publish(
            new FindingReported(findingId, "Borowik szlachetny", 52.3, 20.5, "pod świerkiem", _author, "Kurka", DateTimeOffset.UtcNow), Ct);
        Assert.True(await harness.Consumed.Any<FindingReported>(m => m.Context.Message.FindingId == findingId, Ct));
        var created = await client.GetFromJsonAsync<IdDto>($"/threads/by-finding/{findingId}", Ct);

        await harness.Bus.Publish(new FindingRemoved(findingId, DateTimeOffset.UtcNow), Ct);
        Assert.True(await harness.Consumed.Any<FindingRemoved>(m => m.Context.Message.FindingId == findingId, Ct));
        var thread = await client.GetFromJsonAsync<ThreadDto>($"/threads/{created!.Id}", Ct);

        Assert.Null(thread!.FindingId);
        Assert.Equal(2, thread.Posts.Count);
    }

    private static async Task<Guid> CreateThreadAsync(HttpClient client, string title, string content = "Treść wątku")
    {
        var response = await client.PostAsJsonAsync("/threads", new { title, category = "Dyskusje", content }, Ct);
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        return (await response.Content.ReadFromJsonAsync<IdDto>(Ct))!.Id;
    }
}
