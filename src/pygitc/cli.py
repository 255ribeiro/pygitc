"""Root command group, global options and error handling."""

from __future__ import annotations

import logging
import sys
from typing import Any

import click
from git.exc import GitCommandError

from pygitc import __version__
from pygitc.commands import branch, commit, config, ops, remote, setup, stage, stash, subm, tag
from pygitc.commands._common import AliasGroup
from pygitc.context import AppContext
from pygitc.core.repo import git_version, require_git_version
from pygitc.core.submodule.executor import describe_error
from pygitc.errors import ExitCode, PygitcError
from pygitc.output import Output


class RootGroup(AliasGroup):
    """Turns pygitc and git errors into a message + documented exit code."""

    def invoke(self, ctx: click.Context) -> Any:
        try:
            return super().invoke(ctx)
        except PygitcError as exc:
            _out(ctx).error(exc.message, exc.hint)
            ctx.exit(int(exc.exit_code))
        except GitCommandError as exc:
            _out(ctx).error(describe_error(exc))
            ctx.exit(int(ExitCode.GIT_FAILED))
        except KeyboardInterrupt:  # pragma: no cover
            _out(ctx).error("Interrupted.")
            ctx.exit(130)
        finally:
            obj = ctx.find_object(AppContext)
            if obj is not None and obj._resolved is not None:
                obj._resolved.repo.close()  # stop GitPython's helper processes


def _out(ctx: click.Context) -> Output:
    obj = ctx.find_object(AppContext)
    return obj.out if obj is not None else Output()


def _print_version(ctx: click.Context, _param: click.Parameter, value: bool) -> None:
    if not value or ctx.resilient_parsing:
        return
    import git

    try:
        gv = ".".join(map(str, git_version()))
    except PygitcError:
        gv = "not found"
    click.echo(f"pygitc {__version__} (GitPython {git.__version__}, git {gv})")
    ctx.exit()


def _setup_verbose() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("  $ %(message)s"))
    log = logging.getLogger("git.cmd")
    log.addHandler(handler)
    log.setLevel(logging.DEBUG)


@click.group(
    cls=RootGroup,
    context_settings={"help_option_names": ["-h", "--help"], "max_content_width": 100},
)
@click.option(
    "-r",
    "--repo",
    "repo_opt",
    envvar="PYGITC_REPO",
    metavar="PATH",
    help="Repository to work on. Default: the current folder; if it is not a repository, "
    "a repository in a parent folder is used after confirmation.",
)
@click.option("--json", "json_mode", is_flag=True, help="Machine-readable JSON on stdout.")
@click.option("-q", "--quiet", is_flag=True, help="Only errors and warnings.")
@click.option("-v", "--verbose", is_flag=True, help="Print every git command that runs.")
@click.option("--no-color", is_flag=True, envvar="NO_COLOR", help="Disable colors.")
@click.option("--dry-run", is_flag=True, help="Show what would happen; change nothing.")
@click.option("-y", "--yes", is_flag=True, envvar="PYGITC_YES", help="Answer yes to every prompt.")
@click.option(
    "--version",
    is_flag=True,
    expose_value=False,
    is_eager=True,
    callback=_print_version,
    help="Show pygitc, GitPython and git versions.",
)
@click.pass_context
def cli(
    ctx: click.Context,
    repo_opt: str | None,
    json_mode: bool,
    quiet: bool,
    verbose: bool,
    no_color: bool,
    dry_run: bool,
    yes: bool,
) -> None:
    """pygitc - a friendly, safe Git CLI.

    \b
    Commands follow one shape:  pygitc <group> <verb> <thing> [options]
    Examples:
      pygitc status
      pygitc branch create feature/x --switch
      pygitc subm add libs/foo -u https://example.com/foo.git
      pygitc --dry-run subm add vendor/lib
    """
    ctx.obj = AppContext(
        repo_opt=repo_opt,
        json=json_mode,
        quiet=quiet,
        verbose=verbose,
        color=not no_color,
        dry_run=dry_run,
        yes=yes,
    )
    if verbose:
        _setup_verbose()
    require_git_version()


for command in (
    setup.init_cmd,
    setup.clone_cmd,
    setup.status_cmd,
    branch.branch,
    stage.stage,
    commit.commit,
    remote.remote,
    tag.tag,
    stash.stash,
    ops.merge,
    ops.rebase,
    ops.cherry_pick,
    subm.subm,
    config.config,
):
    cli.add_command(command)


def main() -> None:
    cli(prog_name="pygitc")


if __name__ == "__main__":  # pragma: no cover
    main()
