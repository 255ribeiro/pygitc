"""Edge cases of the submodule planner and executor."""

from __future__ import annotations

import json
from pathlib import Path

import git
import pytest

from pygitc.core.submodule import executor, planner, steps
from pygitc.core.submodule.models import Plan, Step
from pygitc.errors import ExitCode, RollbackFailedError, RolledBackError
from pygitc.output import Output
from tests.conftest import Cli, commit_file, snapshot
from tests.conftest import git as g

# ---------------------------------------------------------------- pure helpers


def test_relative_url_without_origin_is_relative_to_work_tree(parent: Path) -> None:
    with git.Repo(parent) as repo:
        assert planner.resolve_relative_url(repo, "../lib.git") == str(
            (parent / "../lib.git").resolve()
        )
        assert planner.resolve_relative_url(repo, "https://h/x.git") == "https://h/x.git"


@pytest.mark.parametrize(
    ("origin", "rel", "expected"),
    [
        ("https://host/org/app.git", "../lib.git", "https://host/org/lib.git"),
        ("https://host/org/app.git", "./sub", "https://host/org/app.git/sub"),
        ("git@host:org/app.git", "../lib.git", "git@host:org/lib.git"),
    ],
)
def test_relative_url_against_origin(parent: Path, origin: str, rel: str, expected: str) -> None:
    g(parent, "remote", "add", "origin", origin)
    with git.Repo(parent) as repo:
        assert planner.resolve_relative_url(repo, rel) == expected


def test_safe_ref_component() -> None:
    assert steps.safe_ref_component("libs/foo bar") == "libs/foo-bar"
    assert steps.safe_ref_component("..") == "submodule"


def test_executor_reports_irreversible_steps_and_rollback_failures() -> None:
    log: list[str] = []
    plan = Plan("t")
    plan.add(Step("one", lambda: log.append("do1"), lambda: log.append("undo1")))
    plan.add(Step("push", lambda: log.append("push"), irreversible=True))
    plan.add(Step("boom", _fail))
    with pytest.raises(RolledBackError) as info:
        executor.execute(plan, Output(quiet=True))
    assert "cannot be undone" in info.value.message
    assert log == ["do1", "push", "undo1"]

    plan = Plan("t")
    plan.add(Step("one", lambda: None, _fail))
    plan.add(Step("boom", _fail))
    with pytest.raises(RollbackFailedError):
        executor.execute(plan, Output(quiet=True), recovery_hint="do X")


def test_best_effort_step_only_warns(capsys: pytest.CaptureFixture[str]) -> None:
    plan = Plan("t")
    plan.add(Step("cleanup", _fail, best_effort=True))
    executor.execute(plan, Output())
    assert "warning: cleanup" in capsys.readouterr().err


def _fail() -> None:
    raise RuntimeError("nope")


# ---------------------------------------------------------------- CLI behaviour


