using Atlas.Forum.Domain;

namespace Atlas.Forum.Application.Abstractions;

/// <summary>Filtr listy wątków: kategoria, fraza w tytule lub treści, autor.</summary>
public sealed record ThreadFilter(ForumCategory? Category, string? Search, Guid? AuthorId);
