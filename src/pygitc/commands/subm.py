"""``pygitc subm``: submodules, safely.

Every command that changes something builds a plan first, shows it, asks once, then runs
it as a transaction (rollback on failure). ``--dry-run`` shows the plan and stops.
"""

from __future__ import annotations

from typing import Any

import click

from pygitc.commands._common import app, dry_run_notice, group, mutating, rel_path
from pygitc.core.submodule import actions, executor, inspect
from pygitc.core.submodule.models import Plan
from pygitc.core.submodule.planner import (
    AddOptions,
    build_add_plan,
    build_remove_plan,
    build_set_url_plan,
)
from pygitc.errors import DeclinedError

subm = group(
    "subm",
    "Add, convert, inspect, update and remove submodules.",
    aliases={"rm": "remove", "ls": "list"},
)


def _run_plan(plan: Plan, *, recovery: str | None = None) -> None:
    """Show the plan, ask once, execute, report."""
    a = app()
    if a.json:
        if a.dry_run:
            a.out.emit({"dry_run": True, "plan": plan.to_dict()})
            return
    else:
        executor.render(plan, a.out)
        if a.dry_run:
            a.out.info("\n[dry-run] nothing was changed.")
            return
        a.out.echo()
    if not a.ask(plan.prompt):
        raise DeclinedError("Cancelled: nothing was changed.")
    executor.execute(plan, a.out, recovery_hint=recovery)
    for note in plan.notes:
        a.out.info(note)
    a.out.emit({"plan": plan.to_dict(), "result": plan.result}, lambda: a.out.success("Done."))


# ------------------------------------------------------------------------------ add

ADD_HELP = """Add a submodule at PATH, whatever is there now.

\b
PATH is inspected first and handled by its state:
  missing           asks "Create it?", then clones -u URL into it, or, without
                    a URL, initializes a new repository with one empty commit
  empty folder      same, without the question
  tracked folder    converted: its history is extracted (git subtree split)
                    into a new repository that replaces the folder; with
                    --fresh, one snapshot commit instead
  untracked folder  a new repository is created from the files (one commit)
  nested repo       a folder with its own .git is adopted as-is
  ignored folder    like untracked, only with --force-ignored

\b
Untracked and ignored files inside the folder are carried over into the
submodule's work tree. Without -u URL the submodule URL is the placeholder
./PATH until `pygitc subm url set PATH URL --push`.

\b
Safety: a backup ref refs/pygitc/backup/<time> is written first, the plan is
shown and confirmed once, and any failure undoes every completed step.
"""


@subm.command("add", help=ADD_HELP)
@click.argument("path")
@click.option("-u", "--url", help="Remote URL of the submodule.")
@click.option(
    "-b", "--branch", help="Branch to track (also the new repository's branch; default main)."
)
@click.option("--name", help="Submodule name (default: PATH).")
@click.option(
    "--fresh", is_flag=True, help="Tracked folder: start from one snapshot commit, not its history."
)
@click.option(
    "--depth",
    type=click.IntRange(min=1),
    help="Shallow-clone URL with N commits (new folder only).",
)
@click.option(
    "--push/--no-push",
    default=None,
    help="Push the new history to URL (default: when URL is empty).",
)
@click.option("--force-push", is_flag=True, help="Push even if the remote already has commits.")
@click.option("--allow-dirty", is_flag=True, help="Allow uncommitted changes outside PATH.")
@click.option("--force-ignored", is_flag=True, help="Import a folder the parent ignores.")
@click.option(
    "--keep-backup/--drop-backup",
    default=True,
    show_default=True,
    help="Keep the backup ref afterwards.",
)
@click.option("--no-commit", is_flag=True, help="Stage the change but do not commit.")
@click.option("-m", "--message", help="Commit message in the parent.")
@mutating
def add_cmd(
    path: str,
    url: str | None,
    branch: str | None,
    name: str | None,
    fresh: bool,
    depth: int | None,
    push: bool | None,
    force_push: bool,
    allow_dirty: bool,
    force_ignored: bool,
    keep_backup: bool,
    no_commit: bool,
    message: str | None,
) -> None:
    a = app()
    opts = AddOptions(
        path=rel_path(path),
        url=url,
        branch=branch,
        name=name,
        fresh=fresh,
        depth=depth,
        push=push,
        force_push=force_push,
        allow_dirty=allow_dirty,
        force_ignored=force_ignored,
        keep_backup=keep_backup,
        commit=not no_commit,
        message=message,
    )
    plan, _info = build_add_plan(a.repo, opts, a.out)
    _run_plan(plan, recovery="Restore with: git reset --hard <backup ref shown above>")


# ------------------------------------------------------------------------------ remove


