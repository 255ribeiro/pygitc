"""Helpers shared by every command module."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any, TypeVar

import click

from pygitc.context import AppContext, get_app
from pygitc.core.repo import to_repo_relative

F = TypeVar("F", bound=Callable[..., Any])


class AliasGroup(click.Group):
    """A group that also accepts hidden aliases (git's names for pygitc's verbs)."""

    def __init__(self, *args: Any, aliases: dict[str, str] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.aliases: dict[str, str] = aliases or {}

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        return super().get_command(ctx, self.aliases.get(cmd_name, cmd_name))

    def resolve_command(
        self, ctx: click.Context, args: list[str]
    ) -> tuple[str | None, click.Command | None, list[str]]:
        name, cmd, rest = super().resolve_command(ctx, args)
        return (cmd.name if cmd else name), cmd, rest


def group(name: str, help: str, aliases: dict[str, str] | None = None) -> click.Group:
    return AliasGroup(name=name, help=help, aliases=aliases)


def mutating(func: F) -> F:
    """Add ``--dry-run`` and ``-y/--yes`` after the subcommand too (merged with global ones)."""

    @click.option(
        "--dry-run", "local_dry_run", is_flag=True, help="Show what would happen; change nothing."
    )
    @click.option("-y", "--yes", "local_yes", is_flag=True, help="Answer yes to every prompt.")
    @functools.wraps(func)
    def wrapper(*args: Any, local_dry_run: bool, local_yes: bool, **kwargs: Any) -> Any:
        app = get_app()
        app.dry_run = app.dry_run or local_dry_run
        app.yes = app.yes or local_yes
        return func(*args, **kwargs)

    return wrapper  # type: ignore[return-value]


def app() -> AppContext:
    return get_app()


def rel_path(path: str) -> str:
    """User path (relative to the cwd) -> POSIX path relative to the repository root."""
    a = get_app()
    return to_repo_relative(a.repo, path, a.cwd)


def dry_run_notice(what: str) -> bool:
    """Print the dry-run notice and return True when nothing should be done."""
    a = get_app()
    if a.dry_run:
        a.out.emit({"dry_run": True, "would": what}, lambda: a.out.info(f"[dry-run] would {what}"))
        return True
    return False
