using Atlas.Map.Application.Abstractions;
using Atlas.Map.Application.Common;
using Atlas.Map.Domain;
using Atlas.Map.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using NetTopologySuite.Geometries;

namespace Atlas.Map.Infrastructure.Readers;

internal sealed class MapReader(MapDbContext db, TimeProvider clock) : IMapReader
{
    private static readonly GeometryFactory Geometry = new(new PrecisionModel(), Finding.Srid);

    public async Task<IReadOnlyList<FindingView>> GetFindingsAsync(FindingFilter filter, CancellationToken cancellationToken)
    {
        var findings = db.Findings.AsNoTracking();

        if (filter.Area is { } area)
        {
            var box = Geometry.ToGeometry(new Envelope(area.West, area.East, area.South, area.North));
            findings = findings.Where(f => f.Location.Within(box));
        }

        if (!string.IsNullOrWhiteSpace(filter.SpeciesId))
        {
            findings = findings.Where(f => f.SpeciesId == filter.SpeciesId);
        }

        if (filter.AuthorId is not null)
        {
            findings = findings.Where(f => f.AuthorId == filter.AuthorId);
        }

        if (filter.LastDays is > 0)
        {
            var since = clock.GetUtcNow().AddDays(-filter.LastDays.Value);
            findings = findings.Where(f => f.FoundAt >= since);
        }

        var rows = await findings
            .OrderByDescending(f => f.FoundAt)
            .Take(filter.EffectiveLimit)
            .Join(db.Species, f => f.SpeciesId, s => s.Id, (f, s) => new { Finding = f, Species = s })
            .ToListAsync(cancellationToken);

        return rows.Select(r => ToView(r.Finding, r.Species)).ToList();
    }

    public async Task<FindingView?> GetFindingAsync(Guid id, CancellationToken cancellationToken)
    {
        var row = await db.Findings.AsNoTracking()
            .Where(f => f.Id == id)
            .Join(db.Species, f => f.SpeciesId, s => s.Id, (f, s) => new { Finding = f, Species = s })
            .FirstOrDefaultAsync(cancellationToken);

        return row is null ? null : ToView(row.Finding, row.Species);
    }

    public async Task<IReadOnlyList<SpeciesView>> GetSpeciesAsync(CancellationToken cancellationToken)
    {
        var since = clock.GetUtcNow().AddDays(-30);
        return await db.Species.AsNoTracking()
            .OrderBy(s => s.PolishName)
            .Select(s => new SpeciesView(
                s.Id,
                s.PolishName,
                s.LatinName,
                s.Edibility.ToString(),
                s.SeasonFrom,
                s.SeasonTo,
                s.Color,
                s.Description,
                db.Findings.Count(f => f.SpeciesId == s.Id),
                db.Findings.Count(f => f.SpeciesId == s.Id && f.FoundAt >= since),
                db.Findings.Where(f => f.SpeciesId == s.Id).Max(f => (DateTimeOffset?)f.FoundAt)))
            .ToListAsync(cancellationToken);
    }

    private static FindingView ToView(Finding finding, MushroomSpecies species) =>
        new(
            finding.Id,
            species.Id,
            species.PolishName,
            species.Edibility.ToString(),
            species.Color,
            finding.Latitude,
            finding.Longitude,
            finding.FoundAt,
            finding.Note,
            finding.AuthorId,
            finding.AuthorName);
}
