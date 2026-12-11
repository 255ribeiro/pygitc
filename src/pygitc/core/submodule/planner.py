"""Turn a request (``subm add``/``remove``/``url set``) into a :class:`Plan`.

Planning is read-only: it inspects the repository, checks every precondition and decides
the steps. Nothing changes until :func:`pygitc.core.submodule.executor.execute` runs the
plan, which makes ``--dry-run`` exact and keeps all checks in one place.

``subm add`` cases (plan §3.2 - §3.7):

=================  ==============================================================
Path state         Steps
=================  ==============================================================
MISSING/EMPTY_DIR  A: create folder -> clone URL *or* init a new repo -> register
NESTED_REPO        B: (set origin) -> untrack parent files -> register -> absorb
TRACKED_DIR        C: subtree split (or ``--fresh`` snapshot) -> new repo -> swap
UNTRACKED_DIR      D: init + snapshot commit in place -> register -> absorb
IGNORED_DIR        D, only with ``--force-ignored``
=================  ==============================================================
"""

from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import git
from git.exc import GitCommandError

from pygitc.core.repo import (
    has_commits,
    has_subtree,
    modified_paths,
    require_no_operation,
    run,
    run_in,
    staged_paths,
    work_tree,
)
from pygitc.core.submodule import gitmodules
from pygitc.core.submodule.inspect import (
    detect_path_state,
    find_submodule,
    gitlinks,
    sub_branch,
    sub_changes,
    sub_head,
    validate_target,
)
from pygitc.core.submodule.models import PathInfo, PathState, Plan, Step
from pygitc.core.submodule.steps import Tx, safe_ref_component
from pygitc.errors import DirtyTreeError, GitError, InvalidUsageError, NotARepoError
from pygitc.fsutil import copy_tree, move, safe_rmtree
from pygitc.output import Output

DEFAULT_BRANCH = "main"


@dataclass
class AddOptions:
    path: str
    """Repository-relative POSIX path."""
    url: str | None = None
    branch: str | None = None
    name: str | None = None
    fresh: bool = False
    depth: int | None = None
    push: bool | None = None
    """None = automatic (push when a URL is given and the remote is empty)."""
    force_push: bool = False
    allow_dirty: bool = False
    force_ignored: bool = False
    keep_backup: bool = True
    commit: bool = True
    message: str | None = None


# ------------------------------------------------------------------ preconditions


def _under(path: str, rel: str) -> bool:
    return path == rel or path.startswith(rel + "/")


def check_parent_clean(
    repo: git.Repo, rel: str, *, allow_dirty: bool, commit: bool, ignore_self: bool = False
) -> None:
    """``ignore_self``: the path is a submodule whose own state the caller checks."""
    require_no_operation(repo)
    if commit:
        staged = staged_paths(repo)
        if staged:
            raise DirtyTreeError(
                f"The index has staged changes: {', '.join(staged[:5])}"
                + (" ..." if len(staged) > 5 else ""),
                hint="Commit or unstage them first (pygitc stage remove ...), or use --no-commit.",
            )
    modified = [p for p in modified_paths(repo) if not (ignore_self and p == rel)]
    blocking = [p for p in modified if _under(p, rel)] if allow_dirty else modified
    if blocking:
        where = f"under {rel}/" if allow_dirty else "in the working tree"
        raise DirtyTreeError(
            f"Uncommitted changes {where}: {', '.join(blocking[:5])}"
            + (" ..." if len(blocking) > 5 else ""),
            hint="Commit or stash them first"
            + ("" if allow_dirty else " (or pass --allow-dirty for changes outside the path)")
            + ".",
        )


def remote_state(url: str) -> str:
    """``empty`` | ``has-commits`` | ``unreachable``."""
    try:
        out = git.Git().execute(["git", "ls-remote", "--", url])
    except GitCommandError:
        return "unreachable"
    return "has-commits" if str(out).strip() else "empty"


