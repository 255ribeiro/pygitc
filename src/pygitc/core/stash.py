"""The stash: create, list, show, apply, pop, delete."""

from __future__ import annotations

from typing import Any

import git

from pygitc.core.repo import run
from pygitc.errors import InvalidUsageError


def _ref(n: int | None) -> list[str]:
    return [] if n is None else [f"stash@{{{n}}}"]


def create(repo: git.Repo, *, message: str | None, include_untracked: bool) -> dict[str, Any]:
    if not repo.is_dirty(untracked_files=include_untracked):
        raise InvalidUsageError("Nothing to stash: the working tree is clean.")
    args = ["stash", "push", "-q"]
    if message:
        args += ["-m", message]
    if include_untracked:
        args.append("--include-untracked")
    run(repo, *args)
    return list_stashes(repo)[0]


def list_stashes(repo: git.Repo) -> list[dict[str, Any]]:
    out = run(repo, "stash", "list", "--format=%gd%x00%H%x00%gs")
    result = []
    for line in out.splitlines():
        ref, sha, subject = line.split("\0")
        index = int(ref[ref.index("{") + 1 : -1])
        result.append({"index": index, "ref": ref, "sha": sha, "message": subject})
    return result


def show(repo: git.Repo, n: int | None) -> str:
    return run(repo, "stash", "show", "-p", "--include-untracked", *_ref(n))


def apply(repo: git.Repo, n: int | None, *, index: bool, pop: bool) -> dict[str, Any]:
    args = ["stash", "pop" if pop else "apply", "-q"]
    if index:
        args.append("--index")
    run(repo, *args, *_ref(n))
    return {"index": n or 0, "popped": pop}


def delete(repo: git.Repo, n: int | None) -> dict[str, Any]:
    run(repo, "stash", "drop", "-q", *_ref(n))
    return {"index": n or 0}
