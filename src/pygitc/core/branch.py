"""Branches: list, create, delete, rename, switch."""

from __future__ import annotations

from typing import Any

import git

from pygitc.core.repo import run
from pygitc.errors import InvalidUsageError


def current_branch(repo: git.Repo) -> str | None:
    try:
        return repo.active_branch.name
    except TypeError:
        return None


def list_branches(
    repo: git.Repo, *, remote: bool = False, all_: bool = False
) -> list[dict[str, Any]]:
    fmt = "%(refname)%00%(refname:short)%00%(objectname:short)%00%(upstream:short)%00%(HEAD)"
    refs: list[str] = []
    if not remote or all_:
        refs.append("refs/heads")
    if remote or all_:
        refs.append("refs/remotes")
    out = run(repo, "for-each-ref", f"--format={fmt}", *refs)
    result = []
    for line in out.splitlines():
        full, short, sha, upstream, head = line.split("\0")
        if full.endswith("/HEAD"):
            continue
        result.append(
            {
                "name": short,
                "remote": full.startswith("refs/remotes/"),
                "current": head == "*",
                "sha": sha,
                "upstream": upstream or None,
            }
        )
    return result


def create(repo: git.Repo, name: str, *, from_ref: str | None, switch: bool) -> dict[str, Any]:
    if switch:
        run(repo, "switch", "-q", "-c", name, *([from_ref] if from_ref else []))
    else:
        run(repo, "branch", name, *([from_ref] if from_ref else []))
    return {"name": name, "from": from_ref or "HEAD", "switched": switch}


def delete(repo: git.Repo, name: str, *, force: bool) -> dict[str, Any]:
    if name == current_branch(repo):
        raise InvalidUsageError(
            f"Cannot delete the current branch '{name}'.", hint="Switch to another branch first."
        )
    run(repo, "branch", "-D" if force else "-d", name)
    return {"name": name, "forced": force}


def rename(repo: git.Repo, old: str, new: str, *, force: bool) -> dict[str, Any]:
    run(repo, "branch", "-M" if force else "-m", old, new)
    return {"old": old, "new": new}


def switch(repo: git.Repo, name: str, *, create: bool) -> dict[str, Any]:
    run(repo, "switch", "-q", *(["-c"] if create else []), name)
    return {"name": name, "created": create}
