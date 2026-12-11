"""Reading and writing ``.gitmodules`` through ``git config -f`` (the reference parser)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import git
from git.exc import GitCommandError

from pygitc.core.repo import run, work_tree


@dataclass
class GitmodulesEntry:
    name: str
    path: str | None = None
    url: str | None = None
    branch: str | None = None


def _parse(raw: str) -> list[GitmodulesEntry]:
    entries: dict[str, GitmodulesEntry] = {}
    for record in raw.split("\0"):
        if not record:
            continue
        key, _, value = record.partition("\n")
        if not key.startswith("submodule."):
            continue
        name, _, attr = key[len("submodule.") :].rpartition(".")
        entry = entries.setdefault(name, GitmodulesEntry(name))
        if attr == "path":
            entry.path = value
        elif attr == "url":
            entry.url = value
        elif attr == "branch":
            entry.branch = value
    return list(entries.values())


def read(repo: git.Repo, ref: str | None = None) -> list[GitmodulesEntry]:
    """Entries of ``.gitmodules`` in the work tree, or at ``ref`` when given."""
    try:
        if ref:
            raw = run(repo, "config", "-z", "--blob", f"{ref}:.gitmodules", "--list")
        else:
            if not (work_tree(repo) / ".gitmodules").exists():
                return []
            raw = run(repo, "config", "-z", "-f", ".gitmodules", "--list")
    except GitCommandError:
        return []
    return _parse(raw)


def find_by_path(entries: list[GitmodulesEntry], path: str) -> GitmodulesEntry | None:
    return next((e for e in entries if e.path == path), None)


def find_by_name(entries: list[GitmodulesEntry], name: str) -> GitmodulesEntry | None:
    return next((e for e in entries if e.name == name), None)


def set_value(repo: git.Repo, name: str, key: str, value: str) -> None:
    run(repo, "config", "-f", ".gitmodules", f"submodule.{name}.{key}", value)


def unset_value(repo: git.Repo, name: str, key: str) -> None:
    try:
        run(repo, "config", "-f", ".gitmodules", "--unset", f"submodule.{name}.{key}")
    except GitCommandError as exc:
        if exc.status != 5:  # 5 = key did not exist
            raise


def get_value(repo: git.Repo, name: str, key: str) -> str | None:
    try:
        return run(repo, "config", "-f", ".gitmodules", "--get", f"submodule.{name}.{key}") or None
    except GitCommandError:
        return None


def exists_at(repo: git.Repo, ref: str) -> bool:
    try:
        run(repo, "cat-file", "-e", f"{ref}:.gitmodules")
    except GitCommandError:
        return False
    return True


def path_of(repo: git.Repo) -> Path:
    return work_tree(repo) / ".gitmodules"
