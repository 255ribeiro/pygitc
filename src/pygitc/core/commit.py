"""Commits: create, list (history), show, reset."""

from __future__ import annotations

import re
from typing import Any

import git

from pygitc.core.repo import has_commits, run
from pygitc.errors import InvalidUsageError

AUTHOR_RE = re.compile(r"^\s*(?P<name>[^<>]+?)\s*<(?P<email>[^<>\s]+)>\s*$")
FIELD_SEP = "\x1f"
RECORD_SEP = "\x1e"


def parse_author(value: str) -> str:
    m = AUTHOR_RE.match(value)
    if not m:
        raise InvalidUsageError(
            f"Invalid --author '{value}'.",
            hint='Use the form --author "Jane Doe <jane@example.com>".',
        )
    return f"{m['name']} <{m['email']}>"


def create(
    repo: git.Repo,
    message: str,
    *,
    amend: bool = False,
    author: str | None = None,
    allow_empty: bool = False,
    all_: bool = False,
) -> dict[str, Any]:
    if not message.strip():
        raise InvalidUsageError("The commit message cannot be empty.")
    args = ["commit", "-q", "-m", message]
    if amend:
        args.append("--amend")
    if author:
        args += ["--author", parse_author(author)]
    if allow_empty:
        args.append("--allow-empty")
    if all_:
        args.append("-a")
    run(repo, *args)
    return show(repo, "HEAD", with_patch=False)


def list_commits(
    repo: git.Repo, *, limit: int | None, paths: tuple[str, ...], ref: str = "HEAD"
) -> list[dict[str, Any]]:
    if not has_commits(repo):
        return []
    fmt = FIELD_SEP.join(["%H", "%h", "%an", "%ae", "%aI", "%s"]) + RECORD_SEP
    args = ["log", f"--format={fmt}"]
    if limit:
        args.append(f"-n{limit}")
    out = run(repo, *args, ref, "--", *paths)
    result = []
    for rec in out.split(RECORD_SEP):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, short, name, email, date, subject = rec.split(FIELD_SEP)
        result.append(
            {
                "sha": sha,
                "short": short,
                "author": name,
                "email": email,
                "date": date,
                "subject": subject,
            }
        )
    return result


def show(repo: git.Repo, ref: str = "HEAD", *, with_patch: bool = True) -> dict[str, Any]:
    c = repo.commit(ref)
    data: dict[str, Any] = {
        "sha": c.hexsha,
        "short": c.hexsha[:7],
        "author": c.author.name,
        "email": c.author.email,
        "date": c.authored_datetime.isoformat(),
        "message": str(c.message).rstrip("\n"),
        "parents": [p.hexsha for p in c.parents],
    }
    if with_patch:
        data["stat"] = run(repo, "show", "--stat", "--format=", ref)
        data["patch"] = run(repo, "show", "--format=", ref)
    return data


def reset(repo: git.Repo, ref: str, *, mode: str) -> dict[str, Any]:
    if mode not in {"soft", "mixed", "hard"}:  # pragma: no cover - Click validates
        raise InvalidUsageError(f"Unknown reset mode {mode}")
    before = repo.head.commit.hexsha
    run(repo, "reset", "-q", f"--{mode}", ref)
    return {"from": before, "to": repo.head.commit.hexsha, "mode": mode}
