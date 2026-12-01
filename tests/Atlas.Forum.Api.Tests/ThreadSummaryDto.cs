namespace Atlas.Forum.Api.Tests;

public sealed record ThreadSummaryDto(Guid Id, string Title, string Category, int PostCount);