def _decide_push(plan: Plan, opts: AddOptions, url: str | None, *, auto_ok: bool) -> bool:
    """Decide whether to push the new submodule history to ``url``."""
    if not url:
        if opts.push:
            raise InvalidUsageError("--push needs a URL: pass -u/--url.")
        return False
    if opts.push is False:
        return False
    state = remote_state(url)
    if opts.push is None and not auto_ok:
        return False
    if state == "unreachable":
        if opts.push:
            raise GitError(f"Cannot reach {url} to push.", hint="Check the URL and your access.")
        plan.warnings.append(
            f"Could not reach {url}: not pushing. Push later with "
            "`pygitc subm url set <path> <url> --push`."
        )
        return False
    if state == "has-commits" and not opts.force_push:
        if opts.push:
            raise InvalidUsageError(
                f"The remote {url} already has commits.",
                hint="Use an empty repository, or --force-push to overwrite the branch.",
            )
        plan.warnings.append(
            f"The remote {url} already has commits: not pushing. The parent will record a "
            "commit that exists only locally until you push it."
        )
        return False
    return True


# ------------------------------------------------------------------ fresh export


def export_tree(repo: git.Repo, rel: str, dest: Path, ref: str = "HEAD") -> list[str]:
    """Write the files of ``ref:rel`` into ``dest``. Returns skipped nested gitlinks."""
    tree = repo.commit(ref).tree / rel
    skipped: list[str] = []
    for entry in tree.traverse():
        item: Any = entry
        rel_item = PurePosixPath(item.path).relative_to(rel)
        target = dest / Path(*rel_item.parts)
        if item.type == "blob":
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item.data_stream.read())
            if item.mode & 0o111:
                target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        elif item.type == "submodule":
            skipped.append(item.path)
    return skipped


# ------------------------------------------------------------------ subm add


def build_add_plan(repo: git.Repo, opts: AddOptions, out: Output) -> tuple[Plan, PathInfo]:
    rel = opts.path
    validate_target(repo, rel)
    info = detect_path_state(repo, rel)
    name = opts.name or rel
    if opts.name is not None and not opts.name.strip():
        raise InvalidUsageError("--name cannot be empty.")
    if opts.depth is not None and opts.depth < 1:
        raise InvalidUsageError("--depth must be >= 1.")

    if info.state is PathState.IS_FILE:
        raise InvalidUsageError(f"'{rel}' is a file, not a folder.")
    if info.state is PathState.ALREADY_SUBMODULE:
        raise InvalidUsageError(
            f"'{rel}' is already a submodule.",
            hint="Use `pygitc subm update`, `pygitc subm sync` or `pygitc subm url set`.",
        )
    if gitmodules.find_by_name(gitmodules.read(repo), name):
        raise InvalidUsageError(
            f"A submodule named '{name}' already exists.", hint="Choose another --name."
        )
    if opts.fresh and info.state is PathState.NESTED_REPO:
        raise InvalidUsageError(
            "--fresh cannot be used with a folder that is already a git repository.",
            hint="The existing repository is adopted as-is; its history is its own.",
        )
    if info.state is PathState.IGNORED_DIR and not opts.force_ignored:
        raise InvalidUsageError(
            f"Every file in '{rel}' is ignored by the parent repository.",
            hint="Pass --force-ignored to import them into the new submodule anyway.",
        )
    if opts.depth and not (info.state in (PathState.MISSING, PathState.EMPTY_DIR) and opts.url):
        raise InvalidUsageError("--depth only applies when cloning a URL into a new folder.")

    check_parent_clean(repo, rel, allow_dirty=opts.allow_dirty, commit=opts.commit)

    tx = Tx(repo, out)
    branch = opts.branch or DEFAULT_BRANCH
    plan = Plan(title=f"Add submodule '{name}' at {rel}")
    plan.summary += [("path", rel), ("name", name), ("state", info.state.value)]
    plan.result.update(name=name, path=rel, state=info.state.value)
    register_force = bool(_is_ignored(repo, rel))
    builders = {
        PathState.MISSING: _case_a,
        PathState.EMPTY_DIR: _case_a,
        PathState.NESTED_REPO: _case_b,
        PathState.TRACKED_DIR: _case_c,
        PathState.UNTRACKED_DIR: _case_d,
        PathState.IGNORED_DIR: _case_d,
    }
    builders[info.state](plan, tx, info, opts, name, branch, register_force)

    if opts.commit:
        default_msg = (
            f"Convert {rel} into submodule {name}"
            if info.state in (PathState.TRACKED_DIR, PathState.UNTRACKED_DIR, PathState.IGNORED_DIR)
            else f"Add submodule {name}"
        )
        plan.add(tx.commit(opts.message or default_msg))
    else:
        plan.notes.append("Changes are staged but not committed (--no-commit).")
    if info.state is PathState.TRACKED_DIR:
        plan.add(_verify_step(tx, rel, fresh=opts.fresh))
    split = plan.result.get("split_branch")
    plan.add(tx.cleanup(drop_backup=not opts.keep_backup, extra_branches=[split] if split else []))
    if opts.keep_backup and tx.backup:
        plan.notes.append(
            f"Backup ref kept: {tx.backup}. To undo everything: "
            f"git reset --hard {tx.backup} (after removing {rel}/ and .git/modules/{name})."
        )
    plan.result["backup_ref"] = tx.backup if opts.keep_backup else None
    if info.state is PathState.MISSING:
        plan.prompt = f"Folder '{rel}' does not exist. Create it and add the submodule?"
    return plan, info


