using Atlas.Users.Application.Abstractions;
using Atlas.Users.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Users.Application.Accounts.ChangePassword;

internal sealed class ChangePasswordHandler(IUserRepository users, IPasswordHasher hasher)
    : IRequestHandler<ChangePasswordCommand, Result>
{
    public async Task<Result> Handle(ChangePasswordCommand command, CancellationToken cancellationToken)
    {
        var user = await users.FindByIdAsync(command.UserId, cancellationToken);
        if (user is null)
        {
            return UserErrors.NotFound;
        }

        if (!hasher.Verify(user.PasswordHash, command.CurrentPassword))
        {
            return UserErrors.WrongPassword;
        }

        user.ChangePassword(hasher.Hash(command.NewPassword));
        await users.SaveChangesAsync(cancellationToken);
        return Result.Ok();
    }
}
