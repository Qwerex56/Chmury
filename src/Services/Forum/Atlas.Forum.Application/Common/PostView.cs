namespace Atlas.Forum.Application.Common;

public sealed record PostView(
    Guid Id,
    string Content,
    Guid AuthorId,
    string AuthorName,
    DateTimeOffset CreatedAt,
    DateTimeOffset? EditedAt);
