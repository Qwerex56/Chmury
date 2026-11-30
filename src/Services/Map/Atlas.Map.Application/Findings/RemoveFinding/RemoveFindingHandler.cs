using Atlas.Contracts.Map;
using Atlas.Kit.Application.Messaging;
using Atlas.Map.Application.Abstractions;
using Atlas.Map.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Map.Application.Findings.RemoveFinding;

internal sealed class RemoveFindingHandler(IFindingRepository findings, IIntegrationEventPublisher events, TimeProvider clock)
    : IRequestHandler<RemoveFindingCommand, Result>
{
    public async Task<Result> Handle(RemoveFindingCommand command, CancellationToken cancellationToken)
    {
        var finding = await findings.FindAsync(command.FindingId, cancellationToken);
        if (finding is null)
        {
            return MapErrors.FindingNotFound;
        }

        if (!finding.CanBeRemovedBy(command.UserId, command.IsModerator))
        {
            return MapErrors.NotAuthor;
        }

        findings.Remove(finding);
        await findings.SaveChangesAsync(cancellationToken);
        await events.PublishAsync(new FindingRemoved(finding.Id, clock.GetUtcNow()), cancellationToken);
        return Result.Ok();
    }
}
