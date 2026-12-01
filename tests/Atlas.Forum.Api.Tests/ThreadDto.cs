namespace Atlas.Forum.Api.Tests;

public sealed record ThreadDto(Guid Id, string Title, Guid AuthorId, Guid? FindingId, IReadOnlyList<PostDto> Posts);
