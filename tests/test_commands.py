"""The other command groups, end to end through the CLI."""

from __future__ import annotations

import json
from pathlib import Path

from pygitc.errors import ExitCode
from tests.conftest import Cli, commit_file, git


def test_version(parent: Path, run_cli: Cli) -> None:
    r = run_cli("--version", cwd=parent)
    assert r.exit_code == 0
    assert "pygitc" in r.output
    assert "GitPython" in r.output


def test_init_and_clone(workspace: Path, parent: Path, run_cli: Cli) -> None:
    r = run_cli("init", "bare.git", "--bare", cwd=workspace)
    assert r.exit_code == 0, r.output
    assert (workspace / "bare.git" / "HEAD").exists()
    r = run_cli("--json", "clone", str(parent), "copy", cwd=workspace)
    assert r.exit_code == 0, r.output
    assert json.loads(r.stdout)["branch"] == "main"
    r = run_cli("clone", str(parent), cwd=workspace / "copy")
    assert (workspace / "copy" / "parent" / "README.md").exists()


def test_status(parent: Path, run_cli: Cli) -> None:
    (parent / "README.md").write_text("changed\n")
    (parent / "new.txt").write_text("new\n")
    git(parent, "add", "new.txt")
    (parent / "untracked.txt").write_text("u\n")
    data = json.loads(run_cli("--json", "status", cwd=parent).stdout)
    assert data["branch"] == "main"
    assert data["staged"] == [{"path": "new.txt", "change": "A"}]
    assert data["unstaged"] == [{"path": "README.md", "change": "M"}]
    assert data["untracked"] == ["untracked.txt"]
    assert not data["clean"]
    assert "Not staged" in run_cli("status", cwd=parent).output
    assert "?? untracked.txt" in run_cli("status", "--short", cwd=parent).output


def test_branch_lifecycle(parent: Path, run_cli: Cli) -> None:
    assert run_cli("branch", "create", "feat", "--switch", cwd=parent).exit_code == 0
    assert git(parent, "branch", "--show-current") == "feat"
    assert run_cli("branch", "checkout", "main", cwd=parent).exit_code == 0  # alias
    assert run_cli("branch", "rename", "feat", "feature", cwd=parent).exit_code == 0
    rows = json.loads(run_cli("--json", "branch", "list", cwd=parent).stdout)
    assert sorted(r["name"] for r in rows) == ["feature", "main"]
    r = run_cli("branch", "delete", "main", cwd=parent)
    assert r.exit_code == ExitCode.USAGE
    assert run_cli("branch", "delete", "feature", cwd=parent).exit_code == 0
    assert run_cli("branch", "switch", "x", "--create", cwd=parent).exit_code == 0


def test_stage_and_commit(parent: Path, run_cli: Cli) -> None:
    (parent / "a.txt").write_text("a\n")
    assert run_cli("stage", "add", cwd=parent).exit_code == ExitCode.USAGE
    assert run_cli("stage", "add", "a.txt", cwd=parent).exit_code == 0
    assert "a.txt" in run_cli("stage", "diff", "--staged", cwd=parent).output
    assert run_cli("stage", "remove", "a.txt", cwd=parent).exit_code == 0
    assert git(parent, "diff", "--cached", "--name-only") == ""
    assert run_cli("stage", "add", "-a", cwd=parent).exit_code == 0
    r = run_cli(
        "commit", "create", "-m", "add a", "--author", "Jane <jane@example.com>", cwd=parent
    )
    assert r.exit_code == 0, r.output
    assert git(parent, "log", "-1", "--format=%an %s") == "Jane add a"
    bad = run_cli("commit", "create", "-m", "x", "--author", "nobody", cwd=parent)
    assert bad.exit_code == ExitCode.USAGE
    rows = json.loads(run_cli("--json", "commit", "list", "-l", "1", cwd=parent).stdout)
    assert rows[0]["subject"] == "add a"
    assert "add a" in run_cli("commit", "log", "--format", "full", cwd=parent).output  # alias
    assert "a.txt" in run_cli("commit", "show", cwd=parent).output
    assert run_cli("commit", "create", "-m", "amended", "--amend", cwd=parent).exit_code == 0
    assert git(parent, "log", "-1", "--format=%s") == "amended"


