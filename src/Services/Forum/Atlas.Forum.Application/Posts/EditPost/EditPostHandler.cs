using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Posts.EditPost;

internal sealed class EditPostHandler(IForumThreadRepository threads, TimeProvider clock) : IRequestHandler<EditPostCommand, Result>
{
    public async Task<Result> Handle(EditPostCommand command, CancellationToken cancellationToken)
    {
        var thread = await threads.FindAsync(command.ThreadId, cancellationToken);
        if (thread is null)
        {
            return ForumErrors.ThreadNotFound;
        }

        var result = thread.EditPost(command.PostId, command.Content, command.UserId, command.IsModerator, clock.GetUtcNow());
        if (result.IsSuccess)
        {
            await threads.SaveChangesAsync(cancellationToken);
        }

        return result;
    }
}
