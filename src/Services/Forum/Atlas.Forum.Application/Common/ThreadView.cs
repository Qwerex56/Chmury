namespace Atlas.Forum.Application.Common;

public sealed record ThreadView(
    Guid Id,
    string Title,
    string Category,
    Guid AuthorId,
    string AuthorName,
    Guid? FindingId,
    DateTimeOffset CreatedAt,
    IReadOnlyList<PostView> Posts);
