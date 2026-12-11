"""Run a :class:`~pygitc.core.submodule.models.Plan` as a transaction.

Steps run in order. If one fails, every completed step is undone in reverse order and
:class:`~pygitc.errors.RolledBackError` (exit 7) is raised. If an undo fails too,
:class:`~pygitc.errors.RollbackFailedError` (exit 8) is raised with recovery instructions.
"""

from __future__ import annotations

from git.exc import GitCommandError

from pygitc.core.submodule.models import Plan, Step
from pygitc.errors import PygitcError, RollbackFailedError, RolledBackError
from pygitc.output import Output


def describe_error(exc: BaseException) -> str:
    if isinstance(exc, GitCommandError):
        detail = (exc.stderr or exc.stdout or "").strip()
        detail = detail.removeprefix("stderr: ").strip().strip("'").strip()
        cmd = " ".join(str(c) for c in (exc.command or [])[:4])
        return f"`{cmd}` failed: {detail}" if detail else f"`{cmd}` failed ({exc.status})"
    if isinstance(exc, PygitcError):
        return exc.message
    return f"{type(exc).__name__}: {exc}"


def render(plan: Plan, out: Output) -> None:
    """Print the plan for humans (what --dry-run shows and what the user confirms)."""
    if out.quiet:
        for w in plan.warnings:
            out.warn(w)
        return
    out.heading(plan.title)
    width = max((len(k) for k, _ in plan.summary), default=0)
    for key, value in plan.summary:
        out.echo(f"  {key.ljust(width)} : {value}")
    out.echo()
    out.echo("Steps:")
    for n, step in enumerate(plan.steps, 1):
        mark = "  [cannot be undone]" if step.irreversible else ""
        out.echo(f"  {n:>2}. {step.description}{mark}")
    for w in plan.warnings:
        out.warn(w)


def execute(plan: Plan, out: Output, *, recovery_hint: str | None = None) -> None:
    done: list[Step] = []
    total = len(plan.steps)
    for n, step in enumerate(plan.steps, 1):
        out.info(f"[{n}/{total}] {step.description}")
        try:
            step.do()
        except Exception as exc:
            if step.best_effort:
                out.warn(f"{step.description}: {describe_error(exc)}")
                continue
            # The failed step may have changed things before failing: undo it too.
            _rollback([*done, step], step, n, exc, out, recovery_hint)
        done.append(step)


def _rollback(
    done: list[Step],
    failed: Step,
    number: int,
    exc: Exception,
    out: Output,
    recovery_hint: str | None,
) -> None:
    reason = describe_error(exc)
    out.error(f"Step {number} failed: {failed.description}\n       {reason}")
    out.info("Rolling back completed steps...")
    problems: list[str] = []
    irreversible: list[str] = []
    for step in reversed(done):
        if step.irreversible:
            if step is not failed:
                irreversible.append(step.description)
            continue
        if step.undo is None:
            continue
        try:
            step.undo()
            if step is not failed:
                out.info(f"  undone: {step.description}")
        except Exception as undo_exc:
            problems.append(f"{step.description}: {describe_error(undo_exc)}")

    notes = ""
    if irreversible:
        notes = " These steps cannot be undone and were kept: " + "; ".join(irreversible) + "."
    if problems:
        raise RollbackFailedError(
            f"Step {number} failed ({reason}) and the rollback failed too: "
            + "; ".join(problems)
            + notes,
            hint=recovery_hint,
        ) from exc
    raise RolledBackError(
        f"Step {number} failed ({reason}). All completed steps were undone.{notes}",
        hint="Fix the cause above and run the command again (try --dry-run first).",
    ) from exc
