"""Working-tree status, parsed from ``git status --porcelain=v1 -z --branch``."""

from __future__ import annotations

import re
from typing import Any

import git

from pygitc.core.repo import operation_in_progress, run

BRANCH_RE = re.compile(
    r"^(?:No commits yet on |Initial commit on )?(?P<branch>.+?)(?:\.\.\.(?P<upstream>\S+))?"
    r"(?: \[(?P<track>[^\]]+)\])?$"
)


def status(repo: git.Repo) -> dict[str, Any]:
    out = run(repo, "status", "--porcelain=v1", "-z", "--branch", "--untracked-files=normal")
    records = out.split("\0")
    data: dict[str, Any] = {
        "branch": None,
        "upstream": None,
        "ahead": 0,
        "behind": 0,
        "detached": False,
        "staged": [],
        "unstaged": [],
        "untracked": [],
        "conflicts": [],
        "operation": operation_in_progress(repo),
    }
    i = 0
    while i < len(records):
        rec = records[i]
        i += 1
        if not rec:
            continue
        if rec.startswith("## "):
            head = rec[3:]
            if head.startswith("HEAD (no branch)"):
                data["detached"] = True
                continue
            m = BRANCH_RE.match(head)
            if m:
                data["branch"] = m["branch"]
                data["upstream"] = m["upstream"]
                for part in (m["track"] or "").split(", "):
                    if part.startswith("ahead "):
                        data["ahead"] = int(part[6:])
                    elif part.startswith("behind "):
                        data["behind"] = int(part[7:])
            continue
        x, y, path = rec[0], rec[1], rec[3:]
        entry: dict[str, Any] = {"path": path}
        if x in "RC":
            entry["from"] = records[i]
            i += 1
        if x == "?" and y == "?":
            data["untracked"].append(path)
        elif x == "U" or y == "U" or (x, y) in {("A", "A"), ("D", "D")}:
            data["conflicts"].append(path)
        else:
            if x not in " ?!":
                data["staged"].append({**entry, "change": x})
            if y not in " ?!":
                data["unstaged"].append({"path": path, "change": y})
    data["clean"] = not (
        data["staged"] or data["unstaged"] or data["untracked"] or data["conflicts"]
    )
    return data
