"""git config: get, set, unset, list at a scope."""

from __future__ import annotations

from pathlib import Path

import git
from git.exc import GitCommandError

from pygitc.errors import InvalidUsageError

SCOPES = ("system", "global", "local")


def _runner(repo: git.Repo | None, cwd: Path) -> git.Git:
    return repo.git if repo is not None else git.Git(str(cwd))


def _scope_args(scope: str | None) -> list[str]:
    return [f"--{scope}"] if scope else []


def get(repo: git.Repo | None, cwd: Path, key: str, scope: str | None) -> str | None:
    try:
        out: str = _runner(repo, cwd).execute(["git", "config", *_scope_args(scope), "--get", key])
    except GitCommandError as exc:
        if exc.status == 1:
            return None
        raise
    return out


def set_(repo: git.Repo | None, cwd: Path, key: str, value: str, scope: str | None) -> None:
    _runner(repo, cwd).execute(["git", "config", *_scope_args(scope or "local"), key, value])


def unset(repo: git.Repo | None, cwd: Path, key: str, scope: str | None) -> bool:
    try:
        _runner(repo, cwd).execute(
            ["git", "config", *_scope_args(scope or "local"), "--unset", key]
        )
    except GitCommandError as exc:
        if exc.status == 5:
            return False
        raise
    return True


def list_(repo: git.Repo | None, cwd: Path, scope: str | None) -> dict[str, str]:
    try:
        out: str = _runner(repo, cwd).execute(
            ["git", "config", *_scope_args(scope), "-z", "--list"]
        )
    except GitCommandError as exc:
        if exc.status == 1 or "unable to read" in str(exc.stderr):
            return {}
        raise
    result: dict[str, str] = {}
    for record in out.split("\0"):
        if record:
            key, _, value = record.partition("\n")
            result[key] = value
    return result


def needs_repo(scope: str | None) -> bool:
    if scope is not None and scope not in SCOPES:
        raise InvalidUsageError(f"Unknown scope {scope}")
    return scope in (None, "local")