@subm.command("remove")
@click.argument("path")
@click.option(
    "--keep-files", is_flag=True, help="Turn the submodule back into a plain tracked folder."
)
@click.option(
    "-f", "--force", is_flag=True, help="Remove even with uncommitted changes in the submodule."
)
@click.option(
    "--keep-backup/--drop-backup",
    default=True,
    show_default=True,
    help="Keep the backup ref and the submodule's git directory.",
)
@click.option("--no-commit", is_flag=True, help="Stage the change but do not commit.")
@click.option("-m", "--message", help="Commit message in the parent.")
@mutating
def remove_cmd(
    path: str,
    keep_files: bool,
    force: bool,
    keep_backup: bool,
    no_commit: bool,
    message: str | None,
) -> None:
    """Remove the submodule at PATH completely.

    \b
    Deinitializes it, removes the gitlink and its .gitmodules entry (and the file
    when it becomes empty), and moves .git/modules/<name> to a backup location
    (deleted with --drop-backup). With --keep-files the files stay as normal
    tracked files of the parent.
    """
    a = app()
    plan = build_remove_plan(
        a.repo,
        rel_path(path),
        a.out,
        keep_files=keep_files,
        force=force,
        commit=not no_commit,
        keep_backup=keep_backup,
        message=message,
    )
    _run_plan(plan)


# ------------------------------------------------------------------------------ list/status

STATE_HELP = {
    "ok": "checked out at the recorded commit",
    "uninitialized": "run `pygitc subm update --init`",
    "modified": "checked out commit differs from the recorded one",
    "dirty": "uncommitted changes inside",
    "out-of-sync": "URL in .git/config differs; run `pygitc subm sync`",
    "local-only-url": "no remote yet; run `pygitc subm url set`",
    "missing": "in .gitmodules but not in the index",
    "no-gitmodules-entry": "gitlink without a .gitmodules entry",
}


@subm.command("list")
def list_cmd() -> None:
    """List submodules with their state."""
    a = app()
    rows = [s.to_dict() for s in inspect.list_submodules(a.repo)]

    def human() -> None:
        if not rows:
            a.out.echo("No submodules.")
            return
        a.out.table(
            ["PATH", "NAME", "STATE", "RECORDED", "BRANCH", "URL"],
            [
                [
                    r["path"],
                    r["name"],
                    r["state"],
                    (r["recorded_sha"] or "-")[:10],
                    r["branch"] or "-",
                    r["url"] or "-",
                ]
                for r in rows
            ],
        )

    a.out.emit(rows, human)


@subm.command("status")
@click.argument("paths", nargs=-1)
def status_cmd(paths: tuple[str, ...]) -> None:
    """Detailed state of each submodule (or only PATHS)."""
    a = app()
    wanted = {rel_path(p) for p in paths}
    infos = [s for s in inspect.list_submodules(a.repo) if not wanted or s.path in wanted]
    data = [inspect.detailed_status(a.repo, s) for s in infos]

    def human() -> None:
        if not data:
            a.out.echo("No submodules.")
        for d in data:
            a.out.heading(f"{d['path']}  [{d['state']}]  {STATE_HELP.get(d['state'], '')}")
            a.out.echo(f"  name      : {d['name']}")
            a.out.echo(
                f"  url       : {d['url']}"
                + (
                    f"  (.git/config: {d['config_url']})"
                    if d["config_url"] and d["config_url"] != d["url"]
                    else ""
                )
            )
            a.out.echo(f"  recorded  : {d['recorded_sha']}")
            a.out.echo(f"  checked out: {d['head_sha']}")
            if d["branch"] or d["current_branch"]:
                a.out.echo(
                    f"  branch    : tracks {d['branch'] or '-'}, on {d['current_branch'] or 'detached HEAD'}"
                )
            if d["ahead"] is not None:
                a.out.echo(f"  vs origin : ahead {d['ahead']}, behind {d['behind']}")
            for line in d["changed_files"]:
                a.out.echo(f"  changed   : {line}")

    a.out.emit(data, human)


# ------------------------------------------------------------------------------ update/sync/absorb/foreach


@subm.command("update")
@click.argument("paths", nargs=-1)
@click.option("--init", is_flag=True, help="Initialize submodules that are not yet.")
@click.option("--recursive", is_flag=True, help="Also update nested submodules.")
@click.option("--remote", is_flag=True, help="Move to the latest commit of the tracked branch.")
@click.option("--jobs", type=click.IntRange(min=1), help="Fetch N submodules in parallel.")
@click.option("--depth", type=click.IntRange(min=1), help="Shallow fetch depth.")
@mutating
def update_cmd(
    paths: tuple[str, ...],
    init: bool,
    recursive: bool,
    remote: bool,
    jobs: int | None,
    depth: int | None,
) -> None:
    """Check out the recorded commit in each submodule (or the latest with --remote)."""
    a = app()
    rels = tuple(rel_path(p) for p in paths)
    if dry_run_notice("update " + (", ".join(rels) or "all submodules")):
        return
    rows = actions.update(
        a.repo, rels, init=init, recursive=recursive, remote=remote, jobs=jobs, depth=depth
    )

    def human() -> None:
        for r in rows:
            a.out.echo(f"{r['path']}: {r['state']} {(r['head_sha'] or '')[:10]}")

    a.out.emit(rows, human)


