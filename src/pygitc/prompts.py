"""Confirmation prompts that are safe in scripts.

Rules (see docs/guide/global-options.md):

* ``--yes`` answers every prompt with "yes" without asking;
* when stdin is not a terminal and ``--yes`` was not given, pygitc refuses instead of
  hanging, with exit code 4;
* otherwise the question is asked on stderr so ``--json`` output on stdout stays clean.

``PYGITC_INTERACTIVE=1`` forces interactive mode (used by the test-suite), ``0`` forces
non-interactive mode.
"""

from __future__ import annotations

import os
import sys

import click

from pygitc.errors import ConfirmationRequiredError


def is_interactive() -> bool:
    forced = os.environ.get("PYGITC_INTERACTIVE", "").strip().lower()
    if forced in {"1", "true", "yes"}:
        return True
    if forced in {"0", "false", "no"}:
        return False
    try:
        return sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False


def env_yes() -> bool:
    return os.environ.get("PYGITC_YES", "").strip().lower() in {"1", "true", "yes"}


def confirm(message: str, *, yes: bool, default: bool = False) -> bool:
    """Ask ``message``; return the answer. Raises if an answer is impossible to get."""
    if yes or env_yes():
        return True
    if not is_interactive():
        raise ConfirmationRequiredError(
            f"Confirmation required: {message}",
            hint="Re-run with --yes (or set PYGITC_YES=1) to accept, or --dry-run to preview.",
        )
    return click.confirm(message, default=default, err=True)
