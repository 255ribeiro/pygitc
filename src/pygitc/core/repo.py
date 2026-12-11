"""Finding the repository to work on, and common preconditions.

Repository resolution (plan §0.2):

1. ``-r <path>`` / ``PYGITC_REPO``: that path must be a repository (or inside one). No prompt.
2. No ``-r`` and the current folder is a repository's top level: use it, no prompt.
3. Otherwise search parent folders. If a repository is found, *ask* before using it.
   This is the only case that asks.
4. Nothing found: :class:`~pygitc.errors.NotARepoError` (exit 3).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

import git
from git.exc import GitCommandError, InvalidGitRepositoryError, NoSuchPathError

from pygitc.errors import DeclinedError, DirtyTreeError, GitError, NotARepoError

MIN_GIT_VERSION = (2, 38)

How = Literal["explicit", "cwd", "uptree"]


@dataclass(frozen=True)
class ResolvedRepo:
    repo: git.Repo
    root: Path
    how: How


def _root_of(repo: git.Repo) -> Path:
    return Path(repo.working_tree_dir or repo.git_dir).resolve()


def resolve_repo(
    cwd: Path,
    explicit: str | None,
    *,
    confirm: Callable[[str], bool],
) -> ResolvedRepo:
    """Resolve which repository a command works on. See the module docstring."""
    if explicit:
        target = (cwd / explicit).resolve()
        if not target.exists():
            raise NotARepoError(f"Path does not exist: {target}")
        try:
            repo = git.Repo(target, search_parent_directories=True)
        except (InvalidGitRepositoryError, NoSuchPathError) as exc:
            raise NotARepoError(
                f"Not a git repository (or any parent): {target}",
                hint="Check the -r/--repo value or PYGITC_REPO, or run `pygitc init`.",
            ) from exc
        return ResolvedRepo(repo, _root_of(repo), "explicit")

    cwd = cwd.resolve()
    try:
        repo = git.Repo(cwd, search_parent_directories=False)
        return ResolvedRepo(repo, _root_of(repo), "cwd")
    except (InvalidGitRepositoryError, NoSuchPathError):
        pass

    try:
        repo = git.Repo(cwd, search_parent_directories=True)
    except (InvalidGitRepositoryError, NoSuchPathError) as exc:
        raise NotARepoError(
            f"Not a git repository (or any parent up to {Path(cwd.anchor)}): {cwd}",
            hint="Run `pygitc init` to create one, or pass -r/--repo <path>.",
        ) from exc
    root = _root_of(repo)
    question = f"No git repository in {cwd}. Use the repository found at {root}?"
    if not confirm(question):
        raise DeclinedError(
            "Cancelled: no repository selected.",
            hint="Pass -r/--repo <path> to choose a repository explicitly.",
        )
    return ResolvedRepo(repo, root, "uptree")


# ------------------------------------------------------------------ git helpers


def run(repo: git.Repo, *args: str) -> str:
    """Run ``git <args>`` in the repository's work tree and return stdout (stripped)."""
    out: str = repo.git.execute(["git", *args])
    return out


def run_in(path: Path | str, *args: str) -> str:
    """Run ``git <args>`` with ``path`` as working directory."""
    out: str = git.Git(str(path)).execute(["git", *args])
    return out


def git_version() -> tuple[int, ...]:
    try:
        raw = git.Git().execute(["git", "--version"])
    except (GitCommandError, OSError) as exc:
        raise GitError(
            "git executable not found",
            hint="Install git >= 2.38 and make sure it is on PATH (or set GIT_PYTHON_GIT_EXECUTABLE).",
        ) from exc
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", str(raw))
    if not m:  # pragma: no cover
        return (0,)
    return tuple(int(x) for x in m.groups() if x is not None)


def require_git_version(minimum: tuple[int, int] = MIN_GIT_VERSION) -> tuple[int, ...]:
    version = git_version()
    if version[:2] < minimum:
        raise GitError(
            f"git {'.'.join(map(str, version))} is too old; pygitc needs >= "
            f"{'.'.join(map(str, minimum))}",
        )
    return version


def has_subtree() -> bool:
    try:
        git.Git().execute(["git", "subtree", "-h"])
    except GitCommandError as exc:
        return "usage: git subtree" in (exc.stderr or "") + (exc.stdout or "")
    return True


def work_tree(repo: git.Repo) -> Path:
    if repo.bare or not repo.working_tree_dir:
        raise NotARepoError("This command needs a work tree, but the repository is bare.")
    return Path(repo.working_tree_dir).resolve()


def has_commits(repo: git.Repo) -> bool:
    try:
        repo.head.commit  # noqa: B018
    except ValueError:
        return False
    return True


def operation_in_progress(repo: git.Repo) -> str | None:
    gd = Path(repo.git_dir)
    checks = [
        ("rebase", gd / "rebase-merge"),
        ("rebase", gd / "rebase-apply"),
        ("merge", gd / "MERGE_HEAD"),
        ("cherry-pick", gd / "CHERRY_PICK_HEAD"),
        ("revert", gd / "REVERT_HEAD"),
        ("bisect", gd / "BISECT_LOG"),
    ]
    for name, path in checks:
        if path.exists():
            return name
    return None


def require_no_operation(repo: git.Repo) -> None:
    op = operation_in_progress(repo)
    if op:
        raise DirtyTreeError(
            f"A {op} is in progress.",
            hint=f"Finish it with `pygitc {op} continue` or cancel it with `pygitc {op} abort`.",
        )


def staged_paths(repo: git.Repo) -> list[str]:
    out = run(repo, "diff", "--cached", "--name-only", "-z")
    return [p for p in out.split("\0") if p]


def modified_paths(repo: git.Repo) -> list[str]:
    out = run(repo, "diff", "--name-only", "-z")
    return [p for p in out.split("\0") if p]


def to_repo_relative(repo: git.Repo, path: str | Path, cwd: Path) -> str:
    """Normalize a user path (relative to ``cwd``) to a POSIX path relative to the repo root."""
    root = work_tree(repo)
    absolute = Path(os.path.abspath(Path(cwd, path))).resolve()
    try:
        rel = absolute.relative_to(root)
    except ValueError as exc:
        raise NotARepoError(f"Path is outside the repository work tree: {absolute}") from exc
    posix = PurePosixPath(*rel.parts).as_posix()
    return "" if posix == "." else posix
