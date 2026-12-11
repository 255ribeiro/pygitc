# CLI reference

!!! note "Generated file"
    This page is generated from the command definitions by `scripts/gen_cli_docs.py`.
    Do not edit it by hand: run `poetry run python scripts/gen_cli_docs.py`.

Every command accepts `-h/--help`. Global options go **before** the group name:
`pygitc [GLOBAL OPTIONS] <group> <verb> ...`. Commands that change something also accept
`--dry-run` and `-y/--yes` after the verb.


## `pygitc`

pygitc - a friendly, safe Git CLI.

Commands follow one shape:  pygitc <group> <verb> <thing> [options]
Examples:

```text
  pygitc status
  pygitc branch create feature/x --switch
  pygitc subm add libs/foo -u https://example.com/foo.git
  pygitc --dry-run subm add vendor/lib
```


```text
pygitc [OPTIONS] COMMAND [ARGS]...
```

| Option | Description |
|---|---|
| `-r`, `--repo` `PATH` | Repository to work on. Default: the current folder; if it is not a repository, a repository in a parent folder is used after confirmation. *(env: `PYGITC_REPO`)* |
| `--json` | Machine-readable JSON on stdout. |
| `-q`, `--quiet` | Only errors and warnings. |
| `-v`, `--verbose` | Print every git command that runs. |
| `--no-color` | Disable colors. *(env: `NO_COLOR`)* |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. *(env: `PYGITC_YES`)* |
| `--version` | Show pygitc, GitPython and git versions. |

### `pygitc branch`

Create, delete, rename and switch branches.

```text
pygitc branch [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc branch create`

Create branch NAME.

```text
pygitc branch create [OPTIONS] NAME
```

| Option | Description |
|---|---|
| `--from` `REF` | Start point (default: HEAD). |
| `--switch` | Switch to the new branch. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc branch delete`

Delete branch NAME.

```text
pygitc branch delete [OPTIONS] NAME
```

| Option | Description |
|---|---|
| `-f`, `--force` | Delete even if not merged. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc branch list`

List branches.

```text
pygitc branch list [OPTIONS]
```

| Option | Description |
|---|---|
| `--remote` | Only remote-tracking branches. |
| `-a`, `--all` | Local and remote-tracking branches. |

#### `pygitc branch rename`

Rename branch OLD to NEW.

```text
pygitc branch rename [OPTIONS] OLD NEW
```

| Option | Description |
|---|---|
| `-f`, `--force` | Overwrite NEW if it exists. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc branch switch`

Switch to branch NAME.

```text
pygitc branch switch [OPTIONS] NAME
```

| Option | Description |
|---|---|
| `--create` | Create the branch first. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc cherry-pick`

Apply existing commits to the current branch.

```text
pygitc cherry-pick [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc cherry-pick abort`

Cancel the cherry-pick and restore the previous state.

```text
pygitc cherry-pick abort [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc cherry-pick continue`

Continue the cherry-pick after resolving conflicts.

```text
pygitc cherry-pick continue [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc cherry-pick skip`

Skip the current commit.

```text
pygitc cherry-pick skip [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc cherry-pick start`

Apply commits SHAS to the current branch.

```text
pygitc cherry-pick start [OPTIONS] SHAS...
```

| Option | Description |
|---|---|
| `--no-commit` | Apply the changes without committing. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc cherry-pick status`

Is the operation in progress, and which files conflict?

```text
pygitc cherry-pick status [OPTIONS]
```

### `pygitc clone`

Clone URL into DIRECTORY (default: a folder named after the repository).

```text
pygitc clone [OPTIONS] URL [DIRECTORY]
```

| Option | Description |
|---|---|
| `--depth` `INTEGER RANGE` | Shallow clone with N commits. |
| `-b`, `--branch` `TEXT` | Branch to check out. |
| `--recursive` | Also clone submodules. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc commit`

Create and inspect commits.

```text
pygitc commit [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc commit create`

Commit the staged changes.

```text
pygitc commit create [OPTIONS]
```

