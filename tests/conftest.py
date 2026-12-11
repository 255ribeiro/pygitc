"""Shared fixtures: isolated git config, throw-away repositories, a CLI runner.

Every test gets its own global git config (no user settings leak in), and remotes are
local bare repositories: the suite never touches the network.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner, Result

from pygitc.cli import cli


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False, encoding="utf-8"
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed:\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def commit_file(repo: Path, rel: str, content: str, message: str | None = None) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    git(repo, "add", "--", rel)
    git(repo, "commit", "-q", "-m", message or f"update {rel}")


@pytest.fixture(autouse=True)
def isolated_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path_factory.mktemp("home")
    cfg = home / "gitconfig"
    cfg.write_text(
        "[user]\n\tname = Test User\n\temail = test@example.com\n"
        "[init]\n\tdefaultBranch = main\n"
        '[protocol "file"]\n\tallow = always\n'
        "[core]\n\tautocrlf = false\n"
        "[advice]\n\tdetachedHead = false\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("NO_COLOR", "1")
    for var in ("PYGITC_REPO", "PYGITC_YES", "PYGITC_INTERACTIVE", "GIT_DIR", "GIT_WORK_TREE"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder no repository search can escape from."""
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    return ws


@pytest.fixture
def parent(workspace: Path) -> Path:
    """A repository with one commit (README.md)."""
    repo = workspace / "parent"
    repo.mkdir()
    git(repo, "init", "-q")
    commit_file(repo, "README.md", "# parent\n", "initial commit")
    return repo


@pytest.fixture
def bare_remote(workspace: Path) -> Path:
    """An empty bare repository usable as a remote URL."""
    path = workspace / "remote-empty.git"
    git(workspace, "init", "-q", "--bare", str(path))
    return path


@pytest.fixture
def lib_remote(workspace: Path) -> Path:
    """A bare repository with two commits on main (lib.txt)."""
    src = workspace / "lib-src"
    src.mkdir()
    git(src, "init", "-q")
    commit_file(src, "lib.txt", "v1\n", "lib v1")
    commit_file(src, "lib.txt", "v2\n", "lib v2")
    path = workspace / "lib.git"
    git(workspace, "clone", "-q", "--bare", str(src), str(path))
    return path


@pytest.fixture
def tracked_folder(parent: Path) -> Path:
    """``parent`` with ``libs/foo`` tracked across 3 commits, plus untracked and ignored files."""
    for i in range(1, 4):
        commit_file(parent, f"libs/foo/file{i}.txt", f"content {i}\n", f"foo {i}")
    commit_file(parent, ".gitignore", "*.log\n", "ignore logs")
    (parent / "libs/foo/notes.tmp").write_text("untracked\n", encoding="utf-8")
    (parent / "libs/foo/build.log").write_text("ignored\n", encoding="utf-8")
    return parent


@dataclass
class Cli:
    monkeypatch: pytest.MonkeyPatch

    def __call__(
        self,
        *args: str,
        cwd: Path,
        input: str | None = None,
        interactive: bool = False,
    ) -> Result:
        self.monkeypatch.chdir(cwd)
        self.monkeypatch.setenv("PYGITC_INTERACTIVE", "1" if interactive else "0")
        return CliRunner().invoke(cli, list(args), input=input, catch_exceptions=False)


@pytest.fixture
def run_cli(monkeypatch: pytest.MonkeyPatch) -> Cli:
    return Cli(monkeypatch)


def snapshot(root: Path) -> dict[str, Any]:
    """Everything a no-op must leave identical: files, refs, index, status, git extras."""
    files: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if ".git" in rel.parts:
            continue
        files[rel.as_posix()] = hashlib.sha1(p.read_bytes()).hexdigest() if p.is_file() else "<dir>"
    gd = root / ".git"
    return {
        "files": files,
        "refs": git(root, "for-each-ref", "--format=%(refname) %(objectname)"),
        "index": git(root, "ls-files", "-s"),
        "status": git(root, "status", "--porcelain", "--ignored"),
        "modules": sorted(p.name for p in (gd / "modules").glob("**/*") if p.is_dir())
        if (gd / "modules").exists()
        else [],
        "pygitc_tmp": sorted(str(p) for p in (gd / "pygitc").glob("tmp-*"))
        if (gd / "pygitc").exists()
        else [],
        "config": git(root, "config", "--local", "--list"),
    }


Snapshot = Callable[[Path], dict[str, Any]]
