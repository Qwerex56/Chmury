using Atlas.Forum.Infrastructure.Consumers;
using Atlas.Kit.Testing;

namespace Atlas.Forum.Api.Tests;

public sealed class ForumApiFactory(PostgisContainer postgres)
    : AtlasApiFactory<Program>("Forum", postgres.ConnectionString, bus =>
    {
        bus.AddConsumer<FindingReportedConsumer>();
        bus.AddConsumer<FindingRemovedConsumer>();
    });
