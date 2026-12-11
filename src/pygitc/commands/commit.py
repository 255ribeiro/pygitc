"""``pygitc commit``: create, list, show, reset."""

from __future__ import annotations

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import commit as core
from pygitc.errors import DeclinedError

commit = group("commit", "Create and inspect commits.", aliases={"log": "list"})


@commit.command("create")
@click.option("-m", "--message", required=True, help="Commit message.")
@click.option("--amend", is_flag=True, help="Replace the last commit.")
@click.option("--author", metavar='"NAME <EMAIL>"', help="Override the author.")
@click.option("--allow-empty", is_flag=True, help="Allow a commit with no changes.")
@click.option("-a", "--all", "all_", is_flag=True, help="Stage modified tracked files first.")
@mutating
def create_cmd(
    message: str, amend: bool, author: str | None, allow_empty: bool, all_: bool
) -> None:
    """Commit the staged changes."""
    a = app()
    if author:
        core.parse_author(author)
    if dry_run_notice(("amend the last commit" if amend else "create a commit") + f": {message!r}"):
        return
    data = core.create(
        a.repo, message, amend=amend, author=author, allow_empty=allow_empty, all_=all_
    )
    a.out.emit(data, lambda: a.out.success(f"[{data['short']}] {data['message'].splitlines()[0]}"))


FORMATS = ("oneline", "short", "full")


@commit.command("list")
@click.argument("paths", nargs=-1)
@click.option("-l", "--limit", type=click.IntRange(min=1), help="At most N commits.")
@click.option("--format", "fmt", type=click.Choice(FORMATS), default="oneline", show_default=True)
@click.option("--ref", default="HEAD", show_default=True, help="Start from this ref.")
def list_cmd(paths: tuple[str, ...], limit: int | None, fmt: str, ref: str) -> None:
    """Show history, optionally only commits touching PATHS."""
    a = app()
    rows = core.list_commits(a.repo, limit=limit, paths=paths, ref=ref)

    def human() -> None:
        for r in rows:
            if fmt == "oneline":
                a.out.echo(f"{r['short']} {r['subject']}")
            elif fmt == "short":
                a.out.echo(f"{r['short']} {r['date'][:10]} {r['author']:<20} {r['subject']}")
            else:
                a.out.echo(
                    f"commit {r['sha']}\nAuthor: {r['author']} <{r['email']}>\nDate:   {r['date']}\n\n    {r['subject']}\n"
                )

    a.out.emit(rows, human)


@commit.command("show")
@click.argument("ref", default="HEAD")
def show_cmd(ref: str) -> None:
    """Show commit REF (default HEAD)."""
    a = app()
    data = core.show(a.repo, ref)

    def human() -> None:
        a.out.echo(
            f"commit {data['sha']}\nAuthor: {data['author']} <{data['email']}>\nDate:   {data['date']}\n"
        )
        for line in data["message"].splitlines():
            a.out.echo(f"    {line}")
        a.out.echo()
        a.out.echo(data["patch"])

    a.out.emit(data, human)


@commit.command("reset")
@click.argument("ref")
@click.option("--soft", "mode", flag_value="soft", help="Keep index and working tree.")
@click.option(
    "--mixed", "mode", flag_value="mixed", default=True, help="Keep working tree (default)."
)
@click.option("--hard", "mode", flag_value="hard", help="Discard everything. Asks first.")
@mutating
def reset_cmd(ref: str, mode: str) -> None:
    """Move the current branch to REF."""
    a = app()
    if dry_run_notice(f"reset --{mode} to {ref}"):
        return
    if mode == "hard" and not a.ask(f"Reset --hard to {ref}? Uncommitted changes will be lost."):
        raise DeclinedError("Cancelled.")
    data = core.reset(a.repo, ref, mode=mode)
    a.out.emit(data, lambda: a.out.success(f"HEAD is now at {data['to'][:7]} ({mode})"))
