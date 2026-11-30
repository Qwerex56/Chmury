namespace Atlas.Contracts.Map;

/// <summary>Opublikowane przez serwis Mapa po usunięciu znaleziska. Forum odłącza od niego wątek.</summary>
public sealed record FindingRemoved(Guid FindingId, DateTimeOffset RemovedAt);
