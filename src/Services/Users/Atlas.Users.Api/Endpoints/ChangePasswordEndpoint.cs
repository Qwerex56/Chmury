using System.Security.Claims;
using Atlas.Kit.Api.Endpoints;
using Atlas.Kit.Api.Errors;
using Atlas.Kit.Api.Security;
using Atlas.Users.Application.Accounts.ChangePassword;
using MediatR;

namespace Atlas.Users.Api.Endpoints;

internal sealed class ChangePasswordEndpoint : IEndpoint
{
    public void Map(IEndpointRouteBuilder app) =>
        app.MapPut("/me/password", async (ChangePasswordRequest request, ClaimsPrincipal user, ISender sender, CancellationToken ct) =>
            {
                var result = await sender.Send(
                    new ChangePasswordCommand(user.GetUserId(), request.CurrentPassword, request.NewPassword), ct);
                return result.ToHttpResult(Results.NoContent);
            })
            .WithTags("Auth")
            .RequireAuthorization();
}
