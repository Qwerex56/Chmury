namespace Atlas.Forum.Api.Tests;

public sealed record PostDto(Guid Id, string Content, Guid AuthorId, DateTimeOffset? EditedAt);
