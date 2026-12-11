"""Top-level ``init``, ``clone`` and ``status``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click

from pygitc.commands._common import app, dry_run_notice, mutating
from pygitc.core import setup as core
from pygitc.core.status import status as core_status


@click.command("init")
@click.argument("path", required=False, type=click.Path(file_okay=False))
@click.option("--bare", is_flag=True, help="Create a bare repository (no work tree).")
@click.option("-b", "--initial-branch", metavar="BRANCH", help="Name of the first branch.")
@mutating
def init_cmd(path: str | None, bare: bool, initial_branch: str | None) -> None:
    """Initialize a new repository in PATH (default: the current folder)."""
    a = app()
    target = (a.cwd / path) if path else a.cwd
    if dry_run_notice(f"initialize a repository in {target}"):
        return
    data = core.init(target, bare=bare, initial_branch=initial_branch)
    verb = "Reinitialized" if data["reinitialized"] else "Initialized"
    a.out.emit(
        data, lambda: a.out.success(f"{verb} {'bare ' if bare else ''}repository in {data['path']}")
    )


@click.command("clone")
@click.argument("url")
@click.argument("directory", required=False, type=click.Path(file_okay=False))
@click.option("--depth", type=click.IntRange(min=1), help="Shallow clone with N commits.")
@click.option("-b", "--branch", help="Branch to check out.")
@click.option("--recursive", is_flag=True, help="Also clone submodules.")
@mutating
def clone_cmd(
    url: str, directory: str | None, depth: int | None, branch: str | None, recursive: bool
) -> None:
    """Clone URL into DIRECTORY (default: a folder named after the repository)."""
    a = app()
    if dry_run_notice(f"clone {url}"):
        return
    data = core.clone(
        url,
        Path(directory) if directory else None,
        a.cwd,
        depth=depth,
        branch=branch,
        recursive=recursive,
    )
    a.out.emit(data, lambda: a.out.success(f"Cloned {url} into {data['path']}"))


_CHANGE = {
    "M": "modified",
    "A": "added",
    "D": "deleted",
    "R": "renamed",
    "C": "copied",
    "T": "type changed",
}


@click.command("status")
@click.option("-s", "--short", is_flag=True, help="One line per file.")
def status_cmd(short: bool) -> None:
    """Show the working-tree status (use the global --json for scripts)."""
    a = app()
    data = core_status(a.repo)

    def human() -> None:
        o = a.out
        if short:
            for e in data["staged"]:
                o.echo(f"{e['change']}  {e['path']}")
            for e in data["unstaged"]:
                o.echo(f" {e['change']} {e['path']}")
            for p in data["conflicts"]:
                o.echo(f"UU {p}")
            for p in data["untracked"]:
                o.echo(f"?? {p}")
            return
        if data["detached"]:
            o.echo("HEAD detached")
        else:
            line = f"On branch {data['branch']}"
            if data["upstream"]:
                line += f" (tracking {data['upstream']}, ahead {data['ahead']}, behind {data['behind']})"
            o.echo(line)
        if data["operation"]:
            o.warn(f"A {data['operation']} is in progress.")
        _section(
            o,
            "Staged",
            [f"{_CHANGE.get(e['change'], e['change'])}: {e['path']}" for e in data["staged"]],
        )
        _section(
            o,
            "Not staged",
            [f"{_CHANGE.get(e['change'], e['change'])}: {e['path']}" for e in data["unstaged"]],
        )
        _section(o, "Conflicts", data["conflicts"])
        _section(o, "Untracked", data["untracked"])
        if data["clean"]:
            o.echo("Nothing to commit, working tree clean.")

    a.out.emit(data, human)


def _section(o: Any, title: str, lines: list[str]) -> None:
    if lines:
        o.echo(f"\n{title}:")
        for line in lines:
            o.echo(f"    {line}")
