"""Tags: create, list, show, delete."""

from __future__ import annotations

from typing import Any

import git
from git.objects.util import from_timestamp

from pygitc.core.repo import run


def create(
    repo: git.Repo, name: str, ref: str | None, *, message: str | None, force: bool
) -> dict[str, Any]:
    args = ["tag"]
    if force:
        args.append("-f")
    if message:
        args += ["-a", "-m", message]
    run(repo, *args, name, *([ref] if ref else []))
    return {"name": name, "annotated": bool(message), "ref": ref or "HEAD"}


def list_tags(repo: git.Repo, pattern: str | None = None) -> list[dict[str, Any]]:
    fmt = "%(refname:short)%00%(objecttype)%00%(*objectname:short)%00%(objectname:short)%00%(contents:subject)"
    args = ["for-each-ref", "--sort=refname", f"--format={fmt}"]
    args.append(f"refs/tags/{pattern}" if pattern else "refs/tags")
    out = run(repo, *args)
    result = []
    for line in out.splitlines():
        name, otype, peeled, sha, subject = line.split("\0")
        annotated = otype == "tag"
        result.append(
            {
                "name": name,
                "annotated": annotated,
                "commit": peeled if annotated else sha,
                "message": subject if annotated else None,
            }
        )
    return result


def show(repo: git.Repo, name: str) -> dict[str, Any]:
    tag = repo.tags[name]
    data: dict[str, Any] = {
        "name": name,
        "commit": tag.commit.hexsha,
        "annotated": tag.tag is not None,
    }
    if tag.tag is not None:
        data.update(
            tagger=str(tag.tag.tagger),
            date=from_timestamp(tag.tag.tagged_date, tag.tag.tagger_tz_offset).isoformat(),
            message=str(tag.tag.message).rstrip("\n"),
        )
    return data


def delete(repo: git.Repo, name: str) -> dict[str, Any]:
    run(repo, "tag", "-d", name)
    return {"name": name}
