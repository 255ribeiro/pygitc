# Configuration

| Command | What it does |
|---|---|
| `config get KEY [--scope S]` | Print a value; exit code 1 if it is not set. Without `--scope`: the effective value. |
| `config set KEY VALUE [--scope S]` | Write a value (default scope: `local`). |
| `config unset KEY [--scope S]` | Remove a key. |
| `config list [--scope S]` | All keys (`--json` gives an object). |

`S` is `system`, `global` or `local`. The `global` and `system` scopes work anywhere,
even outside a repository.

```console
$ pygitc config set user.email jane@example.com --scope global
$ pygitc config get core.autocrlf || echo "not set"
```
