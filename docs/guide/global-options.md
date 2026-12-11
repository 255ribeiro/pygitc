# Global options & conventions

## One command shape

```text
pygitc [GLOBAL OPTIONS] <group> <verb> [<thing>...] [OPTIONS]
```

pygitc applies the same rules to every command, so once you know one group you can guess
the others:

| Rule | Convention |
|---|---|
| Shape | `<group> <verb>`. Only `init`, `clone` and `status` are top-level. |
| What you act on | Always a **positional argument**: branch name, tag, remote, URL, path. Options only modify. |
| Things pygitc makes | `create` / `delete` / `list` / `show` / `rename` (branch, tag, stash) |
| Things registered in the repository | `add` / `remove` / `list` (remote, submodule, staged paths) |
| Settings | `get` / `set` / `unset` / `list` (config, submodule url/branch) |
| Multi-step operations | `start` / `status` / `continue` / `skip` / `abort` for `merge`, `rebase` and `cherry-pick` |
| Short options | Each letter means the same everywhere: `-m` message, `-b` branch, `-u` url, `-f` force, `-a` all, `-l` limit, `-r` repo, `-y` yes, `-q` quiet, `-v` verbose |

Git's own names work as hidden aliases:

* `branch checkout` for `branch switch`;
* `stash push` and `stash save` for `stash create`;
* `stash drop` for `stash delete`;
* `commit log` for `commit list`;
* `subm rm` and `subm ls`;
* `stage restore` for `stage discard`;
* `remote rm` and `tag rm`.

## Which repository? (`-r/--repo`)

pygitc decides once per command:

```mermaid
flowchart TD
    A{"-r PATH or<br/>PYGITC_REPO?"} -- yes --> B[Use the repository<br/>containing PATH<br/>no question]
    A -- no --> C{"Is the current folder<br/>a repository's top level?"}
    C -- yes --> D[Use it, no question]
    C -- no --> E{"Repository in a<br/>parent folder?"}
    E -- no --> F["Exit 3: not a git repository<br/>hint: pygitc init"]
    E -- yes --> G{"Ask: Use the repository<br/>found at …? [Y/n]"}
    G -- yes / --yes --> H[Use it]
    G -- no --> I[Exit 4]
```

The **only** case that asks is "you are not at a repository's top level, but one exists
higher up". For example, if you run pygitc from `project/src`, it asks before using
`project`. `--yes` (or `PYGITC_YES=1`) accepts without asking.

`init`, `clone` and `config --scope global|system` never look for a repository.

## Global options

| Option | Env | Effect |
|---|---|---|
| `-r, --repo PATH` | `PYGITC_REPO` | Repository to work on (see above). |
| `--json` | | JSON on stdout. Messages go to stderr, so stdout stays parseable. |
| `-q, --quiet` | | Only errors and warnings. |
| `-v, --verbose` | | Print every git command pygitc runs. Good for learning git. |
| `--no-color` | `NO_COLOR` | Plain output. Colors are also off when output is not a terminal. |
| `--dry-run` | | Show what would happen and change nothing. Also accepted after the verb. |
| `-y, --yes` | `PYGITC_YES` | Answer *yes* to every question. Also accepted after the verb. |
| `--version` | | pygitc, GitPython and git versions. |

## Prompts in scripts

pygitc never hangs waiting for input. If a question is needed, the input is not a
terminal and `--yes` was not given, it stops with **exit code 4** and a hint. Questions
are asked on stderr.

## Exit codes

See [Exit codes](../reference/exit-codes.md).
