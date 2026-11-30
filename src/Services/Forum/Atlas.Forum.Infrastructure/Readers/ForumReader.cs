using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Application.Common;
using Atlas.Forum.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace Atlas.Forum.Infrastructure.Readers;

internal sealed class ForumReader(ForumDbContext db) : IForumReader
{
    public async Task<IReadOnlyList<ThreadSummaryView>> GetThreadsAsync(ThreadFilter filter, CancellationToken cancellationToken)
    {
        var query = db.Threads.AsNoTracking();
        if (filter.Category is not null)
        {
            query = query.Where(t => t.Category == filter.Category);
        }

        if (filter.AuthorId is not null)
        {
            query = query.Where(t => t.AuthorId == filter.AuthorId);
        }

        if (!string.IsNullOrWhiteSpace(filter.Search))
        {
            var pattern = $"%{filter.Search.Trim()}%";
            query = query.Where(t =>
                EF.Functions.ILike(t.Title, pattern) || t.Posts.Any(p => EF.Functions.ILike(p.Content, pattern)));
        }

        return await query
            .OrderByDescending(t => t.LastActivityAt)
            .Take(100)
            .Select(t => new ThreadSummaryView(
                t.Id, t.Title, t.Category.ToString(), t.AuthorName, t.Posts.Count, t.CreatedAt, t.LastActivityAt))
            .ToListAsync(cancellationToken);
    }

    public async Task<ThreadView?> GetThreadAsync(Guid id, CancellationToken cancellationToken)
    {
        var thread = await db.Threads.AsNoTracking()
            .Include(t => t.Posts)
            .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);

        return thread is null
            ? null
            : new ThreadView(
                thread.Id,
                thread.Title,
                thread.Category.ToString(),
                thread.AuthorId,
                thread.AuthorName,
                thread.FindingId,
                thread.CreatedAt,
                thread.Posts
                    .OrderBy(p => p.CreatedAt)
                    .Select(p => new PostView(p.Id, p.Content, p.AuthorId, p.AuthorName, p.CreatedAt, p.EditedAt))
                    .ToList());
    }

    public async Task<Guid?> FindThreadIdForFindingAsync(Guid findingId, CancellationToken cancellationToken) =>
        await db.Threads.AsNoTracking()
            .Where(t => t.FindingId == findingId)
            .Select(t => (Guid?)t.Id)
            .FirstOrDefaultAsync(cancellationToken);
}
