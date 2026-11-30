using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Posts.EditPost;

/// <summary>Zmienia treść posta. Autor edytuje swoje posty, moderator każdy.</summary>
public sealed record EditPostCommand(Guid ThreadId, Guid PostId, string Content, Guid UserId, bool IsModerator) : IRequest<Result>;
