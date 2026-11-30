using FluentValidation;

namespace Atlas.Forum.Application.Posts.EditPost;

internal sealed class EditPostValidator : AbstractValidator<EditPostCommand>
{
    public EditPostValidator()
    {
        RuleFor(c => c.Content).NotEmpty().MaximumLength(5000);
    }
}
