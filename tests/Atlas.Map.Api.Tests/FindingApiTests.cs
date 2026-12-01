using System.Net;
using System.Net.Http.Json;
using Atlas.Contracts.Map;
using Atlas.Kit.Testing;
using MassTransit.Testing;
using Microsoft.Extensions.DependencyInjection;

namespace Atlas.Map.Api.Tests;

public sealed class FindingApiTests(PostgisContainer postgres) : IAsyncLifetime
{
    private readonly MapApiFactory _factory = new(postgres);
    private readonly Guid _author = Guid.NewGuid();

    private static CancellationToken Ct => TestContext.Current.CancellationToken;

    public ValueTask InitializeAsync() => ValueTask.CompletedTask;

    public ValueTask DisposeAsync() => _factory.DisposeAsync();

    [Fact]
    public async Task Species_catalog_is_seeded_with_descriptions_and_history()
    {
        var species = await _factory.CreateClient().GetFromJsonAsync<List<SpeciesDto>>("/species", Ct);

        Assert.Equal(11, species!.Count);
        Assert.All(species, s => Assert.False(string.IsNullOrWhiteSpace(s.Description)));
        Assert.True(species.Sum(s => s.FindingCount) > 300);
    }

    [Fact]
    public async Task Reported_finding_is_published_readable_and_in_bounding_box()
    {
        var client = _factory.CreateClient().As(_author, "Kurka");

        var id = await ReportAsync(client, 50.123, 19.456);
        var finding = await client.GetFromJsonAsync<FindingDto>($"/findings/{id}", Ct);
        var inBox = await client.GetFromJsonAsync<List<FindingDto>>("/findings?south=50.1&west=19.4&north=50.2&east=19.5", Ct);
        var outside = await client.GetFromJsonAsync<List<FindingDto>>("/findings?south=51&west=19.4&north=51.1&east=19.5", Ct);
        var harness = _factory.Services.GetRequiredService<ITestHarness>();

        Assert.Equal(50.123, finding!.Latitude, 6);
        Assert.Equal(19.456, finding.Longitude, 6);
        Assert.Contains(inBox!, f => f.Id == id);
        Assert.DoesNotContain(outside!, f => f.Id == id);
        Assert.True(await harness.Published.Any<FindingReported>(m => m.Context.Message.FindingId == id, Ct));
    }

    [Fact]
    public async Task Mine_filter_returns_only_own_findings()
    {
        var client = _factory.CreateClient().As(_author, "Kurka");
        var id = await ReportAsync(client, 52.0, 21.0);

        var mine = await client.GetFromJsonAsync<List<FindingDto>>("/findings?mine=true", Ct);
        var anonymous = await _factory.CreateClient().GetAsync("/findings?mine=true", Ct);

        Assert.Equal([id], mine!.Select(f => f.Id));
        Assert.Equal(HttpStatusCode.Unauthorized, anonymous.StatusCode);
    }

    [Fact]
    public async Task Only_author_can_remove_and_removal_is_published()
    {
        var client = _factory.CreateClient().As(_author, "Kurka");
        var id = await ReportAsync(client, 49.5, 22.0);

        var stranger = await _factory.CreateClient().As(Guid.NewGuid(), "Obcy").DeleteAsync($"/findings/{id}", Ct);
        var author = await client.DeleteAsync($"/findings/{id}", Ct);
        var after = await client.GetAsync($"/findings/{id}", Ct);
        var harness = _factory.Services.GetRequiredService<ITestHarness>();

        Assert.Equal(HttpStatusCode.Forbidden, stranger.StatusCode);
        Assert.Equal(HttpStatusCode.NoContent, author.StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, after.StatusCode);
        Assert.True(await harness.Published.Any<FindingRemoved>(m => m.Context.Message.FindingId == id, Ct));
    }

    [Fact]
    public async Task Unknown_species_is_not_found()
    {
        var response = await _factory.CreateClient().As(_author, "Kurka").PostAsJsonAsync(
            "/findings", new { speciesId = "trufla-biala", latitude = 52.0, longitude = 20.0 }, Ct);

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    private static async Task<Guid> ReportAsync(HttpClient client, double latitude, double longitude)
    {
        var response = await client.PostAsJsonAsync(
            "/findings", new { speciesId = "kurka", latitude, longitude, note = "test" }, Ct);
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        return (await response.Content.ReadFromJsonAsync<IdDto>(Ct))!.Id;
    }
}