def _is_ignored(repo: git.Repo, rel: str) -> bool:
    try:
        run(repo, "check-ignore", "-q", "--", rel)
    except GitCommandError:
        return False
    return True


def resolve_relative_url(repo: git.Repo, url: str) -> str:
    """Resolve ``./x`` / ``../x`` the way git does for submodule URLs.

    Relative to the parent's ``origin`` URL when it has one, otherwise to the parent's
    work tree. Other URLs are returned unchanged.
    """
    if not url.startswith(("./", "../")):
        return url
    try:
        base: str | None = run(repo, "remote", "get-url", "origin") or None
    except GitCommandError:
        base = None
    if base is None:
        return str((work_tree(repo) / url).resolve())
    base = base.replace("\\", "/").rstrip("/")
    for part in url.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            cut = max(base.rfind("/"), base.rfind(":"))
            base = base[:cut] if cut > 0 else base
        else:
            base = f"{base}/{part}"
    return base


def _local_url(rel: str) -> str:
    return f"./{rel}"


def _warn_local(plan: Plan, rel: str) -> None:
    plan.warnings.append(
        f"No URL given: the submodule URL is the local placeholder './{rel}'. Clones of this "
        f"repository cannot fetch it until you run `pygitc subm url set {rel} <url> --push`."
    )


def _case_a(
    plan: Plan,
    tx: Tx,
    info: PathInfo,
    opts: AddOptions,
    name: str,
    branch: str,
    force: bool,
) -> None:
    rel, path = info.rel, info.abs
    plan.summary.append(
        ("action", "create folder" if info.state is PathState.MISSING else "use empty folder")
    )
    plan.add(tx.backup_ref())
    if info.state is PathState.MISSING:
        plan.add(tx.mkdir(path))
    if opts.url:
        source = resolve_relative_url(tx.repo, opts.url)
        plan.summary += [("content", f"clone {source}"), ("url", opts.url)]
        if opts.push:
            raise InvalidUsageError("--push makes no sense when cloning an existing URL.")
        plan.add(tx.clone(source, path, branch=opts.branch, depth=opts.depth))
        url = opts.url
    else:
        plan.summary += [
            ("content", f"new empty repository (branch {branch})"),
            ("url", _local_url(rel)),
        ]
        plan.add(tx.git_init(path, branch))
        plan.add(tx.snapshot_commit(path, "Initial commit"))
        url = _local_url(rel)
        _warn_local(plan, rel)
    plan.add(tx.register(name, rel, url, branch=opts.branch, shallow=bool(opts.depth), force=force))
    plan.add(tx.absorb(name, rel))
    plan.result["url"] = url


