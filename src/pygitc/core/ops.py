"""Multi-step operations with one shared vocabulary: start, status, continue, skip, abort.

Applies to ``merge``, ``rebase`` and ``cherry-pick``. Conflicts are not errors: ``start`` and
``continue`` return ``{"state": "conflict", "conflicts": [...]}`` and the CLI exits 1 with
instructions.
"""

from __future__ import annotations

from typing import Any, Literal

import git
from git.exc import GitCommandError

from pygitc.core.repo import operation_in_progress, run
from pygitc.errors import InvalidUsageError

Op = Literal["merge", "rebase", "cherry-pick"]
NO_EDITOR = ("-c", "core.editor=true")


def conflicts(repo: git.Repo) -> list[str]:
    out = run(repo, "diff", "--name-only", "--diff-filter=U", "-z")
    return [p for p in out.split("\0") if p]


def status(repo: git.Repo, op: Op) -> dict[str, Any]:
    current = operation_in_progress(repo)
    active = current == op
    return {
        "operation": op,
        "in_progress": active,
        "other_operation": current if current and not active else None,
        "conflicts": conflicts(repo) if active else [],
    }


def _result(repo: git.Repo, op: Op) -> dict[str, Any]:
    st = status(repo, op)
    state = "conflict" if st["in_progress"] else "done"
    return {"operation": op, "state": state, "conflicts": st["conflicts"], "head": _head(repo)}


def _head(repo: git.Repo) -> str | None:
    try:
        return repo.head.commit.hexsha
    except ValueError:
        return None


def _run_tolerating_conflict(repo: git.Repo, op: Op, *args: str) -> dict[str, Any]:
    try:
        run(repo, *args)
    except GitCommandError:
        if operation_in_progress(repo) != op:
            raise
    return _result(repo, op)


def start_merge(
    repo: git.Repo, branch: str, *, strategy: str | None, no_ff: bool, squash: bool
) -> dict[str, Any]:
    args = [*NO_EDITOR, "merge", "--no-edit"]
    if strategy:
        args += ["-s", strategy]
    if no_ff:
        args.append("--no-ff")
    if squash:
        args.append("--squash")
    return _run_tolerating_conflict(repo, "merge", *args, branch)


def start_rebase(repo: git.Repo, onto: str) -> dict[str, Any]:
    return _run_tolerating_conflict(repo, "rebase", *NO_EDITOR, "rebase", onto)


def start_cherry_pick(repo: git.Repo, shas: tuple[str, ...], *, no_commit: bool) -> dict[str, Any]:
    args = [*NO_EDITOR, "cherry-pick"]
    if no_commit:
        args.append("--no-commit")
    return _run_tolerating_conflict(repo, "cherry-pick", *args, *shas)


def _require(repo: git.Repo, op: Op) -> None:
    if operation_in_progress(repo) != op:
        raise InvalidUsageError(f"No {op} is in progress.")


def continue_(repo: git.Repo, op: Op) -> dict[str, Any]:
    _require(repo, op)
    remaining = conflicts(repo)
    if remaining:
        raise InvalidUsageError(
            f"Unresolved conflicts: {', '.join(remaining)}",
            hint="Edit the files, stage them with `pygitc stage add <paths>`, then continue.",
        )
    if op == "merge":
        return _run_tolerating_conflict(repo, op, *NO_EDITOR, "commit", "--no-edit", "-q")
    return _run_tolerating_conflict(repo, op, *NO_EDITOR, op, "--continue")


def skip(repo: git.Repo, op: Op) -> dict[str, Any]:
    if op == "merge":
        raise InvalidUsageError("A merge cannot skip commits; use `pygitc merge abort`.")
    _require(repo, op)
    return _run_tolerating_conflict(repo, op, *NO_EDITOR, op, "--skip")


def abort(repo: git.Repo, op: Op) -> dict[str, Any]:
    _require(repo, op)
    run(repo, op, "--abort")
    return {"operation": op, "state": "aborted", "head": _head(repo)}
