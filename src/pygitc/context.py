"""Per-invocation application state shared by every command (``click.Context.obj``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import click
import git

from pygitc.core.repo import ResolvedRepo, resolve_repo
from pygitc.output import Output
from pygitc.prompts import confirm


@dataclass
class AppContext:
    repo_opt: str | None = None
    json: bool = False
    quiet: bool = False
    verbose: bool = False
    color: bool = True
    dry_run: bool = False
    yes: bool = False
    cwd: Path = field(default_factory=Path.cwd)
    _resolved: ResolvedRepo | None = None
    _out: Output | None = None

    @property
    def out(self) -> Output:
        if self._out is None:
            self._out = Output(json_mode=self.json, quiet=self.quiet, color=self.color)
        return self._out

    @property
    def resolved(self) -> ResolvedRepo:
        """The repository, resolved lazily so commands like ``init`` never trigger a lookup."""
        if self._resolved is None:
            self._resolved = resolve_repo(
                self.cwd,
                self.repo_opt,
                confirm=lambda q: confirm(q, yes=self.yes, default=True),
            )
            if self._resolved.how == "uptree":
                self.out.info(f"Using repository {self._resolved.root}")
        return self._resolved

    @property
    def repo(self) -> git.Repo:
        return self.resolved.repo

    def ask(self, question: str, *, default: bool = False) -> bool:
        return confirm(question, yes=self.yes, default=default)


def get_app(ctx: click.Context | None = None) -> AppContext:
    ctx = ctx or click.get_current_context()
    obj = ctx.find_object(AppContext)
    if obj is None:  # pragma: no cover - only when commands are invoked without the root group
        obj = ctx.ensure_object(AppContext)
    return obj
