using Atlas.Kit.Infrastructure.Persistence;
using Atlas.Map.Domain;
using Atlas.Map.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace Atlas.Map.Infrastructure.Seeding;

/// <summary>
/// Słownik gatunków (z aktualizacją opisów) + przykładowe znaleziska w znanych polskich lasach:
/// świeże z ostatnich 30 dni i historyczne z dwóch poprzednich sezonów (dla predykcji). Deterministycznie.
/// </summary>
internal sealed class DemoMapSeeder(MapDbContext db, TimeProvider clock) : IDataSeeder
{
    private static readonly (string Name, double Lat, double Lon)[] Forests =
    [
        ("Puszcza Kampinoska", 52.33, 20.55),
        ("Bory Tucholskie", 53.75, 17.80),
        ("Puszcza Białowieska", 52.72, 23.85),
        ("Bieszczady", 49.25, 22.45),
        ("Bory Dolnośląskie", 51.40, 15.30),
        ("Puszcza Notecka", 52.75, 16.20),
        ("Lasy Janowskie", 50.65, 22.40),
    ];

    public async Task SeedAsync(CancellationToken cancellationToken)
    {
        await SyncSpeciesAsync(cancellationToken);

        var now = clock.GetUtcNow();
        if (!await db.Findings.AnyAsync(cancellationToken))
        {
            SeedRecent(now);
        }

        if (!await db.Findings.AnyAsync(f => f.FoundAt < now.AddDays(-90), cancellationToken))
        {
            SeedHistory(now);
        }

        await db.SaveChangesAsync(cancellationToken);
    }

    private async Task SyncSpeciesAsync(CancellationToken cancellationToken)
    {
        var existing = await db.Species.ToDictionaryAsync(s => s.Id, cancellationToken);
        foreach (var species in SpeciesCatalog.All)
        {
            if (existing.TryGetValue(species.Id, out var stored))
            {
                stored.Describe(species.Description);
            }
            else
            {
                db.Species.Add(species);
            }
        }

        await db.SaveChangesAsync(cancellationToken);
    }

    private void SeedRecent(DateTimeOffset now)
    {
        var random = new Random(42);
        var species = SpeciesCatalog.All;

        foreach (var forest in Forests)
        {
            for (var i = 0; i < 9; i++)
            {
                var kind = species[random.Next(species.Count)];
                Add(kind, forest, random, now.AddDays(-random.Next(0, 30)).AddHours(-random.Next(0, 12)), now);
            }
        }
    }

    /// <summary>Znaleziska z poprzednich sezonów: każdy las ma 3–4 "swoje" gatunki, daty w sezonie gatunku.</summary>
    private void SeedHistory(DateTimeOffset now)
    {
        var random = new Random(7);
        var species = SpeciesCatalog.All;

        foreach (var forest in Forests)
        {
            var favourites = species.OrderBy(_ => random.Next()).Take(3 + random.Next(2)).ToList();
            for (var yearsBack = 1; yearsBack <= 2; yearsBack++)
            {
                foreach (var kind in favourites)
                {
                    for (var i = 0; i < 6; i++)
                    {
                        var month = random.Next(kind.SeasonFrom, kind.SeasonTo + 1);
                        var foundAt = new DateTimeOffset(now.Year - yearsBack, month, random.Next(1, 28), 10, 0, 0, TimeSpan.Zero);
                        Add(kind, forest, random, foundAt, now);
                    }
                }
            }
        }
    }

    private void Add(MushroomSpecies kind, (string Name, double Lat, double Lon) forest, Random random, DateTimeOffset foundAt, DateTimeOffset now)
    {
        var finding = Finding.Report(
            kind.Id,
            forest.Lat + ((random.NextDouble() - 0.5) * 0.25),
            forest.Lon + ((random.NextDouble() - 0.5) * 0.4),
            foundAt,
            $"{forest.Name}: przykładowe znalezisko",
            Guid.Empty,
            "Atlas",
            now);

        db.Findings.Add(finding.Value);
    }
}
