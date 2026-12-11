"""``pygitc merge|rebase|cherry-pick``: the same five verbs for each.

start, status, continue, skip (rebase/cherry-pick), abort.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating
from pygitc.core import ops as core


def _report(data: dict[str, Any]) -> None:
    a = app()
    op = data["operation"]

    def human() -> None:
        if data["state"] == "conflict":
            a.out.warn(f"{op} stopped with conflicts in:")
            for p in data["conflicts"]:
                a.out.echo(f"    {p}")
            a.out.info(
                f"Resolve them, `pygitc stage add <paths>`, then `pygitc {op} continue` "
                f"(or `pygitc {op} abort`)."
            )
        elif data["state"] == "aborted":
            a.out.success(f"{op} aborted.")
        else:
            a.out.success(f"{op} complete. HEAD is {str(data.get('head'))[:7]}")

    a.out.emit(data, human)
    if data["state"] == "conflict":
        raise click.exceptions.Exit(1)


def _add_common(grp: click.Group, op: core.Op, *, with_skip: bool) -> None:
    @grp.command("status")
    def status_cmd() -> None:
        """Is the operation in progress, and which files conflict?"""
        a = app()
        data = core.status(a.repo, op)

        def human() -> None:
            if not data["in_progress"]:
                a.out.echo(f"No {op} in progress.")
                return
            a.out.echo(f"A {op} is in progress.")
            for p in data["conflicts"]:
                a.out.echo(f"    conflict: {p}")

        a.out.emit(data, human)

    def make(name: str, fn: Callable[..., dict[str, Any]], doc: str) -> None:
        @grp.command(name, help=doc)
        @mutating
        def cmd() -> None:
            a = app()
            if dry_run_notice(f"{op} {name}"):
                return
            _report(fn(a.repo, op))

    make("continue", core.continue_, f"Continue the {op} after resolving conflicts.")
    if with_skip:
        make("skip", core.skip, "Skip the current commit.")
    make("abort", core.abort, f"Cancel the {op} and restore the previous state.")


merge = group("merge", "Merge a branch into HEAD.")
rebase = group("rebase", "Rebase the current branch.")
cherry_pick = group("cherry-pick", "Apply existing commits to the current branch.")


@merge.command("start")
@click.argument("branch")
@click.option(
    "--strategy", "-s", metavar="STRATEGY", help="Merge strategy (ort, recursive, ours, ...)."
)
@click.option("--no-ff", is_flag=True, help="Always create a merge commit.")
@click.option("--squash", is_flag=True, help="Squash into staged changes; no merge commit.")
@mutating
def merge_start(branch: str, strategy: str | None, no_ff: bool, squash: bool) -> None:
    """Merge BRANCH into the current branch."""
    a = app()
    if dry_run_notice(f"merge {branch}"):
        return
    _report(core.start_merge(a.repo, branch, strategy=strategy, no_ff=no_ff, squash=squash))


@rebase.command("start")
@click.argument("onto")
@mutating
def rebase_start(onto: str) -> None:
    """Rebase the current branch onto ONTO."""
    a = app()
    if dry_run_notice(f"rebase onto {onto}"):
        return
    _report(core.start_rebase(a.repo, onto))


@cherry_pick.command("start")
@click.argument("shas", nargs=-1, required=True)
@click.option("--no-commit", is_flag=True, help="Apply the changes without committing.")
@mutating
def cherry_pick_start(shas: tuple[str, ...], no_commit: bool) -> None:
    """Apply commits SHAS to the current branch."""
    a = app()
    if dry_run_notice("cherry-pick " + " ".join(shas)):
        return
    _report(core.start_cherry_pick(a.repo, shas, no_commit=no_commit))


_add_common(merge, "merge", with_skip=False)
_add_common(rebase, "rebase", with_skip=True)
_add_common(cherry_pick, "cherry-pick", with_skip=True)
