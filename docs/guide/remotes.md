# Remotes

| Command | What it does |
|---|---|
| `remote add NAME URL` | Register a remote. |
| `remote remove NAME` | Unregister it (alias: `rm`). |
| `remote list` | Names, fetch URLs and push URLs. |
| `remote fetch [NAME] [-a] [--prune]` | Download commits; `--prune` drops remote branches that no longer exist. |
| `remote push [NAME] [-b BRANCH] [-f] [--set-upstream] [--tags]` | Push a branch (default: current, to `origin`). `-f` uses `--force-with-lease`, which never overwrites work you have not seen, and **asks first**. |
| `remote pull [NAME] [-b BRANCH] [--rebase]` | Fetch, then merge (or rebase). |

```console
$ pygitc remote add origin git@github.com:acme/app.git
$ pygitc remote push --set-upstream
```
