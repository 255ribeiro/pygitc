"""Remotes: add, remove, list, fetch, push, pull."""

from __future__ import annotations

from typing import Any

import git

from pygitc.core.branch import current_branch
from pygitc.core.repo import run
from pygitc.errors import InvalidUsageError


def add(repo: git.Repo, name: str, url: str) -> dict[str, Any]:
    run(repo, "remote", "add", name, url)
    return {"name": name, "url": url}


def remove(repo: git.Repo, name: str) -> dict[str, Any]:
    run(repo, "remote", "remove", name)
    return {"name": name}


def list_remotes(repo: git.Repo) -> list[dict[str, Any]]:
    result = []
    for r in repo.remotes:
        urls = list(r.urls)
        push_url: str | None
        try:
            push_url = run(repo, "remote", "get-url", "--push", r.name)
        except git.GitCommandError:
            push_url = urls[0] if urls else None
        result.append({"name": r.name, "url": urls[0] if urls else None, "push_url": push_url})
    return result


def fetch(repo: git.Repo, name: str | None, *, all_: bool, prune: bool) -> dict[str, Any]:
    args = ["fetch", "-q"]
    if prune:
        args.append("--prune")
    if all_:
        args.append("--all")
    elif name:
        args.append(name)
    run(repo, *args)
    return {"remote": "all" if all_ else (name or "default"), "prune": prune}


def _branch(repo: git.Repo, branch: str | None) -> str:
    b = branch or current_branch(repo)
    if not b:
        raise InvalidUsageError("HEAD is detached: pass -b/--branch.")
    return b


def push(
    repo: git.Repo,
    name: str | None,
    *,
    branch: str | None,
    force: bool,
    set_upstream: bool,
    tags: bool,
) -> dict[str, Any]:
    remote = name or "origin"
    b = _branch(repo, branch)
    args = ["push", "--porcelain"]
    if force:
        args.append("--force-with-lease")
    if set_upstream:
        args.append("--set-upstream")
    if tags:
        args.append("--follow-tags")
    run(repo, *args, remote, b)
    return {"remote": remote, "branch": b, "force": force}


def pull(repo: git.Repo, name: str | None, *, branch: str | None, rebase: bool) -> dict[str, Any]:
    args = ["pull", "-q", "--rebase" if rebase else "--no-rebase"]
    if name:
        args.append(name)
        if branch:
            args.append(branch)
    elif branch:
        args += ["origin", branch]
    before = repo.head.commit.hexsha
    run(repo, *args)
    return {"from": before, "to": repo.head.commit.hexsha, "rebase": rebase}
