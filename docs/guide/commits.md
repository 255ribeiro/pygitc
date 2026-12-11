# Staging & commits

## Staging (`pygitc stage`)

| Command | What it does |
|---|---|
| `stage add PATHS...` / `stage add -a` | Stage paths, or every change including new files. |
| `stage remove PATHS...` | Unstage; your edits stay in the working tree. |
| `stage discard PATHS... [-f]` | Throw away working-tree edits. **Asks first** (this cannot be undone). |
| `stage diff [--staged] [PATHS...]` | Unstaged (or staged) differences. |

## Commits (`pygitc commit`)

| Command | What it does |
|---|---|
| `commit create -m MSG [-a] [--amend] [--author "Name <email>"] [--allow-empty]` | Commit what is staged; `-a` stages modified tracked files first. |
| `commit list [-l N] [--format oneline\|short\|full] [--ref REF] [PATHS...]` | History (alias: `log`), optionally limited to commits touching `PATHS`. |
| `commit show [REF]` | One commit with its patch (default `HEAD`). |
| `commit reset REF [--soft \| --mixed \| --hard]` | Move the current branch. `--hard` discards changes and **asks first**. |

```console
$ pygitc commit create -m "Fix login" --author "Jane Doe <jane@example.com>"
$ pygitc commit list -l 5 --format short src/auth
```