@subm.command("sync")
@click.argument("paths", nargs=-1)
@click.option("--recursive", is_flag=True, help="Also sync nested submodules.")
@mutating
def sync_cmd(paths: tuple[str, ...], recursive: bool) -> None:
    """Copy the URLs from .gitmodules into .git/config and the submodules' origin."""
    a = app()
    rels = tuple(rel_path(p) for p in paths)
    if dry_run_notice("sync submodule URLs"):
        return
    actions.sync(a.repo, rels, recursive=recursive)
    a.out.emit(
        {"synced": list(rels) or "all"}, lambda: a.out.success("Submodule URLs synchronized.")
    )


@subm.command("absorb")
@click.argument("paths", nargs=-1)
@mutating
def absorb_cmd(paths: tuple[str, ...]) -> None:
    """Move submodule .git folders into the parent's .git/modules."""
    a = app()
    rels = tuple(rel_path(p) for p in paths)
    if dry_run_notice("absorb submodule git directories"):
        return
    actions.absorb(a.repo, rels)
    a.out.emit(
        {"absorbed": list(rels) or "all"}, lambda: a.out.success("Git directories absorbed.")
    )


@subm.command("foreach", context_settings={"ignore_unknown_options": True})
@click.option("--recursive", is_flag=True, help="Also run in nested submodules.")
@click.argument("command", nargs=-1, required=True, type=click.UNPROCESSED)
def foreach_cmd(recursive: bool, command: tuple[str, ...]) -> None:
    """Run COMMAND in every initialized submodule: pygitc subm foreach -- git status -s

    The variables PYGITC_SM_NAME and PYGITC_SM_PATH are set. The exit code is 1 when the
    command failed in any submodule.
    """
    a = app()
    results = actions.foreach(
        a.repo, command, recursive=recursive, on_enter=lambda p: a.out.heading(f"Entering '{p}'")
    )
    failed = [r for r in results if r["exit_code"] != 0]
    a.out.emit(
        results,
        lambda: (
            a.out.warn(f"failed in: {', '.join(r['path'] for r in failed)}") if failed else None
        ),
    )
    if failed:
        raise click.exceptions.Exit(1)


# ------------------------------------------------------------------------------ url / branch

url_group = group("url", "Read or change a submodule's URL.")
subm.add_command(url_group)


@url_group.command("get")
@click.argument("path")
def url_get(path: str) -> None:
    """Print the URL of the submodule at PATH."""
    a = app()
    s = inspect.find_submodule(a.repo, rel_path(path))
    a.out.emit({"path": s.path, "url": s.url}, lambda: a.out.echo(s.url or ""))


@url_group.command("set")
@click.argument("path")
@click.argument("url")
@click.option("--push", is_flag=True, help="Push the submodule's branch to the new URL.")
@click.option("--force-push", is_flag=True, help="Push with --force.")
@click.option("--no-commit", is_flag=True, help="Stage .gitmodules but do not commit.")
@click.option("-m", "--message", help="Commit message in the parent.")
@mutating
def url_set(
    path: str, url: str, push: bool, force_push: bool, no_commit: bool, message: str | None
) -> None:
    """Change the URL of the submodule at PATH (.gitmodules, .git/config and its origin)."""
    a = app()
    plan = build_set_url_plan(
        a.repo,
        rel_path(path),
        url,
        a.out,
        push=push or force_push,
        force_push=force_push,
        commit=not no_commit,
        message=message,
    )
    _run_plan(plan)


branch_group = group("branch", "Read or change the branch a submodule tracks.")
subm.add_command(branch_group)


@branch_group.command("get")
@click.argument("path")
def branch_get(path: str) -> None:
    """Print the tracked branch of the submodule at PATH."""
    a = app()
    value = actions.get_branch(a.repo, rel_path(path))
    a.out.emit({"path": path, "branch": value}, lambda: a.out.echo(value or "(none)"))


def _set_branch(path: str, branch: str | None, no_commit: bool) -> None:
    a = app()
    rel = rel_path(path)
    if dry_run_notice(
        f"set tracked branch of {rel} to {branch}" if branch else f"unset tracked branch of {rel}"
    ):
        return
    data: dict[str, Any] = actions.set_branch(a.repo, rel, branch, commit=not no_commit)
    a.out.emit(
        data,
        lambda: a.out.success(
            f"{rel} now tracks {branch}" if branch else f"{rel} tracks no branch"
        ),
    )


@branch_group.command("set")
@click.argument("path")
@click.argument("branch")
@click.option("--no-commit", is_flag=True, help="Stage .gitmodules but do not commit.")
@mutating
def branch_set(path: str, branch: str, no_commit: bool) -> None:
    """Make the submodule at PATH track BRANCH (used by `subm update --remote`)."""
    _set_branch(path, branch, no_commit)


@branch_group.command("unset")
@click.argument("path")
@click.option("--no-commit", is_flag=True, help="Stage .gitmodules but do not commit.")
@mutating
def branch_unset(path: str, no_commit: bool) -> None:
    """Stop tracking a branch for the submodule at PATH."""
    _set_branch(path, None, no_commit)
