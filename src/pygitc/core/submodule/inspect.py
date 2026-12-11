"""Read-only inspection: what is at a path, which submodules exist and in what state."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Any

import git
from git.exc import GitCommandError

from pygitc.core.repo import run, run_in, work_tree
from pygitc.core.submodule import gitmodules
from pygitc.core.submodule.models import PathInfo, PathState, SubmoduleInfo
from pygitc.errors import InvalidUsageError
from pygitc.fsutil import is_empty_dir


def gitlinks(repo: git.Repo) -> dict[str, str]:
    """``{path: sha}`` for every gitlink (mode 160000) in the index."""
    out = run(repo, "ls-files", "-s", "-z")
    links: dict[str, str] = {}
    for record in out.split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        mode, sha, _stage = meta.split(" ")
        if mode == "160000":
            links[path] = sha
    return links


def _ls(repo: git.Repo, *args: str) -> list[str]:
    out = run(repo, "ls-files", "-z", *args)
    return [p for p in out.split("\0") if p]


def validate_target(repo: git.Repo, rel: str) -> None:
    """Reject paths that can never become a submodule."""
    parts = PurePosixPath(rel).parts
    if not rel:
        raise InvalidUsageError("The submodule path cannot be the repository root.")
    if ".git" in parts:
        raise InvalidUsageError(f"The submodule path cannot be inside .git: {rel}")
    for link in gitlinks(repo):
        if rel.startswith(link + "/"):
            raise InvalidUsageError(
                f"'{rel}' is inside the existing submodule '{link}'.",
                hint=f"Run the command inside that submodule instead: pygitc -r {link} subm add ...",
            )


def detect_path_state(repo: git.Repo, rel: str) -> PathInfo:
    root = work_tree(repo)
    abs_path = root / Path(*PurePosixPath(rel).parts)
    info = PathInfo(rel=rel, abs=abs_path, state=PathState.MISSING)

    if rel in gitlinks(repo) or gitmodules.find_by_path(gitmodules.read(repo), rel):
        info.state = PathState.ALREADY_SUBMODULE
        return info
    if not abs_path.exists() and not abs_path.is_symlink():
        info.state = PathState.MISSING
        return info
    if not abs_path.is_dir():
        info.state = PathState.IS_FILE
        return info

    info.tracked = _ls(repo, "--", rel)
    if (abs_path / ".git").exists():
        info.state = PathState.NESTED_REPO
        try:
            info.nested_origin = run_in(abs_path, "remote", "get-url", "origin") or None
        except GitCommandError:
            info.nested_origin = None
        return info
    if is_empty_dir(abs_path):
        info.state = PathState.EMPTY_DIR
        return info

    info.untracked = _ls(repo, "--others", "--exclude-standard", "--directory", "--", rel)
    info.ignored = _ls(
        repo, "--others", "--ignored", "--exclude-standard", "--directory", "--", rel
    )
    if info.tracked:
        info.state = PathState.TRACKED_DIR
    elif info.untracked:
        info.state = PathState.UNTRACKED_DIR
    elif info.ignored:
        info.state = PathState.IGNORED_DIR
    else:
        info.state = PathState.UNTRACKED_DIR  # only empty sub-folders
    return info


# ------------------------------------------------------------------ listing


def _config_url(repo: git.Repo, name: str) -> str | None:
    try:
        return run(repo, "config", "--get", f"submodule.{name}.url") or None
    except GitCommandError:
        return None


# Submodules are queried with short-lived git processes, never with ``git.Repo`` objects:
# GitPython keeps ``cat-file`` helper processes alive whose working directory is inside the
# submodule, and on Windows a process's working directory cannot be deleted.


def is_checked_out(path: Path) -> bool:
    return (path / ".git").exists()


def sub_head(path: Path) -> str | None:
    if not is_checked_out(path):
        return None
    try:
        return run_in(path, "rev-parse", "--verify", "-q", "HEAD") or None
    except GitCommandError:
        return None


def sub_changes(path: Path, *, untracked: bool = True) -> list[str]:
    if not is_checked_out(path):
        return []
    mode = "--untracked-files=normal" if untracked else "--untracked-files=no"
    out = run_in(path, "status", "--porcelain", mode)
    return [line for line in out.splitlines() if line.strip()]


def sub_branch(path: Path) -> str | None:
    try:
        return run_in(path, "branch", "--show-current") or None
    except GitCommandError:
        return None


def is_local_only_url(url: str | None, path: str) -> bool:
    return url in {f"./{path}", path}


def list_submodules(repo: git.Repo) -> list[SubmoduleInfo]:
    root = work_tree(repo)
    links = gitlinks(repo)
    entries = gitmodules.read(repo)
    seen: set[str] = set()
    result: list[SubmoduleInfo] = []

    for e in entries:
        path = e.path or e.name
        seen.add(path)
        recorded = links.get(path)
        head = sub_head(root / path)
        dirty = bool(head) and bool(sub_changes(root / path))
        config_url = _config_url(repo, e.name)

        if recorded is None:
            state = "missing"
        elif head is None:
            state = "uninitialized"
        elif head != recorded:
            state = "modified"
        elif dirty:
            state = "dirty"
        elif config_url and e.url and config_url != e.url and not e.url.startswith("."):
            state = "out-of-sync"
        elif is_local_only_url(e.url, path):
            state = "local-only-url"
        else:
            state = "ok"
        result.append(
            SubmoduleInfo(
                name=e.name,
                path=path,
                url=e.url,
                branch=e.branch,
                recorded_sha=recorded,
                head_sha=head,
                config_url=config_url,
                dirty=dirty,
                state=state,
            )
        )

    for path, sha in links.items():
        if path in seen:
            continue
        result.append(
            SubmoduleInfo(path, path, None, None, sha, None, None, False, "no-gitmodules-entry")
        )
    return sorted(result, key=lambda s: s.path)


def find_submodule(repo: git.Repo, rel: str) -> SubmoduleInfo:
    for s in list_submodules(repo):
        if s.path == rel or s.name == rel:
            return s
    raise InvalidUsageError(
        f"No submodule at '{rel}'.", hint="Run `pygitc subm list` to see the submodules."
    )


def detailed_status(repo: git.Repo, info: SubmoduleInfo) -> dict[str, Any]:
    """Extra details for ``subm status``: changed files and ahead/behind."""
    data = info.to_dict()
    data.update(changed_files=[], ahead=None, behind=None, current_branch=None)
    path = work_tree(repo) / info.path
    if sub_head(path) is None:
        return data
    data["changed_files"] = sub_changes(path)
    data["current_branch"] = sub_branch(path)  # None = detached HEAD, normal for submodules
    branch = info.branch or data["current_branch"]
    if branch:
        upstream = f"origin/{branch}"
        try:
            counts = run_in(path, "rev-list", "--left-right", "--count", f"HEAD...{upstream}")
            ahead, behind = (int(x) for x in counts.split())
            data["ahead"], data["behind"] = ahead, behind
        except GitCommandError:
            pass
    return data
