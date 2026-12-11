"""Generate docs/reference/cli.md from the Click command tree.

Run:  poetry run python scripts/gen_cli_docs.py           (writes the file)
      poetry run python scripts/gen_cli_docs.py --check   (exit 1 if the file is stale; CI)
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import click

from pygitc.cli import cli

OUT = Path(__file__).resolve().parent.parent / "docs" / "reference" / "cli.md"

HEADER = """# CLI reference

!!! note "Generated file"
    This page is generated from the command definitions by `scripts/gen_cli_docs.py`.
    Do not edit it by hand: run `poetry run python scripts/gen_cli_docs.py`.

Every command accepts `-h/--help`. Global options go **before** the group name:
`pygitc [GLOBAL OPTIONS] <group> <verb> ...`. Commands that change something also accept
`--dry-run` and `-y/--yes` after the verb.

"""


def _param_row(p: click.Parameter) -> str | None:
    if isinstance(p, click.Argument):
        return None
    assert isinstance(p, click.Option)
    if p.hidden or p.name in {"help"}:
        return None
    names = ", ".join(f"`{o}`" for o in [*p.opts, *p.secondary_opts])
    kind = "" if p.is_flag else f" `{p.make_metavar(click.Context(click.Command('x')))}`"
    help_text = (p.help or "").replace("|", "\\|").replace("\n", " ")
    default = ""
    if p.show_default and p.default not in (None, False):
        default = f" *(default: `{p.default}`)*"
    if p.envvar:
        default += f" *(env: `{p.envvar}`)*"
    return f"| {names}{kind} | {help_text}{default} |"


def _usage(cmd: click.Command, path: list[str]) -> str:
    ctx = click.Context(cmd, info_name=" ".join(path))
    pieces = cmd.collect_usage_pieces(ctx)
    return " ".join([*path, *pieces])


def _render(cmd: click.Command, path: list[str], level: int, out: list[str]) -> None:
    title = " ".join(path)
    out.append(f"{'#' * min(level, 6)} `{title}`\n")
    doc = "\n".join(
        line for line in inspect.cleandoc(cmd.help or "").splitlines() if line.strip() != "\b"
    )
    if doc:
        out.append(_as_markdown(doc) + "\n")
    out.append(f"```text\n{_usage(cmd, path)}\n```\n")
    rows = [r for r in (_param_row(p) for p in cmd.params) if r]
    if rows:
        out.append("| Option | Description |\n|---|---|")
        out.extend(rows)
        out.append("")
    if isinstance(cmd, click.Group):
        for name in sorted(cmd.list_commands(click.Context(cmd))):
            sub = cmd.get_command(click.Context(cmd), name)
            if sub is not None and not sub.hidden:
                _render(sub, [*path, name], level + 1, out)


def _as_markdown(doc: str) -> str:
    """Keep Click's \\b preformatted blocks readable: indent-heavy lines become a code block."""
    lines = doc.splitlines()
    result: list[str] = []
    block: list[str] = []
    for line in lines:
        if line.startswith("  "):
            block.append(line)
            continue
        if block:
            result += ["", "```text", *block, "```", ""]
            block = []
        result.append(line)
    if block:
        result += ["", "```text", *block, "```", ""]
    return "\n".join(result)


def generate() -> str:
    out: list[str] = [HEADER]
    _render(cli, ["pygitc"], 2, out)
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    text = generate()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"{OUT} is out of date: run python scripts/gen_cli_docs.py", file=sys.stderr)
            return 1
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
