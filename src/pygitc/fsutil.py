"""Filesystem helpers that behave the same on Windows, Linux and macOS.

Git marks object files read-only. On Windows ``shutil.rmtree`` then fails with
"Access is denied"; :func:`safe_rmtree` clears the read-only bit and retries.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any


def _make_writable_and_retry(func: Callable[..., Any], path: str, *_: Any) -> None:
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    except OSError:
        pass
    func(path)


def safe_rmtree(path: Path | str) -> None:
    """Delete a file or directory tree, including read-only files. Missing paths are fine."""
    p = Path(path)
    if p.is_symlink() or p.is_file():
        try:
            p.unlink()
        except PermissionError:
            os.chmod(p, stat.S_IWRITE)
            p.unlink()
        return
    if not p.exists():
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=_make_writable_and_retry)
    else:  # pragma: no cover - exercised on 3.10/3.11 only
        shutil.rmtree(p, onerror=_make_writable_and_retry)


def move(src: Path | str, dst: Path | str) -> None:
    """Move a file or tree. Atomic rename when possible, copy + delete across drives."""
    s, d = Path(src), Path(dst)
    d.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(s, d)
    except OSError:
        if s.is_dir():
            shutil.copytree(s, d, symlinks=True, dirs_exist_ok=True)
            safe_rmtree(s)
        else:
            shutil.copy2(s, d)
            safe_rmtree(s)


def copy_tree(src: Path, dst: Path, *, exclude: Iterable[str] = (".git",)) -> None:
    """Copy the contents of ``src`` into ``dst`` (which may exist), skipping top-level names."""
    skip = set(exclude)
    dst.mkdir(parents=True, exist_ok=True)
    for entry in src.iterdir():
        if entry.name in skip:
            continue
        target = dst / entry.name
        if entry.is_dir() and not entry.is_symlink():
            shutil.copytree(entry, target, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(entry, target, follow_symlinks=False)


def missing_parents(path: Path) -> list[Path]:
    """Directories that would be created by ``path.mkdir(parents=True)``, outermost first."""
    out: list[Path] = []
    p = path
    while not p.exists():
        out.append(p)
        if p.parent == p:
            break
        p = p.parent
    return list(reversed(out))


def is_empty_dir(path: Path) -> bool:
    return path.is_dir() and not any(path.iterdir())
