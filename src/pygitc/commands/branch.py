"""``pygitc branch``: list, create, delete, rename, switch."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import branch as core

branch = group(
    "branch", "Create, delete, rename and switch branches.", aliases={"checkout": "switch"}
)


@branch.command("list")
@click.option("--remote", is_flag=True, help="Only remote-tracking branches.")
@click.option("-a", "--all", "all_", is_flag=True, help="Local and remote-tracking branches.")
def list_cmd(remote: bool, all_: bool) -> None:
    """List branches."""
    a = app()
    rows = core.list_branches(a.repo, remote=remote, all_=all_)

    def human() -> None:
        for r in rows:
            mark = "*" if r["current"] else " "
            up = f"  -> {r['upstream']}" if r["upstream"] else ""
            a.out.echo(f"{mark} {r['name']}  {r['sha']}{up}")

    a.out.emit(rows, human)


@branch.command("create")
@click.argument("name")
@click.option("--from", "from_ref", metavar="REF", help="Start point (default: HEAD).")
@click.option("--switch", is_flag=True, help="Switch to the new branch.")
@mutating
def create_cmd(name: str, from_ref: str | None, switch: bool) -> None:
    """Create branch NAME."""
    a = app()
    if dry_run_notice(f"create branch {name}"):
        return
    data = core.create(a.repo, name, from_ref=from_ref, switch=switch)
    a.out.emit(
        data,
        lambda: a.out.success(f"Created branch {name}" + (" and switched to it" if switch else "")),
    )


@branch.command("delete")
@click.argument("name")
@click.option("-f", "--force", is_flag=True, help="Delete even if not merged.")
@mutating
def delete_cmd(name: str, force: bool) -> None:
    """Delete branch NAME."""
    a = app()
    if dry_run_notice(f"delete branch {name}"):
        return
    data = core.delete(a.repo, name, force=force)
    a.out.emit(data, lambda: a.out.success(f"Deleted branch {name}"))


@branch.command("rename")
@click.argument("old")
@click.argument("new")
@click.option("-f", "--force", is_flag=True, help="Overwrite NEW if it exists.")
@mutating
def rename_cmd(old: str, new: str, force: bool) -> None:
    """Rename branch OLD to NEW."""
    a = app()
    if dry_run_notice(f"rename branch {old} to {new}"):
        return
    data = core.rename(a.repo, old, new, force=force)
    a.out.emit(data, lambda: a.out.success(f"Renamed {old} -> {new}"))


@branch.command("switch")
@click.argument("name")
@click.option("--create", is_flag=True, help="Create the branch first.")
@mutating
def switch_cmd(name: str, create: bool) -> None:
    """Switch to branch NAME."""
    a = app()
    if dry_run_notice(f"switch to {name}"):
        return
    data = core.switch(a.repo, name, create=create)
    a.out.emit(data, lambda: a.out.success(f"Switched to branch {name}"))
