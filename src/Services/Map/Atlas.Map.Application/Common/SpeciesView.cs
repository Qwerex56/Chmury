namespace Atlas.Map.Application.Common;

/// <summary>Gatunek do atlasu i legendy; liczniki to znaleziska wszystkie i z ostatnich 30 dni.</summary>
public sealed record SpeciesView(
    string Id,
    string PolishName,
    string LatinName,
    string Edibility,
    int SeasonFrom,
    int SeasonTo,
    string Color,
    string Description,
    int FindingCount,
    int RecentFindingCount,
    DateTimeOffset? LastFoundAt);
