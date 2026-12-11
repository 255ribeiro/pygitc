"""``init`` and ``clone``: the two commands that work without an existing repository."""

from __future__ import annotations

from pathlib import Path

import git

from pygitc.core.repo import run_in


def init(path: Path, *, bare: bool = False, initial_branch: str | None = None) -> dict[str, object]:
    path.mkdir(parents=True, exist_ok=True)
    existed = (path / ".git").exists() or (bare and (path / "HEAD").exists())
    args = ["init", "-q"]
    if bare:
        args.append("--bare")
    if initial_branch:
        args += ["-b", initial_branch]
    run_in(path, *args, str(path))
    return {"path": str(path.resolve()), "bare": bare, "reinitialized": existed}


def clone(
    url: str,
    dest: Path | None,
    cwd: Path,
    *,
    depth: int | None = None,
    branch: str | None = None,
    recursive: bool = False,
) -> dict[str, object]:
    args = ["clone", "-q"]
    if depth:
        args += ["--depth", str(depth)]
    if branch:
        args += ["--branch", branch]
    if recursive:
        args.append("--recurse-submodules")
    args += ["--", url]
    if dest is not None:
        args.append(str(dest))
    run_in(cwd, *args)
    target = dest if dest is not None else cwd / _humanish(url)
    with git.Repo(target) as repo:
        branch = None if repo.head.is_detached else repo.active_branch.name
    return {"path": str(Path(target).resolve()), "url": url, "branch": branch}


def _humanish(url: str) -> str:
    """The folder name git derives from a URL: ``.../foo.git`` -> ``foo``."""
    tail = url.rstrip("/\\").replace("\\", "/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    return tail[:-4] if tail.endswith(".git") else tail