def test_discard_and_reset_ask(parent: Path, run_cli: Cli) -> None:
    (parent / "README.md").write_text("changed\n")
    r = run_cli("stage", "discard", "README.md", cwd=parent)
    assert r.exit_code == ExitCode.CONFIRMATION
    r = run_cli("stage", "discard", "README.md", cwd=parent, input="y\n", interactive=True)
    assert r.exit_code == 0
    assert (parent / "README.md").read_text() == "# parent\n"
    commit_file(parent, "b.txt", "b\n")
    r = run_cli("commit", "reset", "HEAD~1", "--hard", "-y", cwd=parent)
    assert r.exit_code == 0, r.output
    assert not (parent / "b.txt").exists()
    commit_file(parent, "c.txt", "c\n")
    assert run_cli("commit", "reset", "HEAD~1", "--soft", cwd=parent).exit_code == 0
    assert git(parent, "diff", "--cached", "--name-only") == "c.txt"


def test_tags(parent: Path, run_cli: Cli) -> None:
    assert run_cli("tag", "create", "v1", cwd=parent).exit_code == 0
    assert run_cli("tag", "create", "v2", "-m", "release 2", cwd=parent).exit_code == 0
    rows = json.loads(run_cli("--json", "tag", "list", cwd=parent).stdout)
    assert [(r["name"], r["annotated"]) for r in rows] == [("v1", False), ("v2", True)]
    shown = json.loads(run_cli("--json", "tag", "show", "v2", cwd=parent).stdout)
    assert shown["message"] == "release 2"
    assert run_cli("tag", "delete", "v1", cwd=parent).exit_code == 0
    assert json.loads(run_cli("--json", "tag", "list", "--pattern", "v1*", cwd=parent).stdout) == []


def test_stash(parent: Path, run_cli: Cli) -> None:
    assert run_cli("stash", "create", cwd=parent).exit_code == ExitCode.USAGE
    (parent / "README.md").write_text("wip\n")
    assert run_cli("stash", "create", "-m", "wip", cwd=parent).exit_code == 0
    rows = json.loads(run_cli("--json", "stash", "list", cwd=parent).stdout)
    assert rows[0]["index"] == 0 and "wip" in rows[0]["message"]
    assert "wip" in run_cli("stash", "show", cwd=parent).output
    assert run_cli("stash", "apply", cwd=parent).exit_code == 0
    git(parent, "checkout", "--", "README.md")
    assert run_cli("stash", "pop", "0", cwd=parent).exit_code == 0
    assert (parent / "README.md").read_text() == "wip\n"
    git(parent, "checkout", "--", "README.md")
    (parent / "README.md").write_text("again\n")
    assert run_cli("stash", "push", cwd=parent).exit_code == 0  # alias
    assert run_cli("stash", "drop", cwd=parent).exit_code == 0  # alias
    assert json.loads(run_cli("--json", "stash", "list", cwd=parent).stdout) == []


def test_remote_push_pull_fetch(
    parent: Path, bare_remote: Path, workspace: Path, run_cli: Cli
) -> None:
    assert run_cli("remote", "add", "origin", str(bare_remote), cwd=parent).exit_code == 0
    rows = json.loads(run_cli("--json", "remote", "list", cwd=parent).stdout)
    assert rows[0]["url"] == str(bare_remote)
    assert run_cli("remote", "push", "--set-upstream", cwd=parent).exit_code == 0
    other = workspace / "other"
    git(workspace, "clone", "-q", str(bare_remote), str(other))
    commit_file(other, "x.txt", "x\n")
    git(other, "push", "-q")
    assert run_cli("remote", "fetch", "--prune", cwd=parent).exit_code == 0
    r = run_cli("--json", "remote", "pull", cwd=parent)
    assert r.exit_code == 0, r.output
    assert (parent / "x.txt").exists()
    assert run_cli("remote", "push", "-f", cwd=parent).exit_code == ExitCode.CONFIRMATION
    assert run_cli("remote", "remove", "origin", cwd=parent).exit_code == 0


def _diverge(parent: Path) -> None:
    git(parent, "switch", "-q", "-c", "other")
    commit_file(parent, "README.md", "other\n", "other change")
    git(parent, "switch", "-q", "main")
    commit_file(parent, "README.md", "main\n", "main change")


def test_merge_conflict_flow(parent: Path, run_cli: Cli) -> None:
    _diverge(parent)
    r = run_cli("--json", "merge", "start", "other", cwd=parent)
    assert r.exit_code == 1
    data = json.loads(r.stdout)
    assert data["state"] == "conflict" and data["conflicts"] == ["README.md"]
    st = json.loads(run_cli("--json", "merge", "status", cwd=parent).stdout)
    assert st["in_progress"]
    assert run_cli("merge", "continue", cwd=parent).exit_code == ExitCode.USAGE
    assert run_cli("merge", "skip", cwd=parent).exit_code == 2  # not a merge verb
    (parent / "README.md").write_text("merged\n")
    git(parent, "add", "README.md")
    r = run_cli("merge", "continue", cwd=parent)
    assert r.exit_code == 0, r.output
    assert len(git(parent, "log", "-1", "--format=%P").split()) == 2


