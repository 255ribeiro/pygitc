"""Human and JSON output.

Commands build plain data (dicts/lists) and hand it to :meth:`Output.emit` together with a
function that renders it for humans. With ``--json`` the data is printed as JSON on stdout
and the human renderer is skipped. Messages (info, warnings, errors) go to stderr when
``--json`` is active so stdout stays machine-readable.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any

import click


class Output:
    def __init__(self, *, json_mode: bool = False, quiet: bool = False, color: bool = True) -> None:
        self.json_mode = json_mode
        self.quiet = quiet
        self.color = color
        # None = let Click decide (no ANSI codes when the stream is not a terminal).
        self._color_arg: bool | None = None if color else False

    # -- plain messages -------------------------------------------------------------
    def _style(self, text: str, **styles: Any) -> str:
        return click.style(text, **styles) if self.color else text

    def echo(self, text: str = "") -> None:
        """Main human output (stdout). Suppressed in JSON mode."""
        if not self.json_mode:
            click.echo(text, color=self._color_arg)

    def info(self, text: str) -> None:
        if not self.quiet:
            click.echo(text, err=self.json_mode, color=self._color_arg)

    def success(self, text: str) -> None:
        if not self.quiet:
            click.echo(self._style(text, fg="green"), err=self.json_mode, color=self._color_arg)

    def warn(self, text: str) -> None:
        click.echo(self._style(f"warning: {text}", fg="yellow"), err=True, color=self._color_arg)

    def error(self, text: str, hint: str | None = None) -> None:
        click.echo(
            self._style(f"error: {text}", fg="red", bold=True), err=True, color=self._color_arg
        )
        if hint:
            click.echo(self._style(f"hint: {hint}", fg="cyan"), err=True, color=self._color_arg)

    def heading(self, text: str) -> None:
        self.echo(self._style(text, bold=True))

    # -- structured output -----------------------------------------------------------
    def emit(self, data: Any, human: Callable[[], None] | None = None) -> None:
        if self.json_mode:
            click.echo(json.dumps(data, indent=2, default=str))
        elif human is not None:
            human()

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
        if self.json_mode:
            return
        cells = [
            [str(c) for c in headers],
            *[[("" if c is None else str(c)) for c in r] for r in rows],
        ]
        widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
        for n, row in enumerate(cells):
            line = "  ".join(c.ljust(widths[i]) for i, c in enumerate(row)).rstrip()
            self.echo(self._style(line, bold=True) if n == 0 else line)
