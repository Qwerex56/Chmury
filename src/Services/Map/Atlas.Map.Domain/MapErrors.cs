using Atlas.Kit.Domain;

namespace Atlas.Map.Domain;

public static class MapErrors
{
    public static readonly AppError InvalidLocation = AppError.Validation("map.invalid_location", "Nieprawidłowe współrzędne.");

    public static readonly AppError FoundInFuture = AppError.Validation("map.found_in_future", "Data znaleziska nie może być z przyszłości.");

    public static readonly AppError UnknownSpecies = AppError.NotFound("map.unknown_species", "Nieznany gatunek grzyba.");

    public static readonly AppError FindingNotFound = AppError.NotFound("map.finding_not_found", "Nie znaleziono znaleziska.");

    public static readonly AppError NotAuthor = AppError.Forbidden("map.not_author", "Możesz usuwać tylko własne znaleziska.");
}
