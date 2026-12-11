"""``pygitc stash``: create, list, show, apply, pop, delete."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import stash as core

stash = group(
    "stash",
    "Set changes aside and bring them back.",
    aliases={"push": "create", "save": "create", "drop": "delete"},
)
INDEX = click.IntRange(min=0)


@stash.command("create")
@click.option("-m", "--message", help="Description of the stash.")
@click.option("-u", "--include-untracked", is_flag=True, help="Also stash untracked files.")
@mutating
def create_cmd(message: str | None, include_untracked: bool) -> None:
    """Save working-tree changes to the stash."""
    a = app()
    if dry_run_notice("stash the working-tree changes"):
        return
    data = core.create(a.repo, message=message, include_untracked=include_untracked)
    a.out.emit(data, lambda: a.out.success(f"Saved {data['ref']}: {data['message']}"))


@stash.command("list")
def list_cmd() -> None:
    """List stashes."""
    a = app()
    rows = core.list_stashes(a.repo)
    a.out.emit(
        rows, lambda: a.out.table(["#", "MESSAGE"], [[r["index"], r["message"]] for r in rows])
    )


@stash.command("show")
@click.argument("n", required=False, type=INDEX)
def show_cmd(n: int | None) -> None:
    """Show stash N (default 0) as a patch."""
    a = app()
    text = core.show(a.repo, n)
    a.out.emit({"index": n or 0, "patch": text}, lambda: a.out.echo(text))


def _apply(n: int | None, index: bool, pop: bool) -> None:
    a = app()
    if dry_run_notice(f"{'pop' if pop else 'apply'} stash {n or 0}"):
        return
    data = core.apply(a.repo, n, index=index, pop=pop)
    a.out.emit(
        data, lambda: a.out.success(f"{'Popped' if pop else 'Applied'} stash {data['index']}")
    )


@stash.command("apply")
@click.argument("n", required=False, type=INDEX)
@click.option("--index", is_flag=True, help="Also restore what was staged.")
@mutating
def apply_cmd(n: int | None, index: bool) -> None:
    """Apply stash N (default 0) and keep it."""
    _apply(n, index, pop=False)


@stash.command("pop")
@click.argument("n", required=False, type=INDEX)
@click.option("--index", is_flag=True, help="Also restore what was staged.")
@mutating
def pop_cmd(n: int | None, index: bool) -> None:
    """Apply stash N (default 0) and delete it."""
    _apply(n, index, pop=True)


@stash.command("delete")
@click.argument("n", required=False, type=INDEX)
@mutating
def delete_cmd(n: int | None) -> None:
    """Delete stash N (default 0) without applying it."""
    a = app()
    if dry_run_notice(f"delete stash {n or 0}"):
        return
    a.out.emit(core.delete(a.repo, n), lambda: a.out.success(f"Deleted stash {n or 0}"))
