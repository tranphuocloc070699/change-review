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


class PreconditionRequired(AppError):
    """A write came without the version it saw (HTTP 428)."""


# The specific errors.
class ReviewNotFound(NotFound):
    """No review file for this change number."""


class TwoReviews(Conflict):
    """More than one review file for one change number."""


class BadReview(InvalidInput):
    """The review file is not valid JSON, has a wrong field, or points outside the project."""


class BadSettings(InvalidInput):
    """change-review.toml is not valid TOML, or has a wrong field."""


class VersionConflict(Conflict):
    """Someone changed the review file after you loaded it."""


class IllegalMove(Conflict):
    """A status move that the table in core/status.py doesn't allow."""


class BadToken(Unauthorized):
    """The page was opened without the token, or with a wrong one."""


class OtherOrigin(Forbidden):
    """The request was sent by another web page, not by the review page."""


class StepNotFound(NotFound):
    """No step with this id in the review."""


class ActionRefused(Conflict):
    """A click that can't be done now: Accept with no file in project-files, I typed it when the files differ."""


class OldChangeReadOnly(Conflict):
    """A newer change exists, so this one can't be decided any more (PLAN 2.3)."""


class TestNotFound(NotFound):
    """No test with this name in the review."""

    __test__ = False  # its name starts with "Test": tell pytest it is not a test class


class RunBusy(Conflict):
    """A test run is going on already; a second one would fight over the same files."""


class FileNotShown(NotFound):
    """The file view (M12) never shows a path outside the project, in .git, or in the AI's folder."""
