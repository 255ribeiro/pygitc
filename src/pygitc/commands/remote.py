"""``pygitc remote``: add, remove, list, fetch, push, pull."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import remote as core

remote = group("remote", "Manage remotes and exchange commits with them.", aliases={"rm": "remove"})


@remote.command("add")
@click.argument("name")
@click.argument("url")
@mutating
def add_cmd(name: str, url: str) -> None:
    """Register remote NAME at URL."""
    a = app()
    if dry_run_notice(f"add remote {name} -> {url}"):
        return
    a.out.emit(core.add(a.repo, name, url), lambda: a.out.success(f"Added remote {name} -> {url}"))


@remote.command("remove")
@click.argument("name")
@mutating
def remove_cmd(name: str) -> None:
    """Unregister remote NAME."""
    a = app()
    if dry_run_notice(f"remove remote {name}"):
        return
    a.out.emit(core.remove(a.repo, name), lambda: a.out.success(f"Removed remote {name}"))


@remote.command("list")
def list_cmd() -> None:
    """Show remotes and their URLs."""
    a = app()
    rows = core.list_remotes(a.repo)
    a.out.emit(
        rows,
        lambda: a.out.table(
            ["NAME", "URL", "PUSH URL"], [[r["name"], r["url"], r["push_url"]] for r in rows]
        ),
    )


@remote.command("fetch")
@click.argument("name", required=False)
@click.option("-a", "--all", "all_", is_flag=True, help="Fetch every remote.")
@click.option("--prune", is_flag=True, help="Delete remote-tracking branches that no longer exist.")
def fetch_cmd(name: str | None, all_: bool, prune: bool) -> None:
    """Fetch from NAME (default: the branch's remote)."""
    a = app()
    data = core.fetch(a.repo, name, all_=all_, prune=prune)
    a.out.emit(data, lambda: a.out.success(f"Fetched {data['remote']}"))


@remote.command("push")
@click.argument("name", required=False)
@click.option("-b", "--branch", help="Branch to push (default: current).")
@click.option("-f", "--force", is_flag=True, help="Force, safely (--force-with-lease).")
@click.option("--set-upstream", is_flag=True, help="Make the remote branch the upstream.")
@click.option("--tags", is_flag=True, help="Also push annotated tags reachable from the branch.")
@mutating
def push_cmd(
    name: str | None, branch: str | None, force: bool, set_upstream: bool, tags: bool
) -> None:
    """Push a branch to NAME (default: origin)."""
    a = app()
    if dry_run_notice(f"push {branch or 'current branch'} to {name or 'origin'}"):
        return
    if force and not a.ask(f"Force-push to {name or 'origin'}? Remote commits may be replaced."):
        from pygitc.errors import DeclinedError

        raise DeclinedError("Cancelled.")
    data = core.push(a.repo, name, branch=branch, force=force, set_upstream=set_upstream, tags=tags)
    a.out.emit(data, lambda: a.out.success(f"Pushed {data['branch']} to {data['remote']}"))


@remote.command("pull")
@click.argument("name", required=False)
@click.option("-b", "--branch", help="Remote branch to pull.")
@click.option("--rebase", is_flag=True, help="Rebase instead of merge.")
@mutating
def pull_cmd(name: str | None, branch: str | None, rebase: bool) -> None:
    """Fetch from NAME and merge (or rebase) into the current branch."""
    a = app()
    if dry_run_notice(f"pull from {name or 'upstream'}"):
        return
    data = core.pull(a.repo, name, branch=branch, rebase=rebase)
    msg = (
        "Already up to date"
        if data["from"] == data["to"]
        else f"Updated {data['from'][:7]}..{data['to'][:7]}"
    )
    a.out.emit(data, lambda: a.out.success(msg))
