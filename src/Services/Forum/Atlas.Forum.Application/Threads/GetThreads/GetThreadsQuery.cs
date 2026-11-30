using Atlas.Forum.Application.Abstractions;
using Atlas.Forum.Application.Common;
using MediatR;

namespace Atlas.Forum.Application.Threads.GetThreads;

/// <summary>Lista wątków (kategoria, wyszukiwanie, autor), od najnowszej aktywności.</summary>
public sealed record GetThreadsQuery(ThreadFilter Filter) : IRequest<IReadOnlyList<ThreadSummaryView>>;
