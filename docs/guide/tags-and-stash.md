# Tags & stash

## Tags (`pygitc tag`)

| Command | What it does |
|---|---|
| `tag create NAME [REF] [-m MSG] [-f]` | Lightweight tag, or **annotated** with `-m`. `-f` replaces an existing tag. |
| `tag list [--pattern GLOB]` | Tags with their commit and message, e.g. `--pattern 'v1.*'`. |
| `tag show NAME` | Details, including tagger and date for annotated tags. |
| `tag delete NAME` | Delete locally (alias: `rm`). |

## Stash (`pygitc stash`)

| Command | What it does |
|---|---|
| `stash create [-m MSG] [-u]` | Set changes aside; `-u` includes untracked files (aliases: `push`, `save`). |
| `stash list` | Numbered list, `0` is the newest. |
| `stash show [N]` | The stash as a patch. |
| `stash apply [N] [--index]` | Re-apply and keep the stash; `--index` restores what was staged. |
| `stash pop [N] [--index]` | Re-apply and delete the stash. |
| `stash delete [N]` | Delete without applying (alias: `drop`). |
