using Atlas.Kit.Domain;

namespace Atlas.Forum.Domain;

public static class ForumErrors
{
    public static readonly AppError ThreadNotFound = AppError.NotFound("forum.thread_not_found", "Nie znaleziono wątku.");

    public static readonly AppError PostNotFound = AppError.NotFound("forum.post_not_found", "Nie znaleziono posta.");

    public static readonly AppError EmptyPost = AppError.Validation("forum.empty_post", "Treść posta nie może być pusta.");

    public static readonly AppError NotAuthor = AppError.Forbidden("forum.not_author", "Możesz zmieniać tylko własne wpisy.");

    public static readonly AppError CannotRemoveOpeningPost = AppError.Validation(
        "forum.cannot_remove_opening_post", "Pierwszego posta nie można usunąć. Usuń cały wątek.");
}
