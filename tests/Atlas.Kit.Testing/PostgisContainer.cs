using Testcontainers.PostgreSql;
using Xunit;

namespace Atlas.Kit.Testing;

/// <summary>
/// Jeden kontener PostgreSQL + PostGIS na assembly testów (<c>[assembly: AssemblyFixture(typeof(PostgisContainer))]</c>).
/// Ten sam obraz co w docker-compose.
/// </summary>
public sealed class PostgisContainer : IAsyncLifetime
{
    private readonly PostgreSqlContainer _container = new PostgreSqlBuilder("postgis/postgis:17-3.5")
        .WithDatabase("atlas_test")
        .WithUsername("atlas")
        .WithPassword("atlas")
        .Build();

    public string ConnectionString => _container.GetConnectionString();

    public ValueTask InitializeAsync() => new(_container.StartAsync());

    public ValueTask DisposeAsync() => _container.DisposeAsync();
}
