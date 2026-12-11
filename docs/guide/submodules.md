# Submodules

A **submodule** is a git repository living inside another repository (the *parent*). The
parent does not store the submodule's files: it stores a pointer to one exact commit of
it (a *gitlink*) and the submodule's URL in a file named `.gitmodules`.

`pygitc subm` makes working with submodules safe and predictable. Its centerpiece,
`subm add`, accepts **any** folder: missing, empty, already tracked by the parent,
untracked, or already a repository of its own. It works out what is there and does the
right thing for that case.

```text
pygitc subm add <path> [-u URL] [options]
```

## The safety model

Every command that changes something (`subm add`, `subm remove`, `subm url set`) follows
the same five phases:

```mermaid
flowchart LR
    I[Inspect<br/>read-only] --> P[Plan<br/>list of steps]
    P --> C{Confirm<br/>once}
    C -- no / --dry-run --> X[Stop:<br/>nothing changed]
    C -- yes --> E[Execute<br/>step by step]
    E -- a step fails --> R[Roll back<br/>completed steps]
    E -- all steps ok --> V[Verify]
```

1. **Inspect.** pygitc looks at the path and the repository, and checks every
   precondition before anything changes:
    * the repository is not bare;
    * no merge, rebase or cherry-pick is in progress;
    * nothing is staged;
    * the working tree is clean.
2. **Plan.** The result is a numbered list of steps, which pygitc prints with a summary
   (path, state, URL, how history is handled, which files are carried over) and any
   warnings.
3. **Confirm.** You are asked once.
    * `-y/--yes` answers for you.
    * `--dry-run` prints the plan and stops.
    * In a script (no terminal) without `--yes`, pygitc exits with code 4 instead of
      waiting for an answer.
4. **Execute.**
    * The first step always writes a **backup ref**, `refs/pygitc/backup/<UTC time>`,
      pointing at your current `HEAD`.
    * Each step has an exact *undo*. If any step fails, the completed steps are undone in
      reverse order and pygitc exits with code 7.
    * If an undo also fails (very unlikely), pygitc exits with code 8 and prints how to
      recover by hand.
5. **Verify.** When a tracked folder is converted, pygitc checks two things:
    * the submodule's content is byte-for-byte the folder you had;
    * the gitlink points at the submodule's `HEAD`.

!!! tip "Always try `--dry-run` first"
    `pygitc subm add libs/foo --dry-run` shows exactly what would happen and changes
    nothing: no files, refs, index or config.

## `subm add`: what happens for each kind of folder

pygitc first classifies the path:

| What is at `<path>` | State | What `subm add` does |
|---|---|---|
| nothing | `missing` | **asks "Folder … does not exist. Create it?"**, then case A |
| an empty folder | `empty-dir` | case A (no create question) |
| a folder whose files the parent tracks | `tracked-dir` | case C: **convert**, keeping history |
| a folder with files, none tracked | `untracked-dir` | case D: snapshot into a new repository |
| a folder the parent ignores | `ignored-dir` | case D, only with `--force-ignored` |
| a folder with its own `.git` | `nested-repo` | case B: **adopt** it as-is |
| a file | `is-file` | refused |
| already a submodule | `already-submodule` | refused (use `update`, `sync`, `url set`) |

pygitc also refuses:

* the repository root;
* anything inside `.git`;
* paths outside the work tree;
* paths inside another submodule.

Paths are relative to your current folder, as with any command line tool. pygitc
converts them to paths relative to the repository root.

### Case A: missing or empty folder

=== "With a URL"

    ```console
    $ pygitc subm add libs/http -u https://github.com/acme/http.git
    Add submodule 'libs/http' at libs/http
      state   : missing
      action  : create folder
      content : clone https://github.com/acme/http.git
    Steps:
       1. Save a backup ref refs/pygitc/backup/20261210T101500Z at HEAD
       2. Create folder …/libs/http
       3. Clone https://github.com/acme/http.git into …/libs/http
       4. Register libs/http as submodule 'libs/http' with URL … (.gitmodules + gitlink)
       5. Move the submodule's .git into .git/modules/libs/http (absorbgitdirs)
       6. Commit in the parent repository: "Add submodule libs/http"
       7. Clean up: remove temporary files
    Folder 'libs/http' does not exist. Create it and add the submodule? [y/N]
    ```

    * `-b/--branch` chooses the branch to check out and records it as the tracked
      branch.
    * `--depth N` makes a shallow clone and records `shallow = true`.

