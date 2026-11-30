using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Posts.DeletePost;

internal sealed class DeletePostHandler(IForumThreadRepository threads) : IRequestHandler<DeletePostCommand, Result>
{
    public async Task<Result> Handle(DeletePostCommand command, CancellationToken cancellationToken)
    {
        var thread = await threads.FindAsync(command.ThreadId, cancellationToken);
        if (thread is null)
        {
            return ForumErrors.ThreadNotFound;
        }

        var result = thread.RemovePost(command.PostId, command.UserId, command.IsModerator);
        if (result.IsSuccess)
        {
            await threads.SaveChangesAsync(cancellationToken);
        }

        return result;
    }
}
