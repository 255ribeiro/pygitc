"""``pygitc stage``: add, remove (unstage), discard, diff."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import stage as core
from pygitc.errors import DeclinedError

stage = group(
    "stage", "Stage, unstage and discard changes.", aliases={"restore": "discard", "rm": "remove"}
)


@stage.command("add")
@click.argument("paths", nargs=-1)
@click.option("-a", "--all", "all_", is_flag=True, help="Stage every change, including new files.")
@mutating
def add_cmd(paths: tuple[str, ...], all_: bool) -> None:
    """Stage PATHS (or everything with -a)."""
    a = app()
    if dry_run_notice("stage " + ("everything" if all_ else " ".join(paths))):
        return
    staged = core.add(a.repo, paths, all_=all_)
    a.out.emit({"staged": staged}, lambda: a.out.success(f"{len(staged)} path(s) staged"))


@stage.command("remove")
@click.argument("paths", nargs=-1, required=True)
@mutating
def remove_cmd(paths: tuple[str, ...]) -> None:
    """Unstage PATHS (working-tree changes are kept)."""
    a = app()
    if dry_run_notice("unstage " + " ".join(paths)):
        return
    staged = core.remove(a.repo, paths)
    a.out.emit({"staged": staged}, lambda: a.out.success("Unstaged " + " ".join(paths)))


@stage.command("discard")
@click.argument("paths", nargs=-1, required=True)
@click.option("-f", "--force", is_flag=True, help="Do not ask for confirmation.")
@mutating
def discard_cmd(paths: tuple[str, ...], force: bool) -> None:
    """Discard working-tree changes in PATHS. This cannot be undone."""
    a = app()
    if dry_run_notice("discard changes in " + " ".join(paths)):
        return
    if not force and not a.ask(f"Discard all changes in {' '.join(paths)}? This cannot be undone."):
        raise DeclinedError("Cancelled.")
    core.discard(a.repo, paths)
    a.out.emit(
        {"discarded": list(paths)}, lambda: a.out.success("Discarded changes in " + " ".join(paths))
    )


@stage.command("diff")
@click.argument("paths", nargs=-1)
@click.option("--staged", is_flag=True, help="Show staged changes instead of unstaged ones.")
def diff_cmd(paths: tuple[str, ...], staged: bool) -> None:
    """Show unstaged (or staged) differences."""
    a = app()
    text = core.diff(a.repo, staged=staged, paths=paths)
    a.out.emit({"diff": text}, lambda: a.out.echo(text) if text else None)
