using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Forum.Application.Threads.GetThreadByFinding;

internal sealed class GetThreadByFindingHandler(IForumReader reader) : IRequestHandler<GetThreadByFindingQuery, Result<Guid>>
{
    public async Task<Result<Guid>> Handle(GetThreadByFindingQuery query, CancellationToken cancellationToken)
    {
        var id = await reader.FindThreadIdForFindingAsync(query.FindingId, cancellationToken);
        return id is null ? ForumErrors.ThreadNotFound : id.Value;
    }
}
