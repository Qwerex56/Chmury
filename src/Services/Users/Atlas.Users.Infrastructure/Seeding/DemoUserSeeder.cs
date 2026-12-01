using Atlas.Contracts.Users;
using Atlas.Kit.Infrastructure.Persistence;
using Atlas.Users.Application.Abstractions;
using Atlas.Users.Domain;
using Atlas.Users.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace Atlas.Users.Infrastructure.Seeding;

/// <summary>Konto demo (moderator) do prezentacji: demo@atlas.pl / Grzybek123!, ze stałym Id z <see cref="DemoAccount"/>.</summary>
internal sealed class DemoUserSeeder(UsersDbContext db, IPasswordHasher hasher, TimeProvider clock) : IDataSeeder
{
    public async Task SeedAsync(CancellationToken cancellationToken)
    {
        if (await db.Users.AnyAsync(u => u.Email == DemoAccount.Email, cancellationToken))
        {
            return;
        }

        db.Users.Add(User.Register(
            DemoAccount.Email,
            DemoAccount.UserName,
            hasher.Hash(DemoAccount.Password),
            clock.GetUtcNow(),
            UserRole.Moderator,
            DemoAccount.Id));
        await db.SaveChangesAsync(cancellationToken);
    }
}
