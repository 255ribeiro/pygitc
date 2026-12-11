"""Simple submodule actions that need no transactional plan."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import git

from pygitc.core.repo import run, staged_paths, work_tree
from pygitc.core.submodule import gitmodules
from pygitc.core.submodule.inspect import find_submodule, list_submodules
from pygitc.errors import DirtyTreeError, InvalidUsageError


def update(
    repo: git.Repo,
    paths: tuple[str, ...],
    *,
    init: bool,
    recursive: bool,
    remote: bool,
    jobs: int | None,
    depth: int | None,
) -> list[dict[str, Any]]:
    args = ["submodule", "update"]
    if init:
        args.append("--init")
    if recursive:
        args.append("--recursive")
    if remote:
        args.append("--remote")
    if jobs:
        args += ["--jobs", str(jobs)]
    if depth:
        args += ["--depth", str(depth)]
    run(repo, *args, "--", *paths)
    return [s.to_dict() for s in list_submodules(repo) if not paths or s.path in paths]


def sync(repo: git.Repo, paths: tuple[str, ...], *, recursive: bool) -> None:
    run(repo, "submodule", "sync", "-q", *(["--recursive"] if recursive else []), "--", *paths)


def absorb(repo: git.Repo, paths: tuple[str, ...]) -> None:
    run(repo, "submodule", "absorbgitdirs", "--", *paths)


def _commit_gitmodules(repo: git.Repo, message: str, commit: bool) -> bool:
    run(repo, "add", ".gitmodules")
    if not commit:
        return False
    others = [p for p in staged_paths(repo) if p != ".gitmodules"]
    if others:
        raise DirtyTreeError(
            "Other changes are staged; refusing to commit them together.",
            hint="Use --no-commit, or commit/unstage the other changes first.",
        )
    run(repo, "commit", "-q", "-m", message, "--", ".gitmodules")
    return True


def get_branch(repo: git.Repo, rel: str) -> str | None:
    sub = find_submodule(repo, rel)
    return gitmodules.get_value(repo, sub.name, "branch")


def set_branch(repo: git.Repo, rel: str, branch: str | None, *, commit: bool) -> dict[str, Any]:
    sub = find_submodule(repo, rel)
    if branch is None:
        gitmodules.unset_value(repo, sub.name, "branch")
        msg = f"Stop tracking a branch in submodule {sub.name}"
    else:
        gitmodules.set_value(repo, sub.name, "branch", branch)
        msg = f"Track branch {branch} in submodule {sub.name}"
    committed = _commit_gitmodules(repo, msg, commit)
    return {"name": sub.name, "path": sub.path, "branch": branch, "committed": committed}


def foreach(
    repo: git.Repo,
    command: tuple[str, ...],
    *,
    recursive: bool,
    on_enter: Callable[[str], None],
    prefix: str = "",
) -> list[dict[str, Any]]:
    """Run ``command`` in every initialized submodule. Returns one result per submodule."""
    if not command:
        raise InvalidUsageError("Give a command after --, e.g. pygitc subm foreach -- git status")
    results: list[dict[str, Any]] = []
    root = work_tree(repo)
    for sub in list_submodules(repo):
        path = root / sub.path
        if not (path / ".git").exists():
            continue
        display = f"{prefix}{sub.path}"
        on_enter(display)
        env = {**os.environ, "PYGITC_SM_NAME": sub.name, "PYGITC_SM_PATH": display}
        try:
            proc = subprocess.run(list(command), cwd=path, env=env, check=False)
            code = proc.returncode
        except FileNotFoundError:
            code = 127
        results.append({"path": display, "name": sub.name, "exit_code": code})
        if recursive:
            with git.Repo(path) as nested:
                results += foreach(
                    nested, command, recursive=True, on_enter=on_enter, prefix=display + "/"
                )
    return results


def submodule_path(repo: git.Repo, rel: str) -> Path:
    return work_tree(repo) / rel