def _case_b(
    plan: Plan,
    tx: Tx,
    info: PathInfo,
    opts: AddOptions,
    name: str,
    branch: str,
    force: bool,
) -> None:
    rel, path = info.rel, info.abs
    try:
        run_in(path, "rev-parse", "--git-dir")
    except GitCommandError as exc:
        raise NotARepoError(f"'{rel}' has a .git but is not a usable repository.") from exc
    if sub_head(path) is None:
        raise InvalidUsageError(
            f"The repository in '{rel}' has no commits.",
            hint=f"Commit something in it first: git -C {rel} commit --allow-empty -m init",
        )
    if sub_changes(path, untracked=False):
        raise DirtyTreeError(
            f"The repository in '{rel}' has uncommitted changes.",
            hint="Commit or stash them inside that repository first.",
        )
    current_branch = sub_branch(path)
    url = opts.url or info.nested_origin
    plan.summary += [
        ("action", "adopt the existing repository"),
        ("url", url or _local_url(rel)),
        ("branch", current_branch or "(detached HEAD)"),
    ]
    plan.add(tx.backup_ref())
    if opts.url and opts.url != info.nested_origin:
        plan.add(tx.set_origin(path, opts.url, f"the repository in {rel}"))
    if _decide_push(plan, opts, url, auto_ok=False):
        plan.add(tx.push(path, opts.branch or current_branch or branch, force=opts.force_push))
    if info.tracked:
        plan.warnings.append(
            f"The parent also tracks {len(info.tracked)} file(s) under {rel}/: they will be "
            "untracked in the parent (they stay in the nested repository's work tree)."
        )
        plan.add(tx.untrack(rel))
    if not url:
        _warn_local(plan, rel)
    final_url = url or _local_url(rel)
    plan.add(tx.register(name, rel, final_url, branch=opts.branch, shallow=False, force=force))
    plan.add(tx.absorb(name, rel))
    plan.result["url"] = final_url


def _case_c(
    plan: Plan,
    tx: Tx,
    info: PathInfo,
    opts: AddOptions,
    name: str,
    branch: str,
    force: bool,
) -> None:
    repo, rel = tx.repo, info.rel
    if not has_commits(repo):
        raise InvalidUsageError("The parent repository has no commits yet.")
    nested_links = [p for p in gitlinks(repo) if p.startswith(rel + "/")]
    if nested_links:
        raise InvalidUsageError(
            f"'{rel}' contains submodules ({', '.join(nested_links)}).",
            hint="Remove them first with `pygitc subm remove`, then convert the folder.",
        )
    if not opts.fresh and not has_subtree():
        raise GitError(
            "`git subtree` is not available, so the folder history cannot be extracted.",
            hint="Install git's subtree contrib command, or pass --fresh to start the "
            "submodule from a single snapshot commit.",
        )

    new_repo = tx.tmp / "repo"
    holding = tx.tmp / "holding"
    split_branch = f"pygitc/split/{safe_ref_component(name)}-{tx.stamp}"
    if opts.fresh:
        history = "fresh snapshot (1 commit; old history stays in the parent)"
    else:
        count = run(repo, "rev-list", "--count", "HEAD", "--", rel)
        history = f"preserved (up to {count} commits touching {rel}/)"
    plan.summary += [
        ("action", "convert tracked folder into a submodule"),
        ("history", history),
        ("tracked files", str(len(info.tracked))),
        ("url", opts.url or _local_url(rel)),
        ("branch", branch),
    ]
    carry = info.untracked + [i for i in info.ignored if i not in info.untracked]
    if carry:
        plan.summary.append(("carried over", f"{len(carry)} untracked/ignored item(s)"))

    plan.add(tx.backup_ref())
    plan.add(tx.make_tmp())
    if opts.fresh:

        def do_export() -> None:
            new_repo.mkdir(parents=True)
            skipped = export_tree(repo, rel, new_repo)
            if skipped:
                tx.out.warn("Skipped nested submodules: " + ", ".join(skipped))

        plan.add(
            Step(
                f"Export the current files of {rel}/ into the work area",
                do_export,
                lambda: safe_rmtree(new_repo),
            )
        )
        plan.add(tx.git_init(new_repo, branch))
        plan.add(tx.snapshot_commit(new_repo, f"Initial import of {rel}"))
    else:

        def do_split() -> None:
            run(repo, "subtree", "split", "-q", f"--prefix={rel}", "-b", split_branch)
            n = run(repo, "rev-list", "--count", split_branch)
            tx.out.info(f"      extracted {n} commit(s) into {split_branch}")
            plan.result["commits"] = int(n)

        plan.add(
            Step(
                f"Extract the history of {rel}/ with git subtree split (branch {split_branch})",
                do_split,
                lambda: tx.try_git("branch", "-D", split_branch),
            )
        )
        plan.result["split_branch"] = split_branch

        def do_clone() -> None:
            run_in(
                tx.root,
                "clone",
                "-q",
                "--no-local",
                "--single-branch",
                "--branch",
                split_branch,
                "--",
                str(tx.root),
                str(new_repo),
            )

        plan.add(
            Step(
                "Create the new repository from the extracted history",
                do_clone,
                lambda: safe_rmtree(new_repo),
            )
        )
        plan.add(tx.rename_branch(new_repo, split_branch, branch))
    plan.add(tx.set_origin(new_repo, opts.url))
    if _decide_push(plan, opts, opts.url, auto_ok=True):
        plan.add(tx.push(new_repo, branch, force=opts.force_push))
    if carry:
        plan.add(tx.hold(rel, carry, holding))
    plan.add(tx.untrack(rel))
    plan.add(tx.delete_worktree_dir(rel))
    plan.add(tx.move(new_repo, info.abs, f"Move the new repository into {rel}/"))
    url = opts.url or _local_url(rel)
    if not opts.url:
        _warn_local(plan, rel)
    plan.add(tx.register(name, rel, url, branch=opts.branch, shallow=False, force=force))
    plan.add(tx.absorb(name, rel))
    if carry:
        plan.add(tx.hold(rel, carry, holding, back=True))
    plan.result.update(url=url, history="fresh" if opts.fresh else "preserved")


