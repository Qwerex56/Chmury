using Atlas.Kit.Domain;
using FluentResults;

namespace Atlas.Forum.Domain;

/// <summary>
/// Wątek forum. Pierwszy post to treść wątku; kolejne dodaje <see cref="AddPost"/>.
/// Autor może edytować i usuwać swoje wpisy, moderator każde.
/// </summary>
public sealed class ForumThread
{
    private readonly List<Post> _posts = [];

    private ForumThread()
    {
    }

    public Guid Id { get; private set; }

    public string Title { get; private set; } = string.Empty;

    public ForumCategory Category { get; private set; }

    public Guid AuthorId { get; private set; }

    public string AuthorName { get; private set; } = string.Empty;

    public DateTimeOffset CreatedAt { get; private set; }

    public DateTimeOffset LastActivityAt { get; private set; }

    /// <summary>Znalezisko z mapy, z którego powstał wątek (tylko kategoria Znaleziska).</summary>
    public Guid? FindingId { get; private set; }

    public IReadOnlyList<Post> Posts => _posts;

    public static ForumThread Start(
        string title,
        ForumCategory category,
        string content,
        Guid authorId,
        string authorName,
        DateTimeOffset now,
        Guid? findingId = null)
    {
        var thread = new ForumThread
        {
            Id = Guid.CreateVersion7(),
            Title = title.Trim(),
            Category = category,
            AuthorId = authorId,
            AuthorName = authorName,
            CreatedAt = now,
            LastActivityAt = now,
            FindingId = findingId,
        };
        thread._posts.Add(new Post(thread.Id, content.Trim(), authorId, authorName, now));
        return thread;
    }

    public bool CanBeManagedBy(Guid userId, bool isModerator) => isModerator || AuthorId == userId;

    public Result<Post> AddPost(string content, Guid authorId, string authorName, DateTimeOffset now)
    {
        if (string.IsNullOrWhiteSpace(content))
        {
            return ForumErrors.EmptyPost;
        }

        var post = new Post(Id, content.Trim(), authorId, authorName, now);
        _posts.Add(post);
        LastActivityAt = now;
        return post;
    }

    public Result EditPost(Guid postId, string content, Guid userId, bool isModerator, DateTimeOffset now)
    {
        var post = _posts.FirstOrDefault(p => p.Id == postId);
        if (post is null)
        {
            return ForumErrors.PostNotFound;
        }

        if (!isModerator && post.AuthorId != userId)
        {
            return ForumErrors.NotAuthor;
        }

        if (string.IsNullOrWhiteSpace(content))
        {
            return ForumErrors.EmptyPost;
        }

        post.Edit(content.Trim(), now);
        return Result.Ok();
    }

    public Result RemovePost(Guid postId, Guid userId, bool isModerator)
    {
        var post = _posts.FirstOrDefault(p => p.Id == postId);
        if (post is null)
        {
            return ForumErrors.PostNotFound;
        }

        if (!isModerator && post.AuthorId != userId)
        {
            return ForumErrors.NotAuthor;
        }

        if (_posts.MinBy(p => p.CreatedAt) == post)
        {
            return ForumErrors.CannotRemoveOpeningPost;
        }

        _posts.Remove(post);
        return Result.Ok();
    }

    /// <summary>Znalezisko zniknęło z mapy: wątek zostaje, ale traci powiązanie i dostaje adnotację.</summary>
    public void DetachFinding(DateTimeOffset now)
    {
        if (FindingId is null)
        {
            return;
        }

        FindingId = null;
        _posts.Add(new Post(Id, "Znalezisko zostało usunięte z mapy przez autora.", Guid.Empty, "Atlas", now));
        LastActivityAt = now;
    }
}