=== "Without a URL"

    ```console
    $ pygitc subm add tools/scripts
    ```

    pygitc creates the folder, runs `git init -b main` inside it and makes one empty
    *Initial commit*, so the parent has a commit to point at. Then it registers the
    submodule.

    The submodule's URL is the placeholder `./tools/scripts`. You can work with the
    submodule normally, but **clones of the parent cannot fetch it** until you give it a
    real remote:

    ```console
    $ pygitc subm url set tools/scripts https://github.com/acme/scripts.git --push
    ```

    `subm list` shows such submodules with the state `local-only-url`.

Relative URLs (`../lib.git`, `./sub`) are resolved the way git resolves them:

* relative to the parent's `origin` URL when the parent has one;
* otherwise relative to the parent's folder.

`.gitmodules` keeps the relative form.

### Case B: a folder that is already a repository (adopt)

If `<path>/.git` exists, the folder is a *nested repository*. Maybe you cloned something
into your project, or ran `git init` inside a folder. pygitc **adopts it as-is**:

1. It checks that the nested repository has at least one commit and no uncommitted
   changes to tracked files.
2. It picks the URL:
    * `-u/--url` if you gave one, which also becomes the nested repository's `origin`;
    * otherwise the nested repository's existing `origin`;
    * otherwise the local placeholder, as in case A.
3. If the parent was *also* tracking files inside that folder, they are untracked in the
   parent and stay on disk.
4. It registers the submodule. The checked-out commit is not touched.
5. It moves the nested `.git` folder into `.git/modules/<name>` (`absorbgitdirs`), which
   is where git keeps submodule repositories.

`--fresh` is refused in this case: the nested repository's history already belongs to it.

### Case C: a tracked folder becomes a submodule (convert)

This is the "remove it from the main repository and make it the submodule" operation.
Suppose `libs/foo` is an ordinary folder of your project, with history:

```text
before                                   after
------                                   -----
project/                                 project/
├── .git/                                ├── .git/
│                                        │   └── modules/libs/foo/   ← submodule repo
├── README.md                            ├── .gitmodules             ← new
└── libs/foo/        (tracked files)     ├── README.md
    ├── a.py                             └── libs/foo/   (gitlink → commit X)
    ├── b.py                                 ├── .git    (file: gitdir: ../../.git/modules/libs/foo)
    └── notes.tmp    (untracked)             ├── a.py
                                             ├── b.py
                                             └── notes.tmp   (carried over, still untracked)
```

**History is preserved by default.** pygitc runs `git subtree split --prefix=libs/foo`,
which rewrites every commit that touched `libs/foo` into a commit of a new, standalone
history whose root is the folder. The new repository therefore starts with the full log of
the folder:

```console
$ pygitc subm add libs/foo -u git@github.com:acme/foo.git
…
  history       : preserved (up to 12 commits touching libs/foo/)
  tracked files : 37
  carried over  : 2 untracked/ignored item(s)
…
[3/18] Extract the history of libs/foo/ with git subtree split
      extracted 12 commit(s) into pygitc/split/libs/foo-20261210T101500Z
…
[17/18] Verify: same content as before, gitlink matches the submodule HEAD
      verified: the submodule content is identical to the old folder
```

The steps, in order:

1. Write the backup ref and create a private work area in `.git/pygitc/tmp-<time>`.
2. Extract the history (`git subtree split`) into a temporary branch.
3. Clone that branch into the work area. It becomes the new repository, with its branch
   named `main` (or `-b`).
