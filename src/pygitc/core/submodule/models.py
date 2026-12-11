"""Data types shared by the submodule inspector, planner and executor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class PathState(str, Enum):
    """What is currently at the path given to ``subm add`` (plan §3.2)."""

    MISSING = "missing"
    """Nothing there. ``subm add`` asks before creating the folder (case A)."""
    EMPTY_DIR = "empty-dir"
    """An empty folder (case A, no create prompt needed)."""
    IS_FILE = "is-file"
    """A file: rejected."""
    ALREADY_SUBMODULE = "already-submodule"
    """Already a submodule (gitlink in the index or entry in .gitmodules): rejected."""
    NESTED_REPO = "nested-repo"
    """A folder with its own ``.git``: adopted as-is (case B)."""
    TRACKED_DIR = "tracked-dir"
    """A folder whose files are tracked by the parent: converted (case C)."""
    UNTRACKED_DIR = "untracked-dir"
    """A folder with files, none tracked: snapshot into a new repo (case D)."""
    IGNORED_DIR = "ignored-dir"
    """A folder whose files are all ignored by the parent: case D with ``--force-ignored``."""


@dataclass
class PathInfo:
    rel: str
    """POSIX path relative to the repository root."""
    abs: Path
    state: PathState
    tracked: list[str] = field(default_factory=list)
    """Files tracked by the parent under ``rel`` (repo-relative)."""
    untracked: list[str] = field(default_factory=list)
    """Untracked, not ignored entries under ``rel`` (files or whole dirs ending in ``/``)."""
    ignored: list[str] = field(default_factory=list)
    """Ignored entries under ``rel``."""
    nested_origin: str | None = None
    """For NESTED_REPO: the nested repository's ``origin`` URL, if any."""


@dataclass
class SubmoduleInfo:
    name: str
    path: str
    url: str | None
    branch: str | None
    recorded_sha: str | None
    """Commit recorded in the parent's index (the gitlink)."""
    head_sha: str | None
    """Commit checked out in the submodule work tree (None if not initialized)."""
    config_url: str | None
    """URL in the parent's ``.git/config`` (set by init/sync)."""
    dirty: bool
    state: str
    """ok | uninitialized | modified | dirty | out-of-sync | local-only-url | missing |
    no-gitmodules-entry"""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Step:
    """One unit of work in a :class:`Plan`.

    ``undo`` must reverse ``do`` exactly. ``irreversible`` steps (pushes) cannot be undone:
    the plan says so before the user confirms. ``best_effort`` steps (cleanup) only warn
    when they fail and never trigger a rollback.
    """

    description: str
    do: Callable[[], None]
    undo: Callable[[], None] | None = None
    irreversible: bool = False
    best_effort: bool = False


@dataclass
class Plan:
    title: str
    steps: list[Step] = field(default_factory=list)
    summary: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    prompt: str = "Proceed?"
    notes: list[str] = field(default_factory=list)
    """Printed after a successful run (next steps, backup location, ...)."""
    result: dict[str, Any] = field(default_factory=dict)
    """Filled while executing; returned as JSON."""

    def add(self, step: Step) -> None:
        self.steps.append(step)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "summary": dict(self.summary),
            "steps": [
                {"description": s.description, "irreversible": s.irreversible} for s in self.steps
            ],
            "warnings": self.warnings,
        }
