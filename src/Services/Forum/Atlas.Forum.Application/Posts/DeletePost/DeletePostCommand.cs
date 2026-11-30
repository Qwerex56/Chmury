using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Posts.DeletePost;

/// <summary>Usuwa odpowiedź z wątku (nie pierwszy post). Autor usuwa swoje posty, moderator każdy.</summary>
public sealed record DeletePostCommand(Guid ThreadId, Guid PostId, Guid UserId, bool IsModerator) : IRequest<Result>;