def _case_d(
    plan: Plan,
    tx: Tx,
    info: PathInfo,
    opts: AddOptions,
    name: str,
    branch: str,
    force: bool,
) -> None:
    rel, path = info.rel, info.abs
    plan.summary += [
        ("action", "snapshot the untracked folder into a new repository"),
        ("url", opts.url or _local_url(rel)),
        ("branch", branch),
    ]
    if info.state is PathState.IGNORED_DIR:
        plan.warnings.append(f"'{rel}' is ignored by the parent; importing it (--force-ignored).")
    plan.add(tx.backup_ref())
    plan.add(tx.git_init(path, branch))
    plan.add(tx.snapshot_commit(path, f"Initial import of {rel}"))
    if opts.url:
        plan.add(tx.set_origin(path, opts.url))
    if _decide_push(plan, opts, opts.url, auto_ok=True):
        plan.add(tx.push(path, branch, force=opts.force_push))
    url = opts.url or _local_url(rel)
    if not opts.url:
        _warn_local(plan, rel)
    plan.add(tx.register(name, rel, url, branch=opts.branch, shallow=False, force=force))
    plan.add(tx.absorb(name, rel))
    plan.result["url"] = url


def _verify_step(tx: Tx, rel: str, *, fresh: bool) -> Step:
    def do() -> None:
        assert tx.backup
        expected = tx.git("rev-parse", f"{tx.backup}:{rel}")
        sub_path = tx.abs(rel)
        actual = run_in(sub_path, "rev-parse", "HEAD^{tree}")
        head = run_in(sub_path, "rev-parse", "HEAD")
        recorded = gitlinks(tx.repo).get(rel)
        if recorded != head:
            raise GitError(f"Gitlink {recorded} does not match the submodule HEAD {head}.")
        if expected != actual:
            msg = f"Content check: submodule tree {actual[:12]} != original {expected[:12]}."
            if fresh:
                tx.out.warn(msg + " (line-ending or attribute normalization?)")
            else:
                raise GitError(msg)
        else:
            tx.out.info("      verified: the submodule content is identical to the old folder")

    return Step("Verify: same content as before, gitlink matches the submodule HEAD", do)


