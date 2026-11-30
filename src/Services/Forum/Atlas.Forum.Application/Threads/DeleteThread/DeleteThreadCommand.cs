using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Threads.DeleteThread;

/// <summary>Usuwa wątek razem z postami. Może to zrobić autor wątku albo moderator.</summary>
public sealed record DeleteThreadCommand(Guid ThreadId, Guid UserId, bool IsModerator) : IRequest<Result>;