4. Set its `origin` to the URL. Without a URL, the `origin` remote is removed.
5. **Push** the new history to the URL, if it should be pushed (see
   [pushing](#pushing-the-new-history)). This is the only step that cannot be undone, and
   the plan marks it.
6. Set aside the untracked and ignored files of the folder.
7. Stop tracking the folder in the parent (`git rm -r --cached`) and delete it from disk.
8. Move the new repository into its place, register it as a submodule and absorb its
   `.git`.
9. Put the untracked and ignored files back. They stay untracked in the submodule.
10. Commit in the parent: `Convert libs/foo into submodule libs/foo`.
11. Verify, then clean up the work area and the temporary branch.

The parent's own history is not rewritten: old commits still contain the folder's files,
so checking out an old commit still works.

#### `--fresh`: start from a single commit instead

```console
$ pygitc subm add libs/foo --fresh
```

With `--fresh`, history is **not** extracted. The new repository gets one commit,
`Initial import of libs/foo`, holding exactly the folder's current files. The full history
stays in the parent. Use it when:

* the folder's history is irrelevant, huge, or contains things you do not want to publish;
* `git subtree` is not installed. Without `--fresh`, pygitc refuses rather than silently
  losing history, and suggests `--fresh`.

Files are imported byte-for-byte, with no line-ending conversion.

### Case D: an untracked folder (snapshot)

If the folder has files but the parent tracks none of them, pygitc does the following in
place:

1. `git init`;
2. commits everything as `Initial import of <path>` (the folder's own `.gitignore` is
   respected);
3. registers and absorbs the new repository as in case B;
4. pushes to `-u URL` if that remote is empty.

If the **parent ignores** the folder (for example a `vendor/` rule in `.gitignore`), pygitc
asks for `--force-ignored` before importing it. Ignored folders often hold build output
you would not want in a repository.

### Pushing the new history

When a new history is created (cases C and D) and you gave `-u URL`:

| `--push` flag | Remote is empty | Remote has commits | Remote unreachable |
|---|---|---|---|
| *(default)* | pushes | does **not** push, warns | does not push, warns |
| `--push` | pushes | **error** (use `--force-push`) | **error** |
| `--no-push` | does not push | does not push | does not push |

If nothing is pushed, the parent records a commit that exists only on your machine.
Push it later with `pygitc subm url set <path> <url> --push`.

In case B (adopt), pushing only happens with an explicit `--push`.

### All `subm add` options

| Option | Meaning |
|---|---|
| `-u, --url URL` | Remote URL of the submodule. Optional. |
| `-b, --branch NAME` | Branch to clone / name of the new branch (default `main`); recorded as the tracked branch. |
| `--name NAME` | Submodule name in `.gitmodules` (default: the path). |
| `--fresh` | Tracked folder: one snapshot commit instead of the extracted history. |
| `--depth N` | Shallow clone (new folders with a URL only). |
| `--push / --no-push` | Push the new history to the URL (default: only if the remote is empty). |
| `--force-push` | Push even if the remote already has commits. |
| `--allow-dirty` | Allow uncommitted changes *outside* the path (never inside it). |
| `--force-ignored` | Import a folder the parent ignores. |
| `--keep-backup / --drop-backup` | Keep the backup ref afterwards (default: keep). |
| `--no-commit` | Stage everything but do not commit in the parent. |
| `-m, --message TEXT` | Commit message in the parent. |
| `--dry-run` | Show the plan, change nothing. |
| `-y, --yes` | Do not ask. |

## Inspecting submodules

```console
$ pygitc subm list
PATH       NAME       STATE           RECORDED    BRANCH  URL
libs/foo   libs/foo   ok              3a0c093a23  main    git@github.com:acme/foo.git
tools/sh   tools/sh   local-only-url  77e1b0c2d1  -       ./tools/sh
```

| State | Meaning | What to do |
|---|---|---|
| `ok` | Checked out at the recorded commit, clean. | |
| `uninitialized` | Registered but not cloned (typical after `git clone`). | `pygitc subm update --init` |
| `modified` | The checked-out commit differs from the recorded one. | Commit the new gitlink, or `subm update` to go back |
| `dirty` | Uncommitted changes inside the submodule. | Commit them inside the submodule |
| `out-of-sync` | URL in `.git/config` differs from `.gitmodules`. | `pygitc subm sync` |
| `local-only-url` | Placeholder URL, no remote yet. | `pygitc subm url set PATH URL --push` |
| `missing` | In `.gitmodules` but no gitlink in the index. | Remove the entry, or add again |
| `no-gitmodules-entry` | Gitlink without a `.gitmodules` entry. | `pygitc subm remove` it, or add it properly |

`pygitc subm status [PATHS]` adds details:

* the changed files;
* the current branch (submodules are usually on a *detached HEAD*, which is normal);
* how far ahead or behind `origin/<branch>` the submodule is.

Use `--json` for scripts.

## Keeping submodules up to date

| Command | What it does |
|---|---|
| `pygitc subm update [PATHS] --init` | Clone missing submodules and check out the recorded commits. |
| `pygitc subm update --remote` | Move each submodule to the latest commit of its tracked branch; then commit the new gitlinks in the parent. |
| `pygitc subm update --recursive --jobs 4` | Include nested submodules, fetch in parallel. |
| `pygitc subm sync` | Copy URLs from `.gitmodules` into `.git/config` (after someone changed a URL). |
| `pygitc subm absorb` | Move any submodule `.git` folders into `.git/modules`. |
| `pygitc subm foreach -- git status -s` | Run a command in every submodule; the exit code is 1 if it failed anywhere. `PYGITC_SM_NAME` and `PYGITC_SM_PATH` are set. |

## Changing a URL or a tracked branch

```console
$ pygitc subm url set libs/foo git@github.com:acme/foo.git          # updates .gitmodules,
                                                                     # .git/config and origin
$ pygitc subm url set tools/sh https://example.com/sh.git --push    # and publishes it
$ pygitc subm branch set libs/foo develop     # `subm update --remote` follows develop
$ pygitc subm branch unset libs/foo
```

Both commit `.gitmodules` in the parent unless you pass `--no-commit`. `url set` is
transactional, like `add`.

## Removing a submodule

```console
$ pygitc subm remove libs/foo
```

The steps, all undone if anything fails:

1. `git submodule deinit -f`: the submodule's work tree is emptied and its config entry
   removed.
2. Files git leaves behind (untracked or ignored) are set aside.
3. `git rm`: the gitlink and the `.gitmodules` entry go. If `.gitmodules` becomes empty,
   it is deleted.
4. `.git/modules/<name>` is **moved** to `.git/pygitc/removed-modules/…` rather than
   deleted. Commits that were never pushed are not lost. `--drop-backup` deletes it.
5. A commit is made in the parent: `Remove submodule libs/foo`.

pygitc refuses if the submodule has uncommitted changes. You then have three choices:

* commit them inside the submodule;
* pass `--keep-files`;
* force with `-f`.

### `--keep-files`: back to a plain folder

`pygitc subm remove libs/foo --keep-files` is the reverse of the conversion. The folder
stays with all its files, but it becomes an ordinary folder tracked by the parent:

* files the submodule tracked become tracked by the parent;
* untracked files stay untracked.

The commit is `Convert submodule libs/foo into a plain folder`. The submodule's history
stays in the backup git directory.

## Recovering

Every run that changed something leaves a backup ref, unless you passed `--drop-backup`:

```console
$ git for-each-ref refs/pygitc/backup/
3a0c093… commit refs/pygitc/backup/20261210T101500123456Z
```

To return the parent to exactly how it was before a `subm add`:

```console
$ git reset --hard refs/pygitc/backup/20261210T101500123456Z
$ rm -rf libs/foo .git/modules/libs/foo       # the submodule's files and repository
$ git checkout -- libs/foo                     # if it was a tracked folder
```

Delete old backup refs with `git update-ref -d refs/pygitc/backup/<time>`.

## FAQ

Why does pygitc move the submodule's `.git` into `.git/modules`?
:   This is git's own layout for submodules (`git submodule absorbgitdirs`). It lets git
    delete and re-create the submodule's work tree, for example when you switch to a
    branch without it, without losing the submodule's repository.

Can I convert a folder that contains other submodules?
:   Not directly. Remove the inner submodules first (`pygitc subm remove`), convert the
    folder, then add them again inside the new submodule.

What does "carried over" mean in the plan?
:   Untracked and ignored files of a converted folder (build output, local notes, `.env`
    files) are moved into the new submodule's work tree, where they stay untracked. They
    are never committed anywhere.

Local paths as URLs fail with "transport 'file' not allowed".
:   Since git 2.38.1, git refuses to clone submodules from local paths unless
    `protocol.file.allow` is `always`. pygitc does not change this security setting for
    you. If you understand the implications, run
    `git config --global protocol.file.allow always`.

Is the parent's history rewritten?
:   Never. Converting a folder only adds a commit. Old commits still contain the folder's
    files.
