namespace Atlas.Forum.Domain;

/// <summary>Odpowiedź w wątku. Tworzona i zmieniana tylko przez <see cref="ForumThread"/>.</summary>
public sealed class Post
{
    private Post()
    {
    }

    internal Post(Guid threadId, string content, Guid authorId, string authorName, DateTimeOffset createdAt)
    {
        Id = Guid.CreateVersion7();
        ThreadId = threadId;
        Content = content;
        AuthorId = authorId;
        AuthorName = authorName;
        CreatedAt = createdAt;
    }

    public Guid Id { get; private set; }

    public Guid ThreadId { get; private set; }

    public string Content { get; private set; } = string.Empty;

    public Guid AuthorId { get; private set; }

    public string AuthorName { get; private set; } = string.Empty;

    public DateTimeOffset CreatedAt { get; private set; }

    /// <summary>Kiedy treść była ostatnio edytowana; <c>null</c> gdy nigdy.</summary>
    public DateTimeOffset? EditedAt { get; private set; }

    internal void Edit(string content, DateTimeOffset now)
    {
        Content = content;
        EditedAt = now;
    }
}
