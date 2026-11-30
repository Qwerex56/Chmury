using Atlas.Map.Application.Abstractions;
using Atlas.Map.Application.Common;
using Atlas.Map.Domain;
using FluentResults;
using MediatR;

namespace Atlas.Map.Application.Findings.GetFinding;

internal sealed class GetFindingHandler(IMapReader reader) : IRequestHandler<GetFindingQuery, Result<FindingView>>
{
    public async Task<Result<FindingView>> Handle(GetFindingQuery query, CancellationToken cancellationToken)
    {
        var finding = await reader.GetFindingAsync(query.Id, cancellationToken);
        return finding is null ? MapErrors.FindingNotFound : finding;
    }
}
