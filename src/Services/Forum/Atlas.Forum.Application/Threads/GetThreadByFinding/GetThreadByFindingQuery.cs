using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Threads.GetThreadByFinding;

/// <summary>Zwraca id wątku założonego dla znaleziska z mapy (link z mapy do dyskusji).</summary>
public sealed record GetThreadByFindingQuery(Guid FindingId) : IRequest<Result<Guid>>;