# ------------------------------------------------------------------ subm remove


def build_remove_plan(
    repo: git.Repo,
    rel: str,
    out: Output,
    *,
    keep_files: bool,
    force: bool,
    commit: bool,
    keep_backup: bool,
    message: str | None,
) -> Plan:
    sub = find_submodule(repo, rel)
    rel, name = sub.path, sub.name
    check_parent_clean(repo, rel, allow_dirty=True, commit=commit, ignore_self=True)
    tx = Tx(repo, out)
    path = tx.abs(rel)
    initialized = (path / ".git").exists()
    plan = Plan(title=f"Remove submodule '{name}' at {rel}")
    plan.summary += [
        ("path", rel),
        ("name", name),
        ("url", sub.url or "?"),
        ("files", "kept as plain tracked files" if keep_files else "deleted"),
    ]
    sub_tracked: list[str] = []
    if initialized:
        sub_tracked = [f for f in run_in(path, "ls-files", "-z").split("\0") if f]
        if sub_changes(path):
            if not force and not keep_files:
                raise DirtyTreeError(
                    f"The submodule '{rel}' has uncommitted changes.",
                    hint="Commit/push them, use --keep-files to keep the files, or -f to discard.",
                )
            plan.warnings.append(f"The submodule '{rel}' has uncommitted changes.")
        try:
            unpushed = run_in(path, "rev-list", "HEAD", "--not", "--remotes").strip()
        except GitCommandError:
            unpushed = ""
        if unpushed:
            plan.warnings.append(
                f"{len(unpushed.splitlines())} commit(s) in '{rel}' are not on any remote. "
                + (
                    "They stay in the backup copy of its git directory."
                    if keep_backup
                    else "They will be LOST (--drop-backup)."
                )
            )
    modules = Path(repo.common_dir) / "modules" / Path(*PurePosixPath(name).parts)
    saved_modules = (
        Path(repo.common_dir)
        / "pygitc"
        / "removed-modules"
        / f"{safe_ref_component(name).replace('/', '-')}-{tx.stamp}"
    )
    keep_dir = tx.tmp / "keep"
    had_gitmodules = bool(tx.backup) and gitmodules.exists_at(repo, "HEAD")  # backup ref == HEAD

    plan.add(tx.backup_ref())
    plan.add(tx.make_tmp())
    if keep_files and initialized:
        plan.add(
            Step(
                f"Copy the files of {rel}/ to the work area (without .git)",
                lambda: copy_tree(path, keep_dir),
                lambda: safe_rmtree(keep_dir),
            )
        )
    if initialized:

        def do_deinit() -> None:
            tx.git("submodule", "deinit", "-q", "-f", "--", rel)

        def undo_deinit() -> None:
            tx.git("submodule", "update", "--init", "--", rel)

        plan.add(
            Step(
                f"Deinitialize {rel} (git submodule deinit -f)",
                do_deinit,
                undo_deinit,
            )
        )

    leftover = tx.tmp / "leftover"

    def do_set_aside() -> None:
        # deinit keeps untracked/ignored files; they would make `git rm` fail.
        if path.is_dir() and any(path.iterdir()):
            move(path, leftover)

    def undo_set_aside() -> None:
        if leftover.exists():
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
            move(leftover, path)

    plan.add(
        Step(
            f"Set aside files left in {rel}/ (untracked/ignored)",
            do_set_aside,
            undo_set_aside,
        )
    )

    def do_rm() -> None:
        tx.git("rm", "-q", "-f", "--", rel)
        if not gitmodules.read(repo):
            tx.try_git("rm", "-q", "-f", "--ignore-unmatch", "--", ".gitmodules")
            safe_rmtree(gitmodules.path_of(repo))

    def undo_rm() -> None:
        if tx.backup:
            tx.git("reset", "-q", tx.backup, "--", rel)
            if had_gitmodules:
                tx.git("checkout", tx.backup, "--", ".gitmodules")
        path.mkdir(parents=True, exist_ok=True)

    plan.add(
        Step(f"Remove the gitlink and the .gitmodules entry for {rel} (git rm)", do_rm, undo_rm)
    )
    if modules.exists():
        plan.add(
            tx.move(
                modules,
                saved_modules,
                f"Move .git/modules/{name} out of the way"
                + (" (kept as backup)" if keep_backup else ""),
            )
        )
    if keep_files and initialized:

        def do_keep() -> None:
            safe_rmtree(path)
            move(keep_dir, path)
            # Track exactly what the submodule tracked; untracked files stay untracked.
            files = [f"{rel}/{f}" for f in sub_tracked]
            for i in range(0, len(files), 200):
                tx.git("add", "-f", "--", *files[i : i + 200])

        def undo_keep() -> None:
            tx.try_git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", rel)
            safe_rmtree(path)

        plan.add(
            Step(f"Put the files back in {rel}/ and track them in the parent", do_keep, undo_keep)
        )
    if commit:
        default = (
            f"Convert submodule {name} into a plain folder"
            if keep_files
            else f"Remove submodule {name}"
        )
        plan.add(tx.commit(message or default))

    def drop_saved() -> None:
        safe_rmtree(saved_modules)
        parent = saved_modules.parent
        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir()

    if not keep_backup:
        plan.add(Step("Delete the saved submodule git directory", drop_saved, best_effort=True))
    plan.add(tx.cleanup(drop_backup=not keep_backup))
    if keep_backup:
        plan.notes.append(f"Backup kept: ref {tx.backup}; submodule git directory {saved_modules}.")
    plan.result.update(
        name=name, path=rel, keep_files=keep_files, backup_ref=tx.backup if keep_backup else None
    )
    if keep_files and not initialized:
        plan.warnings.append(f"'{rel}' is not initialized: there are no files to keep.")
    return plan


