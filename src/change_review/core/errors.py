"""Every error the tool raises on purpose, grouped into a few kinds.

A specific error picks one kind (`class ReviewNotFound(NotFound)`). Later, `api/error_handler.py` maps each kind to one
HTTP code and `cli.py` to exit code 1, so neither needs to know the specific errors (PLAN 2.8).
"""


class AppError(Exception):
    """The parent of all our errors. `detail` is the message for the user."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail  # "No review file for change 009 in docs/project-files/changes"


# The kinds. Each one becomes one HTTP code in api/error_handler.py.
class NotFound(AppError):
    """The thing asked for doesn't exist (HTTP 404)."""


class Conflict(AppError):
    """The request can't be done in the current state (HTTP 409)."""


class InvalidInput(AppError):
    """The data is broken or not allowed (HTTP 422)."""


class Unauthorized(AppError):
    """The request has no valid token: it doesn't come from the link the CLI printed (HTTP 401)."""


class Forbidden(AppError):
    """The token is right, but the request may not come from where it comes from (HTTP 403)."""


class TooLarge(AppError):
    """The body is bigger than we take (HTTP 413)."""


# The specific errors.
class ReviewNotFound(NotFound):
    """No review file for this change number."""


class TwoReviews(Conflict):
    """More than one review file for one change number."""


class BadReview(InvalidInput):
    """The review file is not valid JSON, has a wrong field, or points outside the project."""


class BadSettings(InvalidInput):
    """change-review.toml is not valid TOML, or has a wrong field."""


class BadToken(Unauthorized):
    """The page was opened without the token, or with a wrong one."""


class OtherOrigin(Forbidden):
    """The request was sent by another web page, not by the review page."""


class ActionRefused(Conflict):
    """A click that can't be done now: Run tests with no such folder, a chat agent that isn't installed."""


class RunBusy(Conflict):
    """A test run is going on already; a second one would fight over the same files."""


class FileNotShown(NotFound):
    """The file view (M12) never shows a path outside the project, in .git, or in the AI's folder."""


class AttachmentTooLarge(TooLarge):
    """A file pasted in the chat is over the limit (M16)."""


class BadAttachment(InvalidInput):
    """`attachments` in a chat question names a file that is not one the page uploaded (M16)."""


class QuestionNotFound(NotFound):
    """No question with this number in the review (M18). Numbers start at 1."""


class EmptyAnswer(InvalidInput):
    """Check was sent with nothing picked, or no order (M18)."""


class BadPick(InvalidInput):
    """A picked choice that the question doesn't have, two picks where only one is allowed, or a workflow order that
    misses a step or names one twice."""


class NotAGitRepo(InvalidInput):
    """change-review was run in a folder that is not in a git repo: the changes come from git (M27)."""


class RefNotFound(NotFound):
    """`change-review branch nope`: git knows no branch, tag or commit by that name (M21)."""


class NoChanges(Conflict):
    """Git shows no changed file in this project for the source: nothing to review (M27)."""


class PickNotFound(NotFound):
    """`PUT /api/pick` with a choice the picker doesn't have (any more): a dropped photo (M28)."""


class NotesBusy(Conflict):
    """The agent is already writing notes: one job at a time (M29)."""


class HasNotes(Conflict):
    """`change-review notes` on a change whose diff has a review file: its notes are the ones used (M29)."""


class NotesStopped(Conflict):
    """The person pressed Stop while the agent was writing notes (M29)."""


class GitFailed(Conflict):
    """A git command failed: diff, fetch, worktree. The message has git's own words (M21, M27)."""
