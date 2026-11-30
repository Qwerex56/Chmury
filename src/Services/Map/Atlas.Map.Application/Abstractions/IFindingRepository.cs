using Atlas.Map.Domain;

namespace Atlas.Map.Application.Abstractions;

public interface IFindingRepository
{
    Task<MushroomSpecies?> FindSpeciesAsync(string speciesId, CancellationToken cancellationToken);

    Task<Finding?> FindAsync(Guid id, CancellationToken cancellationToken);

    void Add(Finding finding);

    void Remove(Finding finding);

    Task SaveChangesAsync(CancellationToken cancellationToken);
}
