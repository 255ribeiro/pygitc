"""Error hierarchy and process exit codes.

Every error pygitc raises on purpose is a :class:`PygitcError`. The CLI entry point
catches them, prints the message (and hint) and exits with :attr:`PygitcError.exit_code`.
"""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Documented process exit codes."""

    OK = 0
    ERROR = 1
    USAGE = 2
    NOT_A_REPO = 3
    CONFIRMATION = 4
    DIRTY = 5
    GIT_FAILED = 6
    ROLLED_BACK = 7
    ROLLBACK_FAILED = 8


class PygitcError(Exception):
    """Base class. ``hint`` is an optional second line telling the user what to do."""

    exit_code: ExitCode = ExitCode.ERROR

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class InvalidUsageError(PygitcError):
    """Options that are individually valid but make no sense together."""

    exit_code = ExitCode.USAGE


class NotARepoError(PygitcError):
    """No repository where one is needed, or a path that does not fit the repository."""

    exit_code = ExitCode.NOT_A_REPO


class ConfirmationRequiredError(PygitcError):
    """A prompt was needed but stdin is not interactive and ``--yes`` was not given."""

    exit_code = ExitCode.CONFIRMATION


class DeclinedError(PygitcError):
    """The user answered "no" at a prompt."""

    exit_code = ExitCode.CONFIRMATION


class DirtyTreeError(PygitcError):
    """Uncommitted changes or an in-progress operation block the command."""

    exit_code = ExitCode.DIRTY


class GitError(PygitcError):
    """A git command failed."""

    exit_code = ExitCode.GIT_FAILED


class RolledBackError(PygitcError):
    """A planned operation failed part-way and every completed step was undone."""

    exit_code = ExitCode.ROLLED_BACK


class RollbackFailedError(PygitcError):
    """A planned operation failed and undoing it failed too: manual recovery needed."""

    exit_code = ExitCode.ROLLBACK_FAILED
