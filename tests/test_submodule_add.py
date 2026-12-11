"""``pygitc subm add`` in every path state (plan §3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pygitc.core.submodule import planner, steps
from pygitc.core.submodule.models import Step
from pygitc.errors import ExitCode
from tests.conftest import Cli, commit_file, git, snapshot


def assert_submodule(
    parent: Path, rel: str, *, url: str | None = None, name: str | None = None
) -> None:
    name = name or rel
    entries = git(parent, "ls-files", "-s", "--", rel)
    assert entries.startswith("160000 "), entries
    assert git(parent, "config", "-f", ".gitmodules", f"submodule.{name}.path") == rel
    if url is not None:
        assert git(parent, "config", "-f", ".gitmodules", f"submodule.{name}.url") == url
    assert (parent / ".git" / "modules" / Path(*name.split("/"))).is_dir()
    assert (parent / rel / ".git").is_file(), "gitdir must be absorbed into .git/modules"
    sub_head = git(parent / rel, "rev-parse", "HEAD")
    assert entries.split()[1] == sub_head
    assert git(parent, "status", "--porcelain", "--untracked-files=no") == ""


# ---------------------------------------------------------------- case A: missing / empty


def test_missing_folder_prompt_declined_creates_nothing(
    parent: Path, lib_remote: Path, run_cli: Cli
) -> None:
    before = snapshot(parent)
    r = run_cli(
        "subm", "add", "libs/lib", "-u", str(lib_remote), cwd=parent, input="n\n", interactive=True
    )
    assert r.exit_code == ExitCode.CONFIRMATION
    assert "does not exist. Create it" in r.output
    assert not (parent / "libs").exists()
    assert snapshot(parent) == before


def test_missing_folder_non_interactive_requires_yes(
    parent: Path, lib_remote: Path, run_cli: Cli
) -> None:
    r = run_cli("subm", "add", "libs/lib", "-u", str(lib_remote), cwd=parent)
    assert r.exit_code == ExitCode.CONFIRMATION
    assert not (parent / "libs").exists()


def test_missing_folder_with_url_clones(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    r = run_cli(
        "subm", "add", "libs/lib", "-u", str(lib_remote), cwd=parent, input="y\n", interactive=True
    )
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "libs/lib", url=str(lib_remote))
    assert (parent / "libs/lib/lib.txt").read_text() == "v2\n"
    assert git(parent, "log", "-1", "--format=%s") == "Add submodule libs/lib"


def test_missing_folder_without_url_inits_local_repo(parent: Path, run_cli: Cli) -> None:
    r = run_cli("subm", "add", "newlib", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "local placeholder" in r.output
    assert_submodule(parent, "newlib", url="./newlib")
    assert git(parent / "newlib", "rev-list", "--count", "HEAD") == "1"
    assert git(parent / "newlib", "branch", "--show-current") == "main"


def test_empty_folder_has_no_create_prompt(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    (parent / "vendor").mkdir()
    r = run_cli(
        "subm", "add", "vendor", "-u", str(lib_remote), cwd=parent, input="y\n", interactive=True
    )
    assert r.exit_code == 0, r.output
    assert "does not exist" not in r.output
    assert_submodule(parent, "vendor")


def test_shallow_clone_with_depth_and_branch(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    r = run_cli(
        "subm", "add", "lib", "-u", str(lib_remote), "--depth", "1", "-b", "main", "-y", cwd=parent
    )
    assert r.exit_code == 0, r.output
    assert git(parent / "lib", "rev-list", "--count", "HEAD") == "1"
    assert git(parent, "config", "-f", ".gitmodules", "submodule.lib.branch") == "main"
    assert git(parent, "config", "-f", ".gitmodules", "submodule.lib.shallow") == "true"


def test_custom_name_and_message(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    r = run_cli(
        "subm",
        "add",
        "x/lib",
        "-u",
        str(lib_remote),
        "--name",
        "mylib",
        "-m",
        "vendor lib",
        "-y",
        cwd=parent,
    )
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "x/lib", name="mylib")
    assert git(parent, "log", "-1", "--format=%s") == "vendor lib"


def test_path_relative_to_subfolder_cwd(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    sub = parent / "deps"
    sub.mkdir()
    r = run_cli("-r", str(parent), "subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=sub)
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "deps/lib")


# ---------------------------------------------------------------- case C: tracked folder


@pytest.mark.needs_subtree
def test_tracked_folder_preserves_history(tracked_folder: Path, run_cli: Cli) -> None:
    parent = tracked_folder
    original_tree = git(parent, "rev-parse", "HEAD:libs/foo")
    r = run_cli("subm", "add", "libs/foo", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "libs/foo", url="./libs/foo")
    sub = parent / "libs/foo"
    assert git(sub, "log", "--format=%s").splitlines() == ["foo 3", "foo 2", "foo 1"]
    assert git(sub, "rev-parse", "HEAD^{tree}") == original_tree
    assert git(sub, "branch", "--show-current") == "main"
    # untracked and ignored files were carried over
    assert (sub / "notes.tmp").read_text() == "untracked\n"
    assert (sub / "build.log").read_text() == "ignored\n"
    # the parent no longer tracks the old files, history is intact
    assert git(parent, "ls-files", "libs/foo/file1.txt") == ""
    assert git(parent, "log", "-1", "--format=%s") == "Convert libs/foo into submodule libs/foo"
    assert git(parent, "rev-list", "--count", "HEAD") == "6"
    # temp area and split branch cleaned up, backup ref kept
    assert not list((parent / ".git" / "pygitc").glob("tmp-*"))
    assert "pygitc/split" not in git(parent, "branch", "--list")
    assert git(parent, "for-each-ref", "refs/pygitc/backup/").strip()


def test_tracked_folder_fresh_snapshot(
    tracked_folder: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "has_subtree", lambda: False)
    parent = tracked_folder
    original_tree = git(parent, "rev-parse", "HEAD:libs/foo")
    r = run_cli("subm", "add", "libs/foo", "--fresh", "--drop-backup", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "fresh snapshot" in r.output
    sub = parent / "libs/foo"
    assert git(sub, "log", "--format=%s").splitlines() == ["Initial import of libs/foo"]
    assert git(sub, "rev-parse", "HEAD^{tree}") == original_tree
    assert git(parent, "for-each-ref", "refs/pygitc/backup/") == ""
    assert_submodule(parent, "libs/foo")


def test_tracked_folder_without_subtree_suggests_fresh(
    tracked_folder: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "has_subtree", lambda: False)
    before = snapshot(tracked_folder)
    r = run_cli("subm", "add", "libs/foo", "-y", cwd=tracked_folder)
    assert r.exit_code == ExitCode.GIT_FAILED
    assert "--fresh" in r.output
    assert snapshot(tracked_folder) == before


@pytest.mark.needs_subtree
def test_tracked_folder_pushes_to_empty_remote(
    tracked_folder: Path, bare_remote: Path, run_cli: Cli
) -> None:
    r = run_cli("subm", "add", "libs/foo", "-u", str(bare_remote), "-y", cwd=tracked_folder)
    assert r.exit_code == 0, r.output
    assert git(bare_remote, "rev-list", "--count", "main") == "3"
    assert git(tracked_folder / "libs/foo", "remote", "get-url", "origin") == str(bare_remote)
    assert_submodule(tracked_folder, "libs/foo", url=str(bare_remote))


@pytest.mark.needs_subtree
def test_tracked_folder_no_push(tracked_folder: Path, bare_remote: Path, run_cli: Cli) -> None:
    r = run_cli(
        "subm", "add", "libs/foo", "-u", str(bare_remote), "--no-push", "-y", cwd=tracked_folder
    )
    assert r.exit_code == 0, r.output
    assert git(bare_remote, "for-each-ref") == ""


def test_push_to_non_empty_remote_is_refused(
    tracked_folder: Path, lib_remote: Path, run_cli: Cli
) -> None:
    r = run_cli(
        "subm", "add", "libs/foo", "-u", str(lib_remote), "--push", "-y", cwd=tracked_folder
    )
    assert r.exit_code == ExitCode.USAGE
    assert "already has commits" in r.output


# ---------------------------------------------------------------- case B: nested repository


def test_nested_repo_is_adopted(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    nested = parent / "ext"
    git(parent, "clone", "-q", str(lib_remote), "ext")
    head = git(nested, "rev-parse", "HEAD")
    r = run_cli("subm", "add", "ext", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "ext", url=str(lib_remote))
    assert git(nested, "rev-parse", "HEAD") == head


def test_nested_repo_rejects_fresh(parent: Path, run_cli: Cli) -> None:
    nested = parent / "ext"
    nested.mkdir()
    git(nested, "init", "-q")
    commit_file(nested, "a.txt", "a\n")
    r = run_cli("subm", "add", "ext", "--fresh", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE


def test_nested_repo_without_commits(parent: Path, run_cli: Cli) -> None:
    (parent / "ext").mkdir()
    git(parent / "ext", "init", "-q")
    r = run_cli("subm", "add", "ext", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "no commits" in r.output


# ---------------------------------------------------------------- case D: untracked / ignored


def test_untracked_folder_snapshot(parent: Path, run_cli: Cli) -> None:
    folder = parent / "tools"
    (folder / "bin").mkdir(parents=True)
    (folder / "bin" / "run.sh").write_text("echo hi\n")
    (folder / "README").write_text("tools\n")
    r = run_cli("subm", "add", "tools", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert_submodule(parent, "tools")
    assert git(parent / "tools", "log", "--format=%s") == "Initial import of tools"
    assert git(parent / "tools", "ls-files").splitlines() == ["README", "bin/run.sh"]


def test_ignored_folder_needs_force_ignored(parent: Path, run_cli: Cli) -> None:
    commit_file(parent, ".gitignore", "cache/\n")
    (parent / "cache").mkdir()
    (parent / "cache" / "data.bin").write_text("x")
    r = run_cli("subm", "add", "cache", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "--force-ignored" in r.output
    r = run_cli("subm", "add", "cache", "--force-ignored", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert git(parent, "ls-files", "-s", "--", "cache").startswith("160000")


# ---------------------------------------------------------------- rejections


@pytest.mark.parametrize(
    ("setup", "path", "code"),
    [
        ("file", "README.md", ExitCode.USAGE),
        ("none", ".git/x", ExitCode.USAGE),
        ("none", "../outside", ExitCode.NOT_A_REPO),
        ("none", ".", ExitCode.USAGE),
    ],
)
def test_rejected_paths(parent: Path, run_cli: Cli, setup: str, path: str, code: int) -> None:
    r = run_cli("subm", "add", path, "-y", cwd=parent)
    assert r.exit_code == code, r.output


def test_already_submodule(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    r = run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "already a submodule" in r.output


def test_inside_existing_submodule(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    r = run_cli("subm", "add", "lib/inner", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "inside the existing submodule" in r.output


def test_dirty_tree_is_refused_unless_allowed(
    tracked_folder: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "has_subtree", lambda: False)
    (tracked_folder / "README.md").write_text("changed\n")
    r = run_cli("subm", "add", "libs/foo", "--fresh", "-y", cwd=tracked_folder)
    assert r.exit_code == ExitCode.DIRTY
    r = run_cli("subm", "add", "libs/foo", "--fresh", "--allow-dirty", "-y", cwd=tracked_folder)
    assert r.exit_code == 0, r.output
    (tracked_folder / "libs").mkdir(exist_ok=True)


def test_dirty_under_path_is_always_refused(tracked_folder: Path, run_cli: Cli) -> None:
    (tracked_folder / "libs/foo/file1.txt").write_text("changed\n")
    r = run_cli("subm", "add", "libs/foo", "--allow-dirty", "-y", cwd=tracked_folder)
    assert r.exit_code == ExitCode.DIRTY


def test_staged_changes_are_refused(parent: Path, run_cli: Cli) -> None:
    (parent / "new.txt").write_text("x")
    git(parent, "add", "new.txt")
    r = run_cli("subm", "add", "lib", "-y", cwd=parent)
    assert r.exit_code == ExitCode.DIRTY
    assert "--no-commit" in r.output


def test_no_commit_leaves_changes_staged(parent: Path, run_cli: Cli) -> None:
    r = run_cli("subm", "add", "lib", "--no-commit", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    staged = git(parent, "diff", "--cached", "--name-only").splitlines()
    assert sorted(staged) == [".gitmodules", "lib"]
    assert git(parent, "rev-list", "--count", "HEAD") == "1"


# ---------------------------------------------------------------- dry-run, JSON, rollback


@pytest.mark.parametrize("fixture", ["tracked_folder"])
def test_dry_run_changes_nothing(
    fixture: str, request: pytest.FixtureRequest, run_cli: Cli
) -> None:
    parent: Path = request.getfixturevalue(fixture)
    before = snapshot(parent)
    r = run_cli("--dry-run", "subm", "add", "libs/foo", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "Steps:" in r.output
    assert "[dry-run] nothing was changed" in r.output
    r = run_cli("subm", "add", "brand/new", "--dry-run", cwd=parent)
    assert r.exit_code == 0, r.output
    assert snapshot(parent) == before


def test_json_output(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    r = run_cli("--json", "subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    data = json.loads(r.stdout)
    assert data["result"]["path"] == "lib"
    assert data["result"]["state"] == "missing"
    assert data["result"]["backup_ref"].startswith("refs/pygitc/backup/")


@pytest.mark.parametrize("fail_at", ["register", "absorb", "commit"])
def test_rollback_restores_everything(
    tracked_folder: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch, fail_at: str
) -> None:
    """A failure late in case C must undo the split, the move, the untrack, everything."""
    original = getattr(steps.Tx, fail_at)

    def failing(self: steps.Tx, *args: object, **kwargs: object) -> Step:
        step = original(self, *args, **kwargs)

        def boom() -> None:
            step.do()
            raise RuntimeError("injected failure")

        return Step(step.description, boom, step.undo)

    monkeypatch.setattr(steps.Tx, fail_at, failing)
    before = snapshot(tracked_folder)
    r = run_cli("subm", "add", "libs/foo", "-y", cwd=tracked_folder)
    assert r.exit_code == ExitCode.ROLLED_BACK, r.output
    assert "injected failure" in r.output
    assert snapshot(tracked_folder) == before


def test_rollback_restores_nested_repo_gitdir(
    parent: Path, lib_remote: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(parent, "clone", "-q", str(lib_remote), "ext")
    monkeypatch.setattr(steps.Tx, "commit", lambda self, msg: Step("commit", _raise, None))
    r = run_cli("subm", "add", "ext", "-y", cwd=parent)
    assert r.exit_code == ExitCode.ROLLED_BACK, r.output
    assert (parent / "ext" / ".git").is_dir(), "the user's .git must be moved back"
    assert git(parent / "ext", "log", "-1", "--format=%s") == "lib v2"
    assert not (parent / ".gitmodules").exists()


def _raise() -> None:
    raise RuntimeError("boom")
