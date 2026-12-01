using Atlas.Kit.Testing;

namespace Atlas.Users.Api.Tests;

public sealed class UsersApiFactory(PostgisContainer postgres)
    : AtlasApiFactory<Program>("Users", postgres.ConnectionString);
