using MediatR;

namespace Atlas.Forum.Application.Findings.DetachFinding;

/// <summary>
/// Znalezisko usunięto z mapy: wątek zostaje (dyskusja ma wartość), ale traci powiązanie z mapą.
/// Idempotentne: brak wątku albo wątek już odłączony to nic nie robi.
/// </summary>
public sealed record DetachFindingCommand(Guid FindingId) : IRequest;
