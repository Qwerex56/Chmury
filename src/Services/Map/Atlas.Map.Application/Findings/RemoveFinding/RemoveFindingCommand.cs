using FluentResults;
using MediatR;

namespace Atlas.Map.Application.Findings.RemoveFinding;

/// <summary>
/// Usuwa znalezisko z mapy (autor albo moderator). Publikuje <c>FindingRemoved</c>,
/// po którym Forum odłącza wątek od mapy.
/// </summary>
public sealed record RemoveFindingCommand(Guid FindingId, Guid UserId, bool IsModerator) : IRequest<Result>;
