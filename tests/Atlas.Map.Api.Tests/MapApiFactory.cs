using Atlas.Kit.Testing;

namespace Atlas.Map.Api.Tests;

public sealed class MapApiFactory(PostgisContainer postgres)
    : AtlasApiFactory<Program>("Map", postgres.ConnectionString);