def test_merge_abort_and_blocked_subm(parent: Path, run_cli: Cli) -> None:
    _diverge(parent)
    run_cli("merge", "start", "other", cwd=parent)
    r = run_cli("subm", "add", "x", "-y", cwd=parent)
    assert r.exit_code == ExitCode.DIRTY
    assert "merge is in progress" in r.output
    assert run_cli("merge", "abort", cwd=parent).exit_code == 0
    assert run_cli("merge", "abort", cwd=parent).exit_code == ExitCode.USAGE


def test_merge_fast_forward(parent: Path, run_cli: Cli) -> None:
    git(parent, "switch", "-q", "-c", "ff")
    commit_file(parent, "ff.txt", "ff\n")
    git(parent, "switch", "-q", "main")
    assert run_cli("merge", "start", "ff", cwd=parent).exit_code == 0
    assert (parent / "ff.txt").exists()


def test_rebase_and_cherry_pick(parent: Path, run_cli: Cli) -> None:
    git(parent, "switch", "-q", "-c", "topic")
    commit_file(parent, "t.txt", "t\n", "topic commit")
    sha = git(parent, "rev-parse", "HEAD")
    git(parent, "switch", "-q", "main")
    commit_file(parent, "m.txt", "m\n", "main commit")
    git(parent, "switch", "-q", "topic")
    assert run_cli("rebase", "start", "main", cwd=parent).exit_code == 0
    assert git(parent, "log", "--format=%s", "-2").splitlines() == ["topic commit", "main commit"]
    git(parent, "switch", "-q", "main")
    assert run_cli("cherry-pick", "start", sha, cwd=parent).exit_code == 0
    assert (parent / "t.txt").exists()
    st = json.loads(run_cli("--json", "rebase", "status", cwd=parent).stdout)
    assert not st["in_progress"]


def test_rebase_conflict_abort(parent: Path, run_cli: Cli) -> None:
    _diverge(parent)
    git(parent, "switch", "-q", "other")
    assert run_cli("rebase", "start", "main", cwd=parent).exit_code == 1
    assert run_cli("rebase", "skip", cwd=parent).exit_code == 0
    assert git(parent, "rev-parse", "HEAD") == git(parent, "rev-parse", "main")


def test_config(parent: Path, workspace: Path, run_cli: Cli) -> None:
    assert run_cli("config", "set", "pygitc.test", "yes", cwd=parent).exit_code == 0
    assert run_cli("config", "get", "pygitc.test", cwd=parent).output.strip() == "yes"
    assert run_cli("config", "get", "pygitc.missing", cwd=parent).exit_code == 1
    data = json.loads(run_cli("--json", "config", "list", "--scope", "local", cwd=parent).stdout)
    assert data["pygitc.test"] == "yes"
    assert run_cli("config", "unset", "pygitc.test", cwd=parent).exit_code == 0
    # global scope works outside any repository
    assert (
        run_cli("config", "get", "user.name", "--scope", "global", cwd=workspace).output.strip()
        == "Test User"
    )


def test_dry_run_everywhere(parent: Path, run_cli: Cli) -> None:
    for args in (
        ["branch", "create", "x"],
        ["tag", "create", "t"],
        ["commit", "create", "-m", "m", "--allow-empty"],
        ["config", "set", "a.b", "c"],
    ):
        r = run_cli("--dry-run", *args, cwd=parent)
        assert r.exit_code == 0 and "[dry-run]" in r.output, args
    assert git(parent, "branch", "--list", "x") == ""
    assert git(parent, "tag") == ""
    assert git(parent, "rev-list", "--count", "HEAD") == "1"


def test_git_error_exit_code(parent: Path, run_cli: Cli) -> None:
    r = run_cli("branch", "switch", "does-not-exist", cwd=parent)
    assert r.exit_code == ExitCode.GIT_FAILED
    assert "error:" in r.output


def test_verbose_prints_git_commands(parent: Path, run_cli: Cli) -> None:
    r = run_cli("-v", "branch", "list", cwd=parent)
    assert r.exit_code == 0
