using System.Security.Claims;
using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Application.Posts.AddPost;
using Atlas.Forum.Application.Posts.DeletePost;
using Atlas.Forum.Application.Posts.EditPost;
using Atlas.Forum.Application.Threads.CreateThread;
using Atlas.Forum.Application.Threads.DeleteThread;
using Atlas.Forum.Application.Threads.GetThread;
using Atlas.Forum.Application.Threads.GetThreadByFinding;
using Atlas.Forum.Application.Threads.GetThreads;
using Atlas.Forum.Domain;
using Atlas.Kit.Api.Endpoints;
using Atlas.Kit.Api.Errors;
using Atlas.Kit.Api.Security;
using MediatR;

namespace Atlas.Forum.Api.Endpoints;

internal sealed class ThreadEndpoints : IEndpoint
{
    public void Map(IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/threads").WithTags("Threads");

        group.MapGet("/", async (ForumCategory? category, string? q, bool? mine, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            {
                if (mine == true && user.Identity?.IsAuthenticated != true)
                {
                    return Results.Unauthorized();
                }

                var authorId = mine == true ? user.GetUserId() : (Guid?)null;
                return Results.Ok(await sender.Send(new GetThreadsQuery(new ThreadFilter(category, q, authorId)), ct));
            });

        group.MapGet("/{id:guid}", async (Guid id, ISender sender, CancellationToken ct) =>
            (await sender.Send(new GetThreadQuery(id), ct)).ToHttpResult(thread => Results.Ok(thread)));

        group.MapGet("/by-finding/{findingId:guid}", async (Guid findingId, ISender sender, CancellationToken ct) =>
            (await sender.Send(new GetThreadByFindingQuery(findingId), ct)).ToHttpResult(id => Results.Ok(new IdResponse(id))));

        group.MapPost("/", async (CreateThreadRequest request, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            {
                var result = await sender.Send(
                    new CreateThreadCommand(request.Title, request.Category, request.Content, user.GetUserId(), user.GetUserName()),
                    ct);
                return result.ToHttpResult(id => Results.Created($"/threads/{id}", new IdResponse(id)));
            })
            .RequireAuthorization();

        group.MapDelete("/{id:guid}", async (Guid id, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            (await sender.Send(new DeleteThreadCommand(id, user.GetUserId(), user.IsModerator()), ct)).ToHttpResult(Results.NoContent))
            .RequireAuthorization();

        group.MapPost("/{id:guid}/posts", async (Guid id, AddPostRequest request, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            {
                var result = await sender.Send(new AddPostCommand(id, request.Content, user.GetUserId(), user.GetUserName()), ct);
                return result.ToHttpResult(postId => Results.Created($"/threads/{id}", new IdResponse(postId)));
            })
            .RequireAuthorization();

        group.MapPut("/{id:guid}/posts/{postId:guid}", async (
                Guid id, Guid postId, EditPostRequest request, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            (await sender.Send(new EditPostCommand(id, postId, request.Content, user.GetUserId(), user.IsModerator()), ct))
                .ToHttpResult(Results.NoContent))
            .RequireAuthorization();

        group.MapDelete("/{id:guid}/posts/{postId:guid}", async (Guid id, Guid postId, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            (await sender.Send(new DeletePostCommand(id, postId, user.GetUserId(), user.IsModerator()), ct))
                .ToHttpResult(Results.NoContent))
            .RequireAuthorization();
    }
}
