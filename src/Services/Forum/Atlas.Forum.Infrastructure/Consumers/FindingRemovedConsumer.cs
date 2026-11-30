using Atlas.Contracts.Map;
using Atlas.Forum.Application.Findings.DetachFinding;
using MassTransit;
using MediatR;

namespace Atlas.Forum.Infrastructure.Consumers;

/// <summary>Znalezisko usunięte z mapy (RabbitMQ) → wątek traci powiązanie z mapą.</summary>
public sealed class FindingRemovedConsumer(ISender sender) : IConsumer<FindingRemoved>
{
    public Task Consume(ConsumeContext<FindingRemoved> context) =>
        sender.Send(new DetachFindingCommand(context.Message.FindingId), context.CancellationToken);
}