def test_quiet_hides_plan_but_keeps_warnings(parent: Path, run_cli: Cli) -> None:
    r = run_cli("-q", "subm", "add", "x", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "Steps:" not in r.output
    assert "local placeholder" in r.output


def test_json_dry_run_returns_plan(parent: Path, run_cli: Cli) -> None:
    r = run_cli("--json", "--dry-run", "subm", "add", "x", cwd=parent)
    data = json.loads(r.stdout)
    assert data["dry_run"] is True
    assert data["plan"]["summary"]["state"] == "missing"
    assert any("Register" in s["description"] for s in data["plan"]["steps"])


def test_relative_url_clone(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    rel = "../" + lib_remote.name  # parent and lib.git are siblings
    r = run_cli("subm", "add", "lib", "-u", rel, "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert g(parent, "config", "-f", ".gitmodules", "submodule.lib.url") == rel
    assert (parent / "lib" / "lib.txt").exists()


def test_untracked_folder_with_url_pushes(parent: Path, bare_remote: Path, run_cli: Cli) -> None:
    (parent / "tool").mkdir()
    (parent / "tool" / "t.txt").write_text("t\n")
    r = run_cli("subm", "add", "tool", "-u", str(bare_remote), "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert g(bare_remote, "rev-list", "--count", "main") == "1"


def test_unreachable_url_warns_and_does_not_push(
    parent: Path, workspace: Path, run_cli: Cli
) -> None:
    (parent / "tool").mkdir()
    (parent / "tool" / "t.txt").write_text("t\n")
    missing = workspace / "nowhere.git"
    r = run_cli("subm", "add", "tool", "-u", str(missing), "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "Could not reach" in r.output
    r2 = run_cli("subm", "add", "tool2", "-u", str(missing), "--push", "-y", cwd=parent)
    assert r2.exit_code != 0


def test_push_without_url_is_usage_error(parent: Path, run_cli: Cli) -> None:
    (parent / "tool").mkdir()
    (parent / "tool" / "t.txt").write_text("t\n")
    assert run_cli("subm", "add", "tool", "--push", "-y", cwd=parent).exit_code == ExitCode.USAGE


def test_depth_only_for_new_folder(parent: Path, run_cli: Cli) -> None:
    (parent / "tool").mkdir()
    (parent / "tool" / "t.txt").write_text("t\n")
    assert (
        run_cli("subm", "add", "tool", "--depth", "1", "-y", cwd=parent).exit_code == ExitCode.USAGE
    )


def test_duplicate_name_is_refused(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    assert (
        run_cli(
            "subm", "add", "a", "-u", str(lib_remote), "--name", "n", "-y", cwd=parent
        ).exit_code
        == 0
    )
    r = run_cli("subm", "add", "b", "-u", str(lib_remote), "--name", "n", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "already exists" in r.output


def test_nested_repo_with_dirty_changes(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    g(parent, "clone", "-q", str(lib_remote), "ext")
    (parent / "ext" / "lib.txt").write_text("dirty\n")
    assert run_cli("subm", "add", "ext", "-y", cwd=parent).exit_code == ExitCode.DIRTY


def test_nested_repo_with_new_url_sets_origin(
    parent: Path, lib_remote: Path, bare_remote: Path, run_cli: Cli
) -> None:
    g(parent, "clone", "-q", str(lib_remote), "ext")
    r = run_cli("subm", "add", "ext", "-u", str(bare_remote), "--push", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert g(parent / "ext", "remote", "get-url", "origin") == str(bare_remote)
    assert g(bare_remote, "rev-list", "--count", "main") == "2"


def test_nested_repo_tracked_files_are_untracked_in_parent(parent: Path, run_cli: Cli) -> None:
    commit_file(parent, "ext/a.txt", "a\n")
    g(parent / "ext", "init", "-q")
    g(parent / "ext", "add", ".")
    g(parent / "ext", "commit", "-q", "-m", "own history")
    r = run_cli("subm", "add", "ext", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert "will be untracked in the parent" in r.output
    assert g(parent, "ls-files", "-s", "ext").startswith("160000")


def test_tracked_folder_with_nested_submodule_is_refused(
    parent: Path, lib_remote: Path, run_cli: Cli
) -> None:
    commit_file(parent, "pkg/a.txt", "a\n")
    assert run_cli("subm", "add", "pkg/lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    r = run_cli("subm", "add", "pkg", "-y", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert "contains submodules" in r.output


def test_remove_rollback(
    parent: Path, lib_remote: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    before = snapshot(parent)
    monkeypatch.setattr(steps.Tx, "commit", lambda self, msg: Step("commit", _fail))
    r = run_cli("subm", "remove", "lib", "-y", cwd=parent)
    assert r.exit_code == ExitCode.ROLLED_BACK, r.output
    after = snapshot(parent)
    assert after["index"] == before["index"]
    assert after["refs"] == before["refs"]
    assert (parent / "lib" / "lib.txt").exists()
    assert (parent / ".git" / "modules" / "lib").is_dir()


def test_url_set_rollback(
    parent: Path, lib_remote: Path, bare_remote: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    monkeypatch.setattr(steps.Tx, "commit", lambda self, msg: Step("commit", _fail))
    r = run_cli("subm", "url", "set", "lib", str(bare_remote), "-y", cwd=parent)
    assert r.exit_code == ExitCode.ROLLED_BACK, r.output
    assert g(parent, "config", "-f", ".gitmodules", "submodule.lib.url") == str(lib_remote)
    assert g(parent / "lib", "remote", "get-url", "origin") == str(lib_remote)


def test_branch_set_refuses_other_staged_changes(
    parent: Path, lib_remote: Path, run_cli: Cli
) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    (parent / "x.txt").write_text("x")
    g(parent, "add", "x.txt")
    r = run_cli("subm", "branch", "set", "lib", "main", cwd=parent)
    assert r.exit_code == ExitCode.DIRTY
    assert run_cli("subm", "branch", "set", "lib", "main", "--no-commit", cwd=parent).exit_code == 0


def test_foreach_recursive_and_missing_command(
    parent: Path, lib_remote: Path, run_cli: Cli
) -> None:
    assert run_cli("subm", "add", "lib", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    r = run_cli(
        "--json", "subm", "foreach", "--recursive", "--", "definitely-not-a-command", cwd=parent
    )
    assert r.exit_code == 1
    assert json.loads(r.stdout)[0]["exit_code"] == 127


def test_update_with_options(parent: Path, lib_remote: Path, run_cli: Cli) -> None:
    assert (
        run_cli(
            "subm", "add", "lib", "-u", str(lib_remote), "-b", "main", "-y", cwd=parent
        ).exit_code
        == 0
    )
    r = run_cli(
        "subm", "update", "lib", "--init", "--recursive", "--remote", "--jobs", "2", cwd=parent
    )
    assert r.exit_code == 0, r.output


def test_add_rollback_keeps_existing_gitmodules(
    parent: Path, lib_remote: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: undoing a second `subm add` must restore, not delete, .gitmodules."""
    assert run_cli("subm", "add", "first", "-u", str(lib_remote), "-y", cwd=parent).exit_code == 0
    before = snapshot(parent)
    monkeypatch.setattr(steps.Tx, "commit", lambda self, msg: Step("commit", _fail))
    r = run_cli("subm", "add", "second", "-u", str(lib_remote), "-y", cwd=parent)
    assert r.exit_code == ExitCode.ROLLED_BACK, r.output
    assert snapshot(parent) == before
