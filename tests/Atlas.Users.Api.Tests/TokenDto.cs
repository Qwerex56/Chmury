namespace Atlas.Users.Api.Tests;

public sealed record TokenDto(string AccessToken, DateTimeOffset ExpiresAt, UserDto User);