| Option | Description |
|---|---|
| `-m`, `--message` `TEXT` | Commit message. |
| `--amend` | Replace the last commit. |
| `--author` `"NAME <EMAIL>"` | Override the author. |
| `--allow-empty` | Allow a commit with no changes. |
| `-a`, `--all` | Stage modified tracked files first. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc commit list`

Show history, optionally only commits touching PATHS.

```text
pygitc commit list [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `-l`, `--limit` `INTEGER RANGE` | At most N commits. |
| `--format` `[oneline|short|full]` |  *(default: `oneline`)* |
| `--ref` `TEXT` | Start from this ref. *(default: `HEAD`)* |

#### `pygitc commit reset`

Move the current branch to REF.

```text
pygitc commit reset [OPTIONS] REF
```

| Option | Description |
|---|---|
| `--soft` | Keep index and working tree. |
| `--mixed` | Keep working tree (default). |
| `--hard` | Discard everything. Asks first. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc commit show`

Show commit REF (default HEAD).

```text
pygitc commit show [OPTIONS] [REF]
```

### `pygitc config`

Read and write git configuration.

```text
pygitc config [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc config get`

Print the value of KEY (exit 1 if unset).

```text
pygitc config get [OPTIONS] KEY
```

| Option | Description |
|---|---|
| `--scope` `[system|global|local]` | system, global or local. Default: merged view to read, local to write. |

#### `pygitc config list`

List every key at a scope.

```text
pygitc config list [OPTIONS]
```

| Option | Description |
|---|---|
| `--scope` `[system|global|local]` | system, global or local. Default: merged view to read, local to write. |

#### `pygitc config set`

Set KEY to VALUE.

```text
pygitc config set [OPTIONS] KEY VALUE
```

| Option | Description |
|---|---|
| `--scope` `[system|global|local]` | system, global or local. Default: merged view to read, local to write. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc config unset`

Remove KEY.

```text
pygitc config unset [OPTIONS] KEY
```

| Option | Description |
|---|---|
| `--scope` `[system|global|local]` | system, global or local. Default: merged view to read, local to write. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc init`

Initialize a new repository in PATH (default: the current folder).

```text
pygitc init [OPTIONS] [PATH]
```

| Option | Description |
|---|---|
| `--bare` | Create a bare repository (no work tree). |
| `-b`, `--initial-branch` `BRANCH` | Name of the first branch. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc merge`

Merge a branch into HEAD.

```text
pygitc merge [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc merge abort`

Cancel the merge and restore the previous state.

```text
pygitc merge abort [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc merge continue`

Continue the merge after resolving conflicts.

```text
pygitc merge continue [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc merge start`

Merge BRANCH into the current branch.

```text
pygitc merge start [OPTIONS] BRANCH
```

| Option | Description |
|---|---|
| `--strategy`, `-s` `STRATEGY` | Merge strategy (ort, recursive, ours, ...). |
| `--no-ff` | Always create a merge commit. |
| `--squash` | Squash into staged changes; no merge commit. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc merge status`

Is the operation in progress, and which files conflict?

```text
pygitc merge status [OPTIONS]
```

### `pygitc rebase`

Rebase the current branch.

```text
pygitc rebase [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc rebase abort`

Cancel the rebase and restore the previous state.

```text
pygitc rebase abort [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc rebase continue`

Continue the rebase after resolving conflicts.

```text
pygitc rebase continue [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc rebase skip`

Skip the current commit.

```text
pygitc rebase skip [OPTIONS]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc rebase start`

Rebase the current branch onto ONTO.

```text
pygitc rebase start [OPTIONS] ONTO
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc rebase status`

Is the operation in progress, and which files conflict?

```text
pygitc rebase status [OPTIONS]
```

### `pygitc remote`

Manage remotes and exchange commits with them.

```text
pygitc remote [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc remote add`

Register remote NAME at URL.

```text
pygitc remote add [OPTIONS] NAME URL
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc remote fetch`

Fetch from NAME (default: the branch's remote).

```text
pygitc remote fetch [OPTIONS] [NAME]
```

| Option | Description |
|---|---|
| `-a`, `--all` | Fetch every remote. |
| `--prune` | Delete remote-tracking branches that no longer exist. |

#### `pygitc remote list`

Show remotes and their URLs.

```text
pygitc remote list [OPTIONS]
```

#### `pygitc remote pull`

Fetch from NAME and merge (or rebase) into the current branch.

```text
pygitc remote pull [OPTIONS] [NAME]
```

| Option | Description |
|---|---|
| `-b`, `--branch` `TEXT` | Remote branch to pull. |
| `--rebase` | Rebase instead of merge. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc remote push`

Push a branch to NAME (default: origin).

```text
pygitc remote push [OPTIONS] [NAME]
```

| Option | Description |
|---|---|
| `-b`, `--branch` `TEXT` | Branch to push (default: current). |
| `-f`, `--force` | Force, safely (--force-with-lease). |
| `--set-upstream` | Make the remote branch the upstream. |
| `--tags` | Also push annotated tags reachable from the branch. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc remote remove`

Unregister remote NAME.

```text
pygitc remote remove [OPTIONS] NAME
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc stage`

Stage, unstage and discard changes.

```text
pygitc stage [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc stage add`

Stage PATHS (or everything with -a).

```text
pygitc stage add [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `-a`, `--all` | Stage every change, including new files. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stage diff`

Show unstaged (or staged) differences.

```text
pygitc stage diff [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `--staged` | Show staged changes instead of unstaged ones. |

#### `pygitc stage discard`

Discard working-tree changes in PATHS. This cannot be undone.

```text
pygitc stage discard [OPTIONS] PATHS...
```

| Option | Description |
|---|---|
| `-f`, `--force` | Do not ask for confirmation. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stage remove`

Unstage PATHS (working-tree changes are kept).

```text
pygitc stage remove [OPTIONS] PATHS...
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc stash`

Set changes aside and bring them back.

```text
pygitc stash [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc stash apply`

Apply stash N (default 0) and keep it.

```text
pygitc stash apply [OPTIONS] [N]
```

| Option | Description |
|---|---|
| `--index` | Also restore what was staged. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stash create`

Save working-tree changes to the stash.

```text
pygitc stash create [OPTIONS]
```

| Option | Description |
|---|---|
| `-m`, `--message` `TEXT` | Description of the stash. |
| `-u`, `--include-untracked` | Also stash untracked files. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stash delete`

Delete stash N (default 0) without applying it.

```text
pygitc stash delete [OPTIONS] [N]
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stash list`

List stashes.

```text
pygitc stash list [OPTIONS]
```

#### `pygitc stash pop`

Apply stash N (default 0) and delete it.

```text
pygitc stash pop [OPTIONS] [N]
```

| Option | Description |
|---|---|
| `--index` | Also restore what was staged. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc stash show`

Show stash N (default 0) as a patch.

```text
pygitc stash show [OPTIONS] [N]
```

### `pygitc status`

Show the working-tree status (use the global --json for scripts).

```text
pygitc status [OPTIONS]
```

| Option | Description |
|---|---|
| `-s`, `--short` | One line per file. |

### `pygitc subm`

Add, convert, inspect, update and remove submodules.

```text
pygitc subm [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc subm absorb`

Move submodule .git folders into the parent's .git/modules.

```text
pygitc subm absorb [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm add`

Add a submodule at PATH, whatever is there now.

PATH is inspected first and handled by its state:

```text
  missing           asks "Create it?", then clones -u URL into it, or, without
                    a URL, initializes a new repository with one empty commit
  empty folder      same, without the question
  tracked folder    converted: its history is extracted (git subtree split)
                    into a new repository that replaces the folder; with
                    --fresh, one snapshot commit instead
  untracked folder  a new repository is created from the files (one commit)
  nested repo       a folder with its own .git is adopted as-is
  ignored folder    like untracked, only with --force-ignored
```


Untracked and ignored files inside the folder are carried over into the
submodule's work tree. Without -u URL the submodule URL is the placeholder
./PATH until `pygitc subm url set PATH URL --push`.

Safety: a backup ref refs/pygitc/backup/<time> is written first, the plan is
shown and confirmed once, and any failure undoes every completed step.

```text
pygitc subm add [OPTIONS] PATH
```

| Option | Description |
|---|---|
| `-u`, `--url` `TEXT` | Remote URL of the submodule. |
| `-b`, `--branch` `TEXT` | Branch to track (also the new repository's branch; default main). |
| `--name` `TEXT` | Submodule name (default: PATH). |
| `--fresh` | Tracked folder: start from one snapshot commit, not its history. |
| `--depth` `INTEGER RANGE` | Shallow-clone URL with N commits (new folder only). |
| `--push`, `--no-push` | Push the new history to URL (default: when URL is empty). |
| `--force-push` | Push even if the remote already has commits. |
| `--allow-dirty` | Allow uncommitted changes outside PATH. |
| `--force-ignored` | Import a folder the parent ignores. |
| `--keep-backup`, `--drop-backup` | Keep the backup ref afterwards. *(default: `True`)* |
| `--no-commit` | Stage the change but do not commit. |
| `-m`, `--message` `TEXT` | Commit message in the parent. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm branch`

Read or change the branch a submodule tracks.

```text
pygitc subm branch [OPTIONS] COMMAND [ARGS]...
```

##### `pygitc subm branch get`

Print the tracked branch of the submodule at PATH.

```text
pygitc subm branch get [OPTIONS] PATH
```

##### `pygitc subm branch set`

Make the submodule at PATH track BRANCH (used by `subm update --remote`).

```text
pygitc subm branch set [OPTIONS] PATH BRANCH
```

| Option | Description |
|---|---|
| `--no-commit` | Stage .gitmodules but do not commit. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

##### `pygitc subm branch unset`

Stop tracking a branch for the submodule at PATH.

```text
pygitc subm branch unset [OPTIONS] PATH
```

| Option | Description |
|---|---|
| `--no-commit` | Stage .gitmodules but do not commit. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm foreach`

Run COMMAND in every initialized submodule: pygitc subm foreach -- git status -s

The variables PYGITC_SM_NAME and PYGITC_SM_PATH are set. The exit code is 1 when the
command failed in any submodule.

```text
pygitc subm foreach [OPTIONS] COMMAND...
```

| Option | Description |
|---|---|
| `--recursive` | Also run in nested submodules. |

#### `pygitc subm list`

List submodules with their state.

```text
pygitc subm list [OPTIONS]
```

#### `pygitc subm remove`

Remove the submodule at PATH completely.

Deinitializes it, removes the gitlink and its .gitmodules entry (and the file
when it becomes empty), and moves .git/modules/<name> to a backup location
(deleted with --drop-backup). With --keep-files the files stay as normal
tracked files of the parent.

```text
pygitc subm remove [OPTIONS] PATH
```

| Option | Description |
|---|---|
| `--keep-files` | Turn the submodule back into a plain tracked folder. |
| `-f`, `--force` | Remove even with uncommitted changes in the submodule. |
| `--keep-backup`, `--drop-backup` | Keep the backup ref and the submodule's git directory. *(default: `True`)* |
| `--no-commit` | Stage the change but do not commit. |
| `-m`, `--message` `TEXT` | Commit message in the parent. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm status`

Detailed state of each submodule (or only PATHS).

```text
pygitc subm status [OPTIONS] [PATHS]...
```

#### `pygitc subm sync`

Copy the URLs from .gitmodules into .git/config and the submodules' origin.

```text
pygitc subm sync [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `--recursive` | Also sync nested submodules. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm update`

Check out the recorded commit in each submodule (or the latest with --remote).

```text
pygitc subm update [OPTIONS] [PATHS]...
```

| Option | Description |
|---|---|
| `--init` | Initialize submodules that are not yet. |
| `--recursive` | Also update nested submodules. |
| `--remote` | Move to the latest commit of the tracked branch. |
| `--jobs` `INTEGER RANGE` | Fetch N submodules in parallel. |
| `--depth` `INTEGER RANGE` | Shallow fetch depth. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc subm url`

Read or change a submodule's URL.

```text
pygitc subm url [OPTIONS] COMMAND [ARGS]...
```

##### `pygitc subm url get`

Print the URL of the submodule at PATH.

```text
pygitc subm url get [OPTIONS] PATH
```

##### `pygitc subm url set`

Change the URL of the submodule at PATH (.gitmodules, .git/config and its origin).

```text
pygitc subm url set [OPTIONS] PATH URL
```

| Option | Description |
|---|---|
| `--push` | Push the submodule's branch to the new URL. |
| `--force-push` | Push with --force. |
| `--no-commit` | Stage .gitmodules but do not commit. |
| `-m`, `--message` `TEXT` | Commit message in the parent. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

### `pygitc tag`

Create, list, show and delete tags.

```text
pygitc tag [OPTIONS] COMMAND [ARGS]...
```

#### `pygitc tag create`

Create tag NAME at REF (default HEAD).

```text
pygitc tag create [OPTIONS] NAME [REF]
```

| Option | Description |
|---|---|
| `-m`, `--message` `TEXT` | Annotated tag message (lightweight tag without it). |
| `-f`, `--force` | Replace an existing tag. |
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc tag delete`

Delete tag NAME.

```text
pygitc tag delete [OPTIONS] NAME
```

| Option | Description |
|---|---|
| `--dry-run` | Show what would happen; change nothing. |
| `-y`, `--yes` | Answer yes to every prompt. |

#### `pygitc tag list`

List tags.

```text
pygitc tag list [OPTIONS]
```

| Option | Description |
|---|---|
| `--pattern` `GLOB` | Only tags matching GLOB, e.g. 'v1.*'. |

#### `pygitc tag show`

Show tag NAME.

```text
pygitc tag show [OPTIONS] NAME
```
