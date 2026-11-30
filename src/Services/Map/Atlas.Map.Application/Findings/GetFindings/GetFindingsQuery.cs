using Atlas.Map.Application.Abstractions;
using Atlas.Map.Application.Common;
using MediatR;

namespace Atlas.Map.Application.Findings.GetFindings;

/// <summary>Znaleziska wg filtra (obszar, gatunek, okres, autor), najnowsze najpierw, domyślnie max 500.</summary>
public sealed record GetFindingsQuery(FindingFilter Filter) : IRequest<IReadOnlyList<FindingView>>;
