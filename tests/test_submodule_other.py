"""``subm list|status|update|sync|absorb|foreach|remove|url|branch``."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pygitc.errors import ExitCode
from tests.conftest import Cli, commit_file, git


@pytest.fixture
def with_sub(parent: Path, lib_remote: Path, run_cli: Cli) -> Path:
    r = run_cli("subm", "add", "libs/lib", "-u", str(lib_remote), "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    return parent


def test_list_and_status(with_sub: Path, run_cli: Cli) -> None:
    r = run_cli("--json", "subm", "list", cwd=with_sub)
    rows = json.loads(r.stdout)
    assert [(x["path"], x["state"]) for x in rows] == [("libs/lib", "ok")]
    (with_sub / "libs/lib/lib.txt").write_text("changed\n")
    rows = json.loads(run_cli("--json", "subm", "status", cwd=with_sub).stdout)
    assert rows[0]["state"] == "dirty"
    assert rows[0]["changed_files"]
    human = run_cli("subm", "status", "libs/lib", cwd=with_sub)
    assert "uncommitted changes inside" in human.output


def test_list_empty(parent: Path, run_cli: Cli) -> None:
    assert "No submodules" in run_cli("subm", "list", cwd=parent).output


def test_list_alias_ls(with_sub: Path, run_cli: Cli) -> None:
    assert "libs/lib" in run_cli("subm", "ls", cwd=with_sub).output


def test_states_modified_and_uninitialized(with_sub: Path, workspace: Path, run_cli: Cli) -> None:
    git(with_sub / "libs/lib", "checkout", "-q", "HEAD~1")
    rows = json.loads(run_cli("--json", "subm", "list", cwd=with_sub).stdout)
    assert rows[0]["state"] == "modified"
    git(with_sub / "libs/lib", "checkout", "-q", "main")

    clone = workspace / "clone"
    git(workspace, "clone", "-q", str(with_sub), str(clone))
    rows = json.loads(run_cli("--json", "subm", "list", cwd=clone).stdout)
    assert rows[0]["state"] == "uninitialized"
    r = run_cli("subm", "update", "--init", cwd=clone)
    assert r.exit_code == 0, r.output
    rows = json.loads(run_cli("--json", "subm", "list", cwd=clone).stdout)
    assert rows[0]["state"] == "ok"


def test_sync_and_absorb(with_sub: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "sync", cwd=with_sub).exit_code == 0
    assert run_cli("subm", "absorb", cwd=with_sub).exit_code == 0
    assert run_cli("subm", "update", "--dry-run", cwd=with_sub).exit_code == 0


def test_foreach(with_sub: Path, run_cli: Cli) -> None:
    ok = run_cli(
        "--json", "subm", "foreach", "--", sys.executable, "-c", "print('hi')", cwd=with_sub
    )
    assert ok.exit_code == 0, ok.output
    assert json.loads(ok.stdout) == [{"path": "libs/lib", "name": "libs/lib", "exit_code": 0}]
    bad = run_cli(
        "subm", "foreach", "--", sys.executable, "-c", "import sys; sys.exit(3)", cwd=with_sub
    )
    assert bad.exit_code == 1
    assert "failed in: libs/lib" in bad.output


def test_branch_set_get_unset(with_sub: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "branch", "set", "libs/lib", "main", cwd=with_sub).exit_code == 0
    assert run_cli("subm", "branch", "get", "libs/lib", cwd=with_sub).output.strip() == "main"
    assert git(with_sub, "log", "-1", "--format=%s") == "Track branch main in submodule libs/lib"
    assert run_cli("subm", "branch", "unset", "libs/lib", cwd=with_sub).exit_code == 0
    assert run_cli("subm", "branch", "get", "libs/lib", cwd=with_sub).output.strip() == "(none)"


def test_url_set_with_push_fixes_local_only(parent: Path, bare_remote: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "add", "mine", "-y", cwd=parent).exit_code == 0
    rows = json.loads(run_cli("--json", "subm", "list", cwd=parent).stdout)
    assert rows[0]["state"] == "local-only-url"
    r = run_cli("subm", "url", "set", "mine", str(bare_remote), "--push", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert git(bare_remote, "rev-list", "--count", "main") == "1"
    assert run_cli("subm", "url", "get", "mine", cwd=parent).output.strip() == str(bare_remote)
    assert git(parent / "mine", "remote", "get-url", "origin") == str(bare_remote)
    rows = json.loads(run_cli("--json", "subm", "list", cwd=parent).stdout)
    assert rows[0]["state"] == "ok"
    assert git(parent, "status", "--porcelain") == ""


def test_remove(with_sub: Path, run_cli: Cli) -> None:
    r = run_cli("subm", "remove", "libs/lib", "-y", cwd=with_sub)
    assert r.exit_code == 0, r.output
    assert not (with_sub / ".gitmodules").exists()
    assert git(with_sub, "ls-files", "libs/lib") == ""
    assert not (with_sub / "libs/lib").exists()
    assert not (with_sub / ".git/modules/libs/lib").exists()
    saved = list((with_sub / ".git/pygitc/removed-modules").iterdir())
    assert len(saved) == 1, "module git dir kept as backup"
    assert git(with_sub, "log", "-1", "--format=%s") == "Remove submodule libs/lib"
    assert git(with_sub, "status", "--porcelain") == ""


def test_remove_keep_files(with_sub: Path, run_cli: Cli) -> None:
    r = run_cli("subm", "rm", "libs/lib", "--keep-files", "--drop-backup", "-y", cwd=with_sub)
    assert r.exit_code == 0, r.output
    assert git(with_sub, "ls-files", "libs/lib") == "libs/lib/lib.txt"
    assert (with_sub / "libs/lib/lib.txt").read_text() == "v2\n"
    assert not (with_sub / "libs/lib/.git").exists()
    assert not (with_sub / ".git/pygitc/removed-modules").exists()
    assert git(with_sub, "status", "--porcelain") == ""


def test_remove_dirty_needs_force(with_sub: Path, run_cli: Cli) -> None:
    (with_sub / "libs/lib/lib.txt").write_text("local edit\n")
    r = run_cli("subm", "remove", "libs/lib", "-y", cwd=with_sub)
    assert r.exit_code == ExitCode.DIRTY
    r = run_cli("subm", "remove", "libs/lib", "-f", "-y", cwd=with_sub)
    assert r.exit_code == 0, r.output


def test_remove_keeps_other_submodules(with_sub: Path, lib_remote: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "add", "other", "-u", str(lib_remote), "-y", cwd=with_sub).exit_code == 0
    assert run_cli("subm", "remove", "libs/lib", "-y", cwd=with_sub).exit_code == 0
    assert git(with_sub, "config", "-f", ".gitmodules", "submodule.other.path") == "other"


def test_remove_unknown(parent: Path, run_cli: Cli) -> None:
    r = run_cli("subm", "remove", "nope", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE


@pytest.mark.needs_subtree
def test_convert_then_remove_keep_files_roundtrip(tracked_folder: Path, run_cli: Cli) -> None:
    """tracked folder -> submodule -> tracked folder again, same content."""
    tree = git(tracked_folder, "rev-parse", "HEAD:libs/foo")
    assert run_cli("subm", "add", "libs/foo", "-y", cwd=tracked_folder).exit_code == 0
    r = run_cli("subm", "remove", "libs/foo", "--keep-files", "-y", cwd=tracked_folder)
    assert r.exit_code == 0, r.output
    assert git(tracked_folder, "rev-parse", "HEAD:libs/foo") == tree
    commit_file(tracked_folder, "after.txt", "ok\n")
