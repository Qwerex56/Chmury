namespace Atlas.Map.Api.Tests;

public sealed record FindingDto(Guid Id, string SpeciesId, double Latitude, double Longitude, Guid AuthorId, string AuthorName);