# ------------------------------------------------------------------ subm url set


def build_set_url_plan(
    repo: git.Repo,
    rel: str,
    url: str,
    out: Output,
    *,
    push: bool,
    force_push: bool,
    commit: bool,
    message: str | None,
) -> Plan:
    sub = find_submodule(repo, rel)
    rel, name = sub.path, sub.name
    if sub.state == "no-gitmodules-entry":
        raise InvalidUsageError(f"'{rel}' has no .gitmodules entry.")
    check_parent_clean(repo, rel, allow_dirty=True, commit=commit, ignore_self=True)
    tx = Tx(repo, out)
    path = tx.abs(rel)
    initialized = (path / ".git").exists()
    old = sub.url
    plan = Plan(title=f"Set the URL of submodule '{name}'")
    plan.summary += [("path", rel), ("old url", old or "-"), ("new url", url)]

    def do() -> None:
        gitmodules.set_value(repo, name, "url", url)
        tx.git("add", ".gitmodules")
        tx.git("submodule", "sync", "-q", "--", rel)

    def undo() -> None:
        if old:
            gitmodules.set_value(repo, name, "url", old)
        tx.git("add", ".gitmodules")
        tx.try_git("submodule", "sync", "-q", "--", rel)

    plan.add(tx.backup_ref())
    plan.add(Step("Update .gitmodules and .git/config (git submodule sync)", do, undo))
    if initialized:
        plan.add(tx.set_origin(path, url, f"the submodule {rel}"))
    if push:
        if not initialized:
            raise InvalidUsageError(f"'{rel}' is not initialized: nothing to push.")
        state = remote_state(url)
        if state == "unreachable":
            raise GitError(f"Cannot reach {url}.")
        branch = sub.branch or sub_branch(path) or DEFAULT_BRANCH
        plan.add(tx.push(path, branch, force=force_push))
    if commit:
        plan.add(tx.commit(message or f"Set URL of submodule {name} to {url}"))
    plan.add(tx.cleanup(drop_backup=True))
    plan.result.update(name=name, path=rel, url=url)
    return plan
