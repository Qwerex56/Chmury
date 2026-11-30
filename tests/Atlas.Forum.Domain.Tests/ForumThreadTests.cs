using Atlas.Forum.Domain;

namespace Atlas.Forum.Domain.Tests;

public sealed class ForumThreadTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 10, 0, 0, TimeSpan.Zero);

    [Fact]
    public void Start_creates_first_post_with_thread_content()
    {
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", Guid.NewGuid(), "Kurka", Start);

        var post = Assert.Single(thread.Posts);
        Assert.Equal("Są już kurki?", post.Content);
        Assert.Equal(thread.Id, post.ThreadId);
    }

    [Fact]
    public void AddPost_moves_last_activity()
    {
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", Guid.NewGuid(), "Kurka", Start);

        var result = thread.AddPost("Tak, w Kampinosie!", Guid.NewGuid(), "Borowik", Start.AddHours(2));

        Assert.True(result.IsSuccess);
        Assert.Equal(2, thread.Posts.Count);
        Assert.Equal(Start.AddHours(2), thread.LastActivityAt);
    }

    [Fact]
    public void AddPost_rejects_empty_content()
    {
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", Guid.NewGuid(), "Kurka", Start);

        var result = thread.AddPost("   ", Guid.NewGuid(), "Borowik", Start);

        Assert.True(result.IsFailed);
        Assert.Single(thread.Posts);
    }

    [Fact]
    public void EditPost_by_author_changes_content_and_marks_edit()
    {
        var author = Guid.NewGuid();
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", author, "Kurka", Start);
        var post = thread.Posts[0];

        var result = thread.EditPost(post.Id, "Są już kurki w Kampinosie?", author, isModerator: false, Start.AddHours(1));

        Assert.True(result.IsSuccess);
        Assert.Equal("Są już kurki w Kampinosie?", post.Content);
        Assert.Equal(Start.AddHours(1), post.EditedAt);
    }

    [Fact]
    public void EditPost_by_stranger_is_forbidden_but_moderator_may()
    {
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", Guid.NewGuid(), "Kurka", Start);
        var post = thread.Posts[0];

        Assert.Equal(ForumErrors.NotAuthor, thread.EditPost(post.Id, "x", Guid.NewGuid(), isModerator: false, Start).Errors[0]);
        Assert.True(thread.EditPost(post.Id, "Moderacja", Guid.NewGuid(), isModerator: true, Start).IsSuccess);
    }

    [Fact]
    public void RemovePost_removes_reply_but_not_opening_post()
    {
        var author = Guid.NewGuid();
        var thread = ForumThread.Start("Kurki", ForumCategory.Dyskusje, "Są już kurki?", author, "Kurka", Start);
        var reply = thread.AddPost("Tak!", author, "Kurka", Start.AddHours(1)).Value;

        Assert.True(thread.CanBeManagedBy(author, isModerator: false));
        Assert.True(thread.RemovePost(reply.Id, author, isModerator: false).IsSuccess);
        Assert.Equal(ForumErrors.CannotRemoveOpeningPost, thread.RemovePost(thread.Posts[0].Id, author, isModerator: false).Errors[0]);
        Assert.Single(thread.Posts);
    }

    [Fact]
    public void DetachFinding_clears_link_and_adds_note_once()
    {
        var thread = ForumThread.Start("Znalezisko", ForumCategory.Znaleziska, "Borowik", Guid.NewGuid(), "Kurka", Start, Guid.NewGuid());

        thread.DetachFinding(Start.AddDays(1));
        thread.DetachFinding(Start.AddDays(2));

        Assert.Null(thread.FindingId);
        Assert.Equal(2, thread.Posts.Count);
    }
}
