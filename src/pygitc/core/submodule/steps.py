"""Step factories: every mutating action with its exact inverse.

A :class:`Tx` (transaction) holds what the steps share: the parent repository, the backup
ref, a private temp directory inside ``.git/pygitc`` (same filesystem as the work tree, so
moves are atomic renames) and an :class:`~pygitc.output.Output` for progress messages.
"""

from __future__ import annotations

import datetime as _dt
import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

import git
from git.exc import GitCommandError

from pygitc.core.repo import has_commits, run, run_in, work_tree
from pygitc.core.submodule import gitmodules
from pygitc.core.submodule.models import Step
from pygitc.fsutil import missing_parents, move, safe_rmtree
from pygitc.output import Output

BACKUP_PREFIX = "refs/pygitc/backup/"


def timestamp() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def safe_ref_component(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._/-]+", "-", name).strip("/.-")
    cleaned = re.sub(r"/+", "/", cleaned).replace("..", ".")
    return cleaned or "submodule"


def prune_empty_dirs(start: Path, stop: Path) -> None:
    """Remove ``start`` and its parents while they are empty, never ``stop`` itself."""
    p = start
    while p != stop and stop in p.parents and p.is_dir() and not any(p.iterdir()):
        p.rmdir()
        p = p.parent


class Tx:
    def __init__(self, repo: git.Repo, out: Output) -> None:
        self.repo = repo
        self.out = out
        self.root = work_tree(repo)
        self.stamp = timestamp()
        self.backup: str | None = f"{BACKUP_PREFIX}{self.stamp}" if has_commits(repo) else None
        self.tmp = Path(repo.common_dir) / "pygitc" / f"tmp-{self.stamp}"

    def abs(self, rel: str) -> Path:
        return self.root / Path(*PurePosixPath(rel).parts)

    def git(self, *args: str) -> str:
        return run(self.repo, *args)

    def try_git(self, *args: str) -> None:
        try:
            run(self.repo, *args)
        except GitCommandError:
            pass

    # ------------------------------------------------------------ bookkeeping
    def backup_ref(self) -> Step:
        def do() -> None:
            if self.backup:
                self.git("update-ref", self.backup, "HEAD")

        def undo() -> None:
            if self.backup:
                self.try_git("update-ref", "-d", self.backup)

        return Step(
            f"Save a backup ref {self.backup} at HEAD"
            if self.backup
            else "Repository has no commits yet: no backup ref needed",
            do,
            undo,
        )

    def make_tmp(self) -> Step:
        def do() -> None:
            self.tmp.mkdir(parents=True, exist_ok=False)

        return Step(f"Create work area {self.tmp}", do, lambda: safe_rmtree(self.tmp))

    def cleanup(self, *, drop_backup: bool, extra_branches: Iterable[str] = ()) -> Step:
        branches = list(extra_branches)

        def do() -> None:
            for b in branches:
                self.try_git("branch", "-D", b)
            safe_rmtree(self.tmp)
            parent = self.tmp.parent
            if parent.exists() and not any(parent.iterdir()):
                parent.rmdir()
            if drop_backup and self.backup:
                self.try_git("update-ref", "-d", self.backup)

        what = ["temporary files"]
        if branches:
            what.append("branch " + ", ".join(branches))
        if drop_backup and self.backup:
            what.append("backup ref")
        return Step("Clean up: remove " + ", ".join(what), do, best_effort=True)

    # ------------------------------------------------------------ filesystem
    def mkdir(self, path: Path) -> Step:
        created = missing_parents(path)

        def do() -> None:
            path.mkdir(parents=True, exist_ok=True)

        def undo() -> None:
            if created:
                safe_rmtree(created[0])

        return Step(f"Create folder {path}", do, undo)

    def move(self, src: Path, dst: Path, description: str) -> Step:
        def do() -> None:
            move(src, dst)

        def undo() -> None:
            if dst.exists() or dst.is_symlink():
                move(dst, src)

        return Step(description, do, undo)

    def hold(self, rel: str, entries: list[str], holding: Path, *, back: bool = False) -> Step:
        """Move untracked/ignored entries of ``rel`` to ``holding`` (or back when ``back``)."""
        base = self.abs(rel)
        pairs = []
        for entry in entries:
            sub = PurePosixPath(entry.rstrip("/")).relative_to(rel)
            pairs.append((base / Path(*sub.parts), holding / Path(*sub.parts)))

        def forward() -> None:
            for a, b in pairs:
                move(a, b)

        def backward() -> None:
            for a, b in pairs:
                if b.exists() or b.is_symlink():
                    move(b, a)

        if back:
            return Step(
                f"Put {len(pairs)} untracked/ignored item(s) back into {rel}", backward, forward
            )
        return Step(
            f"Set aside {len(pairs)} untracked/ignored item(s) from {rel}", forward, backward
        )

    # ------------------------------------------------------------ nested repository
    def git_init(self, path: Path, branch: str) -> Step:
        def do() -> None:
            run_in(path, "init", "-q", "-b", branch)

        return Step(
            f"Initialize a new repository in {path} (branch {branch})",
            do,
            lambda: safe_rmtree(path / ".git"),
        )

    def snapshot_commit(self, path: Path, message: str, *, allow_empty: bool = True) -> Step:
        def do() -> None:
            # Store files byte-for-byte: no line-ending conversion during the import.
            run_in(path, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "add", "-A")
            args = ["commit", "-q", "--no-verify", "-m", message]
            if allow_empty:
                args.insert(1, "--allow-empty")
            run_in(path, *args)

        return Step(f'Commit all files in {path.name} as "{message}"', do)

    def clone(self, url: str, dest: Path, *, branch: str | None, depth: int | None) -> Step:
        existed = dest.exists()

        def do() -> None:
            args = ["clone", "-q"]
            if branch:
                args += ["--branch", branch]
            source = url
            if depth:
                args += ["--depth", str(depth)]
                # git ignores --depth for plain local paths; a file:// URL honours it.
                if Path(url).exists():
                    source = Path(url).resolve().as_uri()
            run_in(self.root, *args, "--", source, str(dest))

        def undo() -> None:
            safe_rmtree(dest)
            if existed:
                dest.mkdir(parents=True, exist_ok=True)

        extra = (f" (branch {branch})" if branch else "") + (f" (depth {depth})" if depth else "")
        return Step(f"Clone {url} into {dest}{extra}", do, undo)

    def set_origin(self, path: Path, url: str | None, label: str = "the new repository") -> Step:
        """Point ``origin`` of the repo at ``path`` to ``url`` (``None`` removes it)."""
        previous: dict[str, str | None] = {"url": None}

        def current() -> str | None:
            try:
                return run_in(path, "remote", "get-url", "origin") or None
            except GitCommandError:
                return None

        def apply(target: str | None) -> None:
            had = current()
            if target is None:
                if had is not None:
                    run_in(path, "remote", "remove", "origin")
            elif had is None:
                run_in(path, "remote", "add", "origin", target)
            else:
                run_in(path, "remote", "set-url", "origin", target)

        def do() -> None:
            previous["url"] = current()
            apply(url)

        def undo() -> None:
            apply(previous["url"])

        desc = (
            f"Set origin of {label} to {url}" if url else f"Remove the origin remote from {label}"
        )
        return Step(desc, do, undo)

    def rename_branch(self, path: Path, old: str, new: str) -> Step:
        def do() -> None:
            if old != new:
                run_in(path, "branch", "-m", old, new)
            try:
                run_in(path, "branch", "--unset-upstream", new)
            except GitCommandError:
                pass

        return Step(f"Name the submodule branch '{new}'", do)

    def push(self, path: Path, branch: str, *, force: bool) -> Step:
        def do() -> None:
            args = ["push", "-q", "-u", "origin", f"HEAD:refs/heads/{branch}"]
            if force:
                args.insert(2, "--force")
            run_in(path, *args)

        return Step(
            f"Push branch '{branch}' to origin{' (force)' if force else ''}",
            do,
            irreversible=True,
        )

    # ------------------------------------------------------------ parent repository
    def untrack(self, rel: str) -> Step:
        def do() -> None:
            self.git("rm", "-r", "-q", "--cached", "--", rel)

        def undo() -> None:
            if self.backup:
                self.git("reset", "-q", self.backup, "--", rel)

        return Step(f"Stop tracking {rel}/ in the parent repository (git rm --cached)", do, undo)

    def delete_worktree_dir(self, rel: str) -> Step:
        path = self.abs(rel)

        def do() -> None:
            safe_rmtree(path)

        def undo() -> None:
            if self.backup:
                self.git("checkout", self.backup, "--", rel)

        return Step(
            f"Delete the old folder {rel}/ (its content is in the new repository)", do, undo
        )

    def register(
        self,
        name: str,
        rel: str,
        url: str,
        *,
        branch: str | None,
        shallow: bool,
        force: bool,
    ) -> Step:
        had_gitmodules = bool(self.backup) and gitmodules.exists_at(
            self.repo, "HEAD"
        )  # backup ref == HEAD

        def do() -> None:
            args = ["submodule", "add", "--quiet", "--name", name]
            if force:
                args.append("--force")
            self.git(*args, "--", url, rel)
            if branch:
                gitmodules.set_value(self.repo, name, "branch", branch)
            if shallow:
                gitmodules.set_value(self.repo, name, "shallow", "true")
            if branch or shallow:
                self.git("add", ".gitmodules")

        def undo() -> None:
            self.try_git("rm", "-q", "--cached", "-f", "--ignore-unmatch", "--", rel)
            if had_gitmodules and self.backup:
                self.git("checkout", self.backup, "--", ".gitmodules")
            else:
                self.try_git("rm", "-q", "--cached", "-f", "--ignore-unmatch", "--", ".gitmodules")
                safe_rmtree(gitmodules.path_of(self.repo))
            self.try_git("config", "--remove-section", f"submodule.{name}")

        return Step(
            f"Register {rel} as submodule '{name}' with URL {url} (.gitmodules + gitlink)",
            do,
            undo,
        )

    def absorb(self, name: str, rel: str) -> Step:
        path = self.abs(rel)
        modules = Path(self.repo.common_dir) / "modules" / Path(*PurePosixPath(name).parts)

        def do() -> None:
            self.git("submodule", "absorbgitdirs", "--", rel)

        def undo() -> None:
            dotgit = path / ".git"
            if modules.is_dir() and dotgit.is_file():
                # absorbgitdirs set core.worktree relative to .git/modules/<name>; drop it
                # before moving back, or git cannot even start inside the folder.
                try:
                    run_in(
                        self.root,
                        "config",
                        "--file",
                        str(modules / "config"),
                        "--unset",
                        "core.worktree",
                    )
                except GitCommandError:
                    pass
                safe_rmtree(dotgit)
                move(modules, dotgit)
                prune_empty_dirs(modules.parent, Path(self.repo.common_dir))

        return Step(f"Move the submodule's .git into .git/modules/{name} (absorbgitdirs)", do, undo)

    def commit(self, message: str) -> Step:
        def do() -> None:
            self.git("commit", "-q", "-m", message)

        def undo() -> None:
            if self.backup:
                self.git("reset", "-q", "--soft", self.backup)
            elif has_commits(self.repo):
                self.git("update-ref", "-d", "HEAD")

        return Step(f'Commit in the parent repository: "{message}"', do, undo)
