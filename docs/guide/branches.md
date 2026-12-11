# Branches

| Command | What it does |
|---|---|
| `pygitc branch list [--remote \| -a]` | List local branches; `--remote` for remote-tracking ones, `-a` for both. `*` marks the current branch. |
| `pygitc branch create NAME [--from REF] [--switch]` | Create a branch at `REF` (default `HEAD`), optionally switching to it. |
| `pygitc branch switch NAME [--create]` | Switch branches (alias: `checkout`). |
| `pygitc branch rename OLD NEW [-f]` | Rename; `-f` overwrites an existing `NEW`. |
| `pygitc branch delete NAME [-f]` | Delete a merged branch; `-f` also deletes unmerged ones. You cannot delete the current branch. |

```console
$ pygitc branch create fix/typo --from v1.2 --switch
$ pygitc --json branch list | jq -r '.[] | select(.current) | .name'
fix/typo
```
