"""The index (staging area): add, remove (unstage), discard, diff."""

from __future__ import annotations

import git

from pygitc.core.repo import has_commits, run, staged_paths
from pygitc.errors import InvalidUsageError


def add(repo: git.Repo, paths: tuple[str, ...], *, all_: bool) -> list[str]:
    if all_ and paths:
        raise InvalidUsageError("Give paths or -a/--all, not both.")
    if not all_ and not paths:
        raise InvalidUsageError("Nothing to stage: give paths or -a/--all.")
    if all_:
        run(repo, "add", "-A")
    else:
        run(repo, "add", "--", *paths)
    return staged_paths(repo)


def remove(repo: git.Repo, paths: tuple[str, ...]) -> list[str]:
    if has_commits(repo):
        run(repo, "restore", "--staged", "--", *paths)
    else:
        run(repo, "rm", "-q", "--cached", "-r", "--", *paths)
    return staged_paths(repo)


def discard(repo: git.Repo, paths: tuple[str, ...]) -> None:
    run(repo, "restore", "--", *paths)


def diff(repo: git.Repo, *, staged: bool, paths: tuple[str, ...]) -> str:
    args = ["diff"]
    if staged:
        args.append("--cached")
    return run(repo, *args, "--", *paths)
