namespace Atlas.Map.Application.Abstractions;

/// <summary>
/// Filtr znalezisk: prostokąt mapy (opcjonalny), gatunek, liczba dni wstecz, autor
/// i limit wyników (domyślnie 500, max 2000).
/// </summary>
public sealed record FindingFilter(BoundingBox? Area, string? SpeciesId, int? LastDays, Guid? AuthorId = null, int? Limit = null)
{
    public const int DefaultLimit = 500;

    public const int MaxLimit = 2000;

    public int EffectiveLimit => Math.Clamp(Limit ?? DefaultLimit, 1, MaxLimit);
}
