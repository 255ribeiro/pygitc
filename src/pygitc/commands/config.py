"""``pygitc config``: get, set, unset, list."""

from __future__ import annotations

import click
import git

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import config as core

config = group("config", "Read and write git configuration.")

scope_option = click.option(
    "--scope",
    type=click.Choice(core.SCOPES),
    help="system, global or local. Default: merged view to read, local to write.",
)


def _repo(scope: str | None, writing: bool = False) -> git.Repo | None:
    a = app()
    effective = scope or ("local" if writing else None)
    return a.repo if core.needs_repo(effective) else None


@config.command("get")
@click.argument("key")
@scope_option
def get_cmd(key: str, scope: str | None) -> None:
    """Print the value of KEY (exit 1 if unset)."""
    a = app()
    value = core.get(_repo(scope), a.cwd, key, scope)
    a.out.emit(
        {"key": key, "value": value}, lambda: a.out.echo(value) if value is not None else None
    )
    if value is None:
        raise click.exceptions.Exit(1)


@config.command("set")
@click.argument("key")
@click.argument("value")
@scope_option
@mutating
def set_cmd(key: str, value: str, scope: str | None) -> None:
    """Set KEY to VALUE."""
    a = app()
    if dry_run_notice(f"set {key}={value} ({scope or 'local'})"):
        return
    core.set_(_repo(scope, True), a.cwd, key, value, scope)
    a.out.emit(
        {"key": key, "value": value, "scope": scope or "local"},
        lambda: a.out.success(f"{key} = {value}"),
    )


@config.command("unset")
@click.argument("key")
@scope_option
@mutating
def unset_cmd(key: str, scope: str | None) -> None:
    """Remove KEY."""
    a = app()
    if dry_run_notice(f"unset {key}"):
        return
    removed = core.unset(_repo(scope, True), a.cwd, key, scope)
    a.out.emit(
        {"key": key, "removed": removed},
        lambda: a.out.success(f"Unset {key}") if removed else a.out.info(f"{key} was not set"),
    )


@config.command("list")
@scope_option
def list_cmd(scope: str | None) -> None:
    """List every key at a scope."""
    a = app()
    data = core.list_(_repo(scope), a.cwd, scope)

    def human() -> None:
        for k, v in data.items():
            a.out.echo(f"{k}={v}")

    a.out.emit(data, human)
