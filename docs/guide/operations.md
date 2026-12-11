# Merge, rebase, cherry-pick

All three use **the same five verbs**:

| Verb | merge | rebase | cherry-pick |
|---|---|---|---|
| `start` | `merge start BRANCH [--no-ff] [--squash] [-s STRATEGY]` | `rebase start ONTO` | `cherry-pick start SHA... [--no-commit]` |
| `status` | in progress? conflicted files | same | same |
| `continue` | commit the resolved merge | next commit | next commit |
| `skip` | not available | drop the current commit | drop the current commit |
| `abort` | back to before | back to before | back to before |

A conflict is not an error. pygitc lists the conflicted files and exits with code 1:

```console
$ pygitc merge start feature
warning: merge stopped with conflicts in:
    src/app.py
Resolve them, `pygitc stage add <paths>`, then `pygitc merge continue` (or `pygitc merge abort`).
$ $EDITOR src/app.py
$ pygitc stage add src/app.py
$ pygitc merge continue
merge complete. HEAD is 4c5d6e7
```

`continue` refuses while conflicts remain. pygitc never opens an editor: commit messages
are the defaults git proposes.

While any of these operations is in progress, other pygitc commands that change the
repository, such as `subm add`, refuse to run (exit code 5).
