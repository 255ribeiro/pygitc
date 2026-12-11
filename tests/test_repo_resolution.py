"""Which repository a command works on (plan §0.2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pygitc.core.repo import resolve_repo
from pygitc.errors import DeclinedError, ExitCode, NotARepoError
from tests.conftest import Cli


def _never(_: str) -> bool:
    raise AssertionError("must not ask")


def test_cwd_at_top_level_is_used_without_prompt(parent: Path) -> None:
    r = resolve_repo(parent, None, confirm=_never)
    assert r.how == "cwd"
    assert r.root == parent.resolve()


def test_subfolder_asks_and_uses_parent_on_yes(parent: Path) -> None:
    sub = parent / "src"
    sub.mkdir()
    asked: list[str] = []
    r = resolve_repo(sub, None, confirm=lambda q: asked.append(q) or True)
    assert r.how == "uptree"
    assert r.root == parent.resolve()
    assert "No git repository in" in asked[0]
    assert str(parent.resolve()) in asked[0]


def test_subfolder_declined(parent: Path) -> None:
    sub = parent / "src"
    sub.mkdir()
    with pytest.raises(DeclinedError):
        resolve_repo(sub, None, confirm=lambda _q: False)


def test_explicit_path_never_asks(parent: Path) -> None:
    sub = parent / "src"
    sub.mkdir()
    r = resolve_repo(parent, "src", confirm=_never)
    assert r.how == "explicit"
    assert r.root == parent.resolve()


def test_no_repository_anywhere(workspace: Path) -> None:
    with pytest.raises(NotARepoError):
        resolve_repo(workspace, None, confirm=_never)


def test_explicit_missing_path(workspace: Path) -> None:
    with pytest.raises(NotARepoError):
        resolve_repo(workspace, "nope", confirm=_never)


# ---------------------------------------------------------------- through the CLI


def test_cli_subfolder_non_interactive_without_yes_exits_4(parent: Path, run_cli: Cli) -> None:
    sub = parent / "src"
    sub.mkdir()
    r = run_cli("status", cwd=sub)
    assert r.exit_code == ExitCode.CONFIRMATION
    assert "--yes" in r.output


def test_cli_subfolder_answer_yes(parent: Path, run_cli: Cli) -> None:
    sub = parent / "src"
    sub.mkdir()
    r = run_cli("status", cwd=sub, input="y\n", interactive=True)
    assert r.exit_code == 0, r.output
    assert "Using repository" in r.output


def test_cli_subfolder_answer_no(parent: Path, run_cli: Cli) -> None:
    sub = parent / "src"
    sub.mkdir()
    r = run_cli("status", cwd=sub, input="n\n", interactive=True)
    assert r.exit_code == ExitCode.CONFIRMATION


def test_cli_subfolder_with_yes(parent: Path, run_cli: Cli) -> None:
    sub = parent / "src"
    sub.mkdir()
    assert run_cli("--yes", "status", cwd=sub).exit_code == 0


def test_cli_env_yes(parent: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    sub = parent / "src"
    sub.mkdir()
    monkeypatch.setenv("PYGITC_YES", "1")
    assert run_cli("status", cwd=sub).exit_code == 0


def test_cli_repo_option_and_env(
    parent: Path, workspace: Path, run_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_cli("-r", str(parent), "status", cwd=workspace).exit_code == 0
    monkeypatch.setenv("PYGITC_REPO", str(parent))
    assert run_cli("status", cwd=workspace).exit_code == 0


def test_cli_no_repository(workspace: Path, run_cli: Cli) -> None:
    r = run_cli("status", cwd=workspace)
    assert r.exit_code == ExitCode.NOT_A_REPO
    assert "pygitc init" in r.output


def test_cli_init_needs_no_repository(workspace: Path, run_cli: Cli) -> None:
    r = run_cli("init", "newrepo", cwd=workspace)
    assert r.exit_code == 0, r.output
    assert (workspace / "newrepo" / ".git").is_dir()
