"""``pygitc tag``: create, list, show, delete."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import tag as core

tag = group("tag", "Create, list, show and delete tags.", aliases={"rm": "delete"})


@tag.command("create")
@click.argument("name")
@click.argument("ref", required=False)
@click.option("-m", "--message", help="Annotated tag message (lightweight tag without it).")
@click.option("-f", "--force", is_flag=True, help="Replace an existing tag.")
@mutating
def create_cmd(name: str, ref: str | None, message: str | None, force: bool) -> None:
    """Create tag NAME at REF (default HEAD)."""
    a = app()
    if dry_run_notice(f"create tag {name}"):
        return
    data = core.create(a.repo, name, ref, message=message, force=force)
    kind = "annotated" if message else "lightweight"
    a.out.emit(data, lambda: a.out.success(f"Created {kind} tag {name}"))


@tag.command("list")
@click.option("--pattern", metavar="GLOB", help="Only tags matching GLOB, e.g. 'v1.*'.")
def list_cmd(pattern: str | None) -> None:
    """List tags."""
    a = app()
    rows = core.list_tags(a.repo, pattern)
    a.out.emit(
        rows,
        lambda: a.out.table(
            ["TAG", "COMMIT", "MESSAGE"],
            [[r["name"], r["commit"], r["message"] or ""] for r in rows],
        ),
    )


@tag.command("show")
@click.argument("name")
def show_cmd(name: str) -> None:
    """Show tag NAME."""
    a = app()
    data = core.show(a.repo, name)

    def human() -> None:
        for k, v in data.items():
            a.out.echo(f"{k:>9}: {v}")

    a.out.emit(data, human)


@tag.command("delete")
@click.argument("name")
@mutating
def delete_cmd(name: str) -> None:
    """Delete tag NAME."""
    a = app()
    if dry_run_notice(f"delete tag {name}"):
        return
    a.out.emit(core.delete(a.repo, name), lambda: a.out.success(f"Deleted tag {name}"))
