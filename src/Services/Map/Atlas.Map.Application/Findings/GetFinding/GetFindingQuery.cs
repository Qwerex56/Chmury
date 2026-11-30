using Atlas.Map.Application.Common;
using FluentResults;
using MediatR;

namespace Atlas.Map.Application.Findings.GetFinding;

/// <summary>Jedno znalezisko (np. link z forum do punktu na mapie).</summary>
public sealed record GetFindingQuery(Guid Id) : IRequest<Result<FindingView>>;
