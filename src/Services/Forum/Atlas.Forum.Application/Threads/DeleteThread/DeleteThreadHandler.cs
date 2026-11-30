using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Threads.DeleteThread;

internal sealed class DeleteThreadHandler(IForumThreadRepository threads) : IRequestHandler<DeleteThreadCommand, Result>
{
    public async Task<Result> Handle(DeleteThreadCommand command, CancellationToken cancellationToken)
    {
        var thread = await threads.FindAsync(command.ThreadId, cancellationToken);
        if (thread is null)
        {
            return ForumErrors.ThreadNotFound;
        }

        if (!thread.CanBeManagedBy(command.UserId, command.IsModerator))
        {
            return ForumErrors.NotAuthor;
        }

        threads.Remove(thread);
        await threads.SaveChangesAsync(cancellationToken);
        return Result.Ok();
    }
}
