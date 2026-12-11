# pygitc

**A friendly, safe Git command line built on GitPython, with first-class submodule support.**

```console
$ pygitc subm add libs/foo
Add submodule 'libs/foo' at libs/foo
  state         : tracked-dir
  action        : convert tracked folder into a submodule
  history       : preserved (up to 12 commits touching libs/foo/)
  carried over  : 2 untracked/ignored item(s)
Steps:
   1. Save a backup ref refs/pygitc/backup/… at HEAD
   …
Proceed? [y/N]
```

## Why pygitc?

**Submodules that just work.**
:   `pygitc subm add <path>` handles whatever is at the path:

    * **nothing there:** it asks, creates the folder, and clones a URL or starts a new
      repository;
    * **a folder the project already tracks:** it becomes a submodule, **keeping its
      history**, or starting from one commit with `--fresh`;
    * **already a repository of its own:** it is adopted.

    [Read the submodule guide →](guide/submodules.md)

**Safe by design.**
:   Every change is planned, shown and confirmed once. A backup ref is written first. If
    anything fails, every completed step is undone, and `--dry-run` shows the plan
    without changing anything.

**One consistent command shape.**
:   `pygitc <group> <verb> <thing>`. Every group uses the same verbs, every short option
    means the same thing everywhere, and git's own names work as aliases.

**Made for scripts too.**
:   `--json` output, documented [exit codes](reference/exit-codes.md), and `--yes`.
    pygitc never hangs waiting for input.

## Next steps

* [Install pygitc](getting-started/installation.md)
* [A ten-minute tour](getting-started/quickstart.md)
* [Global options & conventions](guide/global-options.md)
* [CLI reference](reference/cli.md)
