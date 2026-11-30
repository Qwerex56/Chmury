using Atlas.Forum.Application.Common;

namespace Atlas.Forum.Application.Abstractions;

/// <summary>Odczyty bez śledzenia zmian, prosto do widoków.</summary>
public interface IForumReader
{
    Task<IReadOnlyList<ThreadSummaryView>> GetThreadsAsync(ThreadFilter filter, CancellationToken cancellationToken);

    Task<ThreadView?> GetThreadAsync(Guid id, CancellationToken cancellationToken);

    Task<Guid?> FindThreadIdForFindingAsync(Guid findingId, CancellationToken cancellationToken);
}
