using Atlas.Forum.Application.Abstractions;
using MediatR;

namespace Atlas.Forum.Application.Findings.DetachFinding;

internal sealed class DetachFindingHandler(IForumThreadRepository threads, TimeProvider clock) : IRequestHandler<DetachFindingCommand>
{
    public async Task Handle(DetachFindingCommand command, CancellationToken cancellationToken)
    {
        var thread = await threads.FindByFindingAsync(command.FindingId, cancellationToken);
        if (thread is null)
        {
            return;
        }

        thread.DetachFinding(clock.GetUtcNow());
        await threads.SaveChangesAsync(cancellationToken);
    }
}
