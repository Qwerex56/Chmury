using FluentResults;
using MediatR;

namespace Atlas.Users.Application.Accounts.ChangePassword;

/// <summary>Zmienia hasło zalogowanego użytkownika. Wymaga podania obecnego hasła.</summary>
public sealed record ChangePasswordCommand(Guid UserId, string CurrentPassword, string NewPassword) : IRequest<Result>;
