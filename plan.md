# `pygitc`: Python Git CLI (plan v2)

A command-line tool built on **Click** + **GitPython**, managed with **Poetry** and documented with **Zensical**.

Key decisions:
- `subm add` is the centerpiece. It handles every state the target folder can be in:
  - missing → ask the user, then create it;
  - an existing tracked folder → remove it from the main repo and turn it into the submodule;
  - an existing nested repo → adopt it;
  - an untracked folder → snapshot it.
- Converting an existing folder **preserves its history** (`git subtree split`) by default. `--fresh` creates the submodule from a single snapshot commit instead.
- A new folder needs **no URL**: without `-u`, a local repo is initialized and can be linked later with `subm url set`.

---

## 0. Commands

### 0.1 Naming conventions (applied to every command)

| Rule | Convention |
|------|------------|
| Shape | `pygitc <group> <verb> [<primary-arg>...] [options]`. Only `init`, `clone` and `status` are top-level verbs |
| Primary object | Always a **positional argument**: the branch/tag/remote name, URL or path. Options are only for modifiers (no more `-n <name>`, `-p <path>`) |
| Objects pygitc makes | `create` / `delete` / `list` / `show` / `rename` (branch, tag, stash) |
| Things registered in the repo | `add` / `remove` / `list` (remote, submodule, staged paths) |
| Settings | `get` / `set` / `unset` / `list` (config, submodule url/branch) |
| Multi-step operations | Same five verbs for `merge`, `rebase` and `cherry-pick`: `start`, `status`, `continue`, `skip`, `abort` |
| Short options | Each letter means one thing everywhere: `-m` message, `-b` branch, `-u` url, `-f` force, `-a` all, `-l` limit, `-r` repo, `-y` yes, `-q` quiet, `-v` verbose |
| Long options | `--force` (never `--force-with-lease`: pushes use lease semantics internally), `--recursive`, `--all`, `--scope`, `--author "Name <email>"` (one value) |
| Output | Human output by default; global `--json` for scripts (replaces `--porcelain`) |
| Git aliases | Hidden aliases ease muscle memory: `branch checkout`→`switch`, `stash push`→`save`, `stash drop`→`delete`, `subm rm`→`remove`. They are not shown in help |

### 0.2 Repository resolution (`-r/--repo`)

The repository is resolved once, in the root group, and stored in `AppContext`:

1. **`-r <path>` given** (or env `PYGITC_REPO`): `<path>` must be a repo work tree or inside one. No prompt. Otherwise exit 3.
2. **No `-r`: the current folder is the default.** If the current folder is a repo's top level (it contains `.git`, a directory or a gitfile), it is used silently.
3. **The current folder is not a repo top level:** search upward with `git.Repo(cwd, search_parent_directories=True)`.
   - **Found:** this is the only case that asks:
     `No git repository in D:\work\proj\src. Use the repository found at D:\work\proj? [Y/n]`
     - `--yes` (or env `PYGITC_YES=1`) accepts without asking.
     - In non-interactive mode (no TTY) without `--yes`: exit 4 with a hint to pass `-r` or `--yes`.
     - Answer `n`: exit 4, nothing done.
   - **Not found:** exit 3: `Not a git repository (or any parent up to D:\)`. Suggest `pygitc init`.
4. Commands that need no repo skip resolution: `init`, `clone`, and `config` with `--scope global|system`.
5. Inside a submodule the nearest `.git` wins, so a submodule work tree is the repo. The prompt names it, so the user sees the difference.

Implementation: `core/repo.py: resolve_repo(cwd, explicit, assume_yes, interactive) -> ResolvedRepo(repo, root, how: "explicit"|"cwd"|"uptree")`. It is pure and testable; the prompt is passed in as a callback.

### 0.3 Global options

`-r/--repo <path>`, `--json`, `-q/--quiet`, `-v/--verbose`, `--no-color`, `--dry-run`, `-y/--yes`, `--version`. `--dry-run` and `-y` are also accepted after the subcommand (`pygitc subm add libs/foo -y`). Values from both places are merged.

### 0.4 Commands

| Command | Description |
|---------|-------------|
| `init [<path>] [--bare] [-b <initial-branch>]` | Initialize a new repository (default: current folder) |
| `clone <url> [<dir>] [--depth N] [-b <branch>] [--recursive]` | Clone a repository; `--recursive` also clones submodules |
| `status [--short]` | Working-tree status (`--json` for scripts) |
| `branch list [--remote \| --all]` | List branches |
| `branch create <name> [--from <ref>] [--switch]` | Create a branch, optionally switching to it |
| `branch delete <name> [-f]` | Delete a branch; `-f` allows unmerged |
| `branch rename <old> <new> [-f]` | Rename a branch |
| `branch switch <name> [--create]` | Switch to a branch |
| `stage add [<paths>...] [-a]` | Stage paths, or everything with `-a` |
| `stage remove <paths>...` | Unstage (keeps working-tree changes) |
| `stage discard <paths>... [-f]` | Discard working-tree changes (asks for confirmation) |
| `stage diff [--staged] [<paths>...]` | Show unstaged or staged differences |
| `commit create -m <msg> [--amend] [--author "Name <email>"] [--allow-empty] [-a]` | Commit; `-a` stages tracked changes first |
| `commit list [-l N] [--format oneline\|short\|full] [<paths>...]` | History, optionally filtered by path |
| `commit show [<ref>]` | Show a commit (default `HEAD`) |
| `commit reset <ref> [--soft \| --mixed \| --hard]` | Move HEAD; `--hard` asks for confirmation |
| `remote add <name> <url>` | Register a remote |
| `remote remove <name>` | Unregister a remote |
| `remote list` | Show remotes and their URLs |
| `remote fetch [<name>] [--all] [--prune]` | Fetch |
| `remote push [<name>] [-b <branch>] [-f] [--set-upstream] [--tags]` | Push (`-f` = force-with-lease) |
| `remote pull [<name>] [-b <branch>] [--rebase]` | Fetch, then merge or rebase |
| `tag create <name> [<ref>] [-m <msg>] [-f]` | Lightweight tag, or annotated with `-m` |
| `tag list [--pattern <glob>]` / `tag show <name>` / `tag delete <name>` | Manage tags |
| `stash create [-m <msg>] [--include-untracked]` | Save working-tree changes |
| `stash list` / `stash show [<n>]` | Inspect the stash |
| `stash apply [<n>] [--index]` / `stash pop [<n>] [--index]` | Restore a stash (pop also deletes it) |
| `stash delete [<n>]` | Delete a stash |
| `merge start <branch> [--strategy <s>] [--no-ff] [--squash]` | Merge into HEAD |
| `rebase start <onto>` | Rebase the current branch |
| `cherry-pick start <sha>... [--no-commit]` | Apply commits to the current branch |
| `merge\|rebase\|cherry-pick status\|continue\|skip\|abort` | Same verbs for every multi-step operation (`skip` only for rebase and cherry-pick) |
| `subm add\|remove\|list\|status\|update\|sync\|foreach\|absorb` | Submodules: see §3 |
| `subm url get\|set <path> [<url>]` / `subm branch get\|set\|unset <path> [<branch>]` | Submodule settings |
| `config get <key>` / `set <key> <value>` / `unset <key>` / `list` `[--scope system\|global\|local]` | Configuration |

---

## 1. Evaluation of plan v1 (why v2 changed)

**Strengths:** the command set is clear, the `src/` layout is right, one module per command group, and there is a tests folder with a conftest fixture.

**Gaps and problems found**

| # | Issue | Fix |
|---|-------|-----|
| 1 | `pyproject.toml` has no Poetry build backend, dev groups or tool config | Use Poetry 2.x with PEP 621 `[project]` + `[build-system] poetry-core`; add the `dev` and `docs` dependency groups |
| 2 | `-r <path>` is repeated on every command | Make `-r/--repo` a **global** option. The default is the current folder; the upward search asks for confirmation (§0.2) |
| 3 | Click commands would mix CLI and git logic, which is hard to test | Add a `core/` layer (pure functions/classes that return dataclasses); `commands/` only parses input and formats output |
| 4 | No error model | Map `InvalidGitRepositoryError`, `NoSuchPathError` and `GitCommandError` to typed `PygitcError`s and documented exit codes |
| 5 | Machine-readable output only from `status --porcelain` | Global `--json`, `--quiet`, `--verbose`, `--no-color` |
| 6 | No safety for destructive operations | Global `--dry-run`, `-y/--yes`; prompts through `click.confirm`; outside a TTY without `--yes`, fail with exit code 4 instead of hanging |
| 7 | Naming is inconsistent: `merge do`, `rebase do`, `tag --msg` vs `-m`, `--author <name> <email>` (nargs=2) | One naming scheme (§0.1): `<group> <verb>`, positional primary objects, fixed verb sets, one meaning per short option. Staging moved to its own `stage` group |
| 8 | Missing common commands | `stash apply/show`, `commit reset/show`, `stage discard/remove`, `branch rename`, `tag show`, `config unset` |
| 9 | Tests are missing for init, clone and cherry-pick; no rule against network access | Add those tests; use local bare repos as "remotes" (no network); test on Windows, Linux and macOS in CI |
| 10 | Windows is not covered (and the user is on Windows) | Use forward slashes in git pathspecs; a `rmtree` onerror handler that clears read-only bits on `.git/objects`; CRLF notes |
| 11 | The `subm` section is too thin: `add` assumes the path is new and `remove` leaves `.git/modules` behind | Fully redesigned below (§3) |
| 12 | No docs, CI, lint, typing, changelog or versioning | Zensical docs (§4), GitHub Actions, ruff, mypy (strict), pre-commit, `CHANGELOG.md` |
| 13 | The git executable / version is never checked | At startup, check `git --version` ≥ 2.38 (needed for modern `submodule` and `subtree` behavior); give a clear error if git is missing |

---

## 2. Revised project structure

```
pygitc/
├── pyproject.toml            # Poetry 2.x, PEP 621
├── poetry.lock
├── zensical.toml             # docs config
├── README.md  CHANGELOG.md  LICENSE
├── .pre-commit-config.yaml
├── .github/workflows/ci.yml  # lint, mypy, pytest matrix, docs build
├── docs/                     # Zensical sources (see §4)
├── scripts/gen_cli_docs.py   # walks the Click tree → docs/reference/cli.md
├── src/pygitc/
│   ├── __init__.py  __main__.py  cli.py  py.typed
│   ├── context.py            # AppContext: repo, json, dry_run, yes, verbosity
│   ├── errors.py             # PygitcError hierarchy + exit codes
│   ├── output.py             # human/JSON renderers, tables, colors
│   ├── prompts.py            # confirm(): handles TTY, --yes, --dry-run
│   ├── fsutil.py             # safe_rmtree (Windows read-only), atomic move
│   ├── core/
│   │   ├── repo.py           # resolve_repo() (§0.2), require_clean(), op-in-progress checks
│   │   ├── branch.py commit.py remote.py tag.py stash.py ...
│   │   └── submodule/
│   │       ├── models.py     # SubmoduleInfo, PathState, Plan, Step
│   │       ├── inspect.py    # detect_path_state(), list/status readers
│   │       ├── planner.py    # build_add_plan(), build_remove_plan(), ...
│   │       ├── steps.py      # each Step: do() + undo() + describe()
│   │       ├── executor.py   # runs a Plan transactionally, rolls back on failure
│   │       └── gitmodules.py # .gitmodules read/write via GitConfigParser
│   └── commands/             # thin Click wrappers, one file per group
└── tests/
    ├── conftest.py           # tmp repos, bare remotes, repo-with-folder factories
    ├── core/test_submodule_*.py
    └── cli/test_*.py         # CliRunner end-to-end
```

**pyproject.toml** (Poetry 2.x: standard PEP 621 `[project]` table + Poetry-specific `[tool.poetry]`)
```toml
[project]
name = "pygitc"
version = "0.1.0"
description = "A friendly, safe Git CLI built on GitPython, with first-class submodule support"
readme = "README.md"
license = "MIT"
license-files = ["LICENSE"]
authors = [{ name = "<your name>" }]   # fill in; add email if desired
requires-python = ">=3.10,<4.0"
keywords = ["git", "cli", "gitpython", "submodule"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Environment :: Console",
    "Intended Audience :: Developers",
    "Operating System :: OS Independent",
    "Programming Language :: Python :: 3",
    "Topic :: Software Development :: Version Control :: Git",
    "Typing :: Typed",
]
dependencies = [
    "click (>=8.1,<9.0)",
    "gitpython (>=3.1.43,<4.0)",
]

[project.urls]
Homepage = "https://github.com/<owner>/pygitc"
Documentation = "https://<owner>.github.io/pygitc"
Repository = "https://github.com/<owner>/pygitc"
Changelog = "https://github.com/<owner>/pygitc/blob/main/CHANGELOG.md"

[project.scripts]
pygitc = "pygitc.cli:main"

# ---------------------------------------------------------------- Poetry
[tool.poetry]
requires-poetry = ">=2.0"
packages = [{ include = "pygitc", from = "src" }]
include = [{ path = "src/pygitc/py.typed", format = ["sdist", "wheel"] }]

[tool.poetry.group.dev.dependencies]
pytest = "^8.3"
pytest-cov = "^6.0"
pytest-xdist = "^3.6"        # parallel tests (each test uses its own tmp repo)
ruff = "^0.8"
mypy = "^1.13"
pre-commit = "^4.0"

[tool.poetry.group.docs]
optional = true              # installed only with --with docs

[tool.poetry.group.docs.dependencies]
zensical = "*"               # pin once the first version is chosen

# ---------------------------------------------------------------- Tools
[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
addopts = "-ra --strict-markers --strict-config"
markers = [
    "slow: end-to-end tests that run many git commands",
    "needs_subtree: requires the `git subtree` command",
]

[tool.coverage.run]
source = ["pygitc"]
branch = true

[tool.coverage.report]
show_missing = true
fail_under = 85
exclude_also = ["if TYPE_CHECKING:", "raise NotImplementedError"]

[tool.ruff]
line-length = 100
target-version = "py310"
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP", "SIM", "RUF", "PTH", "C4"]

[tool.mypy]
python_version = "3.10"
strict = true
files = ["src"]

[[tool.mypy.overrides]]
module = ["git.*"]
ignore_missing_imports = true

# ---------------------------------------------------------------- Build
[build-system]
requires = ["poetry-core>=2.0,<3.0"]
build-backend = "poetry.core.masonry.api"
```

Everyday Poetry commands:

| Task | Command |
|------|---------|
| Install (app + dev tools) | `poetry install` |
| Install with docs | `poetry install --with docs` |
| Run the CLI | `poetry run pygitc --help` |
| Tests | `poetry run pytest -n auto --cov` |
| Lint / format / types | `poetry run ruff check .` · `poetry run ruff format .` · `poetry run mypy` |
| Docs | `poetry run zensical serve` · `poetry run zensical build` |
| Add a dependency | `poetry add <pkg>` / `poetry add --group dev <pkg>` |
| Build wheel + sdist | `poetry build` |
| Lock after editing pyproject | `poetry lock` |

Notes: commit `poetry.lock` (this is an application). `src/pygitc/py.typed` marks the package as typed. Poetry 2 `poetry shell` is a plugin now: use `poetry env activate` instead.

**Exit codes:**

| Code | Meaning |
|------|---------|
| 0 | OK |
| 1 | Generic error |
| 2 | Usage error (Click) |
| 3 | Not a git repo / bad path |
| 4 | Confirmation required in non-interactive mode, or the user declined |
| 5 | Dirty working tree / operation in progress |
| 6 | Git command failed |
| 7 | Rollback performed after failure |
| 8 | Rollback failed (manual recovery printed) |

---

## 3. Submodule feature (`pygitc subm …`), full specification

### 3.1 Design principles
1. **Inspect → Plan → Confirm → Execute → Verify.**
   - Every mutating subcommand first builds a `Plan`, which is a list of `Step`s, each with `describe()`, `do()` and `undo()`.
   - `--dry-run` prints the plan and exits 0.
   - Otherwise the plan is shown, the user confirms once, and then the steps run.
2. **Transactional.**
   - Before any change, a backup ref `refs/pygitc/backup/<UTC-timestamp>` is written at HEAD.
   - The executor records the steps that completed.
   - On failure it runs `undo()` in reverse order, then exits with code 7.
   - If an undo itself fails, it prints the exact manual recovery commands and exits with code 8.
3. **Hybrid git access.**
   - Reads use GitPython objects (`repo.submodules`, `repo.index`, `GitConfigParser`).
   - Writes use `repo.git.submodule(...)` / `repo.git.subtree(...)`, because the git CLI is the reference implementation and GitPython's `Submodule.add/remove` has known edge-case bugs.
4. **Paths.** The user's path is normalized to a POSIX path relative to the repo root.
   - Reject paths outside the work tree, paths equal to the root, paths inside `.git`, and paths inside another submodule (unless `--recursive-target` is given).
5. **Preconditions** (each with a clear message):
   - the repo is not bare;
   - no merge, rebase, cherry-pick or bisect is in progress;
   - the parent work tree is clean, or at least clean under `<path>` when `--allow-dirty` is set;
   - git ≥ 2.38;
   - `git subtree` is available (needed only for the conversion path).

### 3.2 Path state detection (`inspect.detect_path_state`)

| State | How it is detected | Action taken by `subm add` |
|-------|--------------------|----------------------------|
| `MISSING` | `not path.exists()` | **Ask:** "Folder `<p>` does not exist. Create it? [y/N]". Then case A |
| `EMPTY_DIR` | is a dir with no entries | Case A, without the create prompt |
| `IS_FILE` | `path.is_file()` | Error: a file is not a folder |
| `ALREADY_SUBMODULE` | index entry mode `160000`, or a section in `.gitmodules` | Error; suggest `subm update`, `subm sync` or `subm url set` |
| `NESTED_REPO` | `path/.git` exists (dir or gitfile), not a gitlink in the parent | Case B: adopt |
| `TRACKED_DIR` | `repo.git.ls_files(path)` is not empty | Case C: convert and preserve history |
| `UNTRACKED_DIR` | has files, none tracked | Case D: snapshot into a new repo |
| `IGNORED_DIR` | `git check-ignore` matches | Warn, require `--force-ignored`, then case D |

Mixed folders (some tracked, some untracked or ignored files) go through case C. Untracked and ignored files are carried over into the new submodule's work tree as untracked files, and the summary lists them.

### 3.3 `subm add`: signature
```
pygitc subm add <path> [-u <url>] [-b <branch>] [--name <name>]
                [--fresh] [--depth N] [--push/--no-push] [--force-push]
                [--allow-dirty]
                [--force-ignored] [--keep-backup/--drop-backup]
                [--no-commit] [-m <message>] [-y] [--dry-run]
```
- `--fresh`: for case C (tracked folder), skip `git subtree split`. The new submodule starts from a single snapshot commit (`"Initial import of <path>"`) of the folder's current tracked files, using the case D flow. Its history stays only in the parent repo. This is faster, works without `git subtree`, and gives a clean start. With `MISSING`/`EMPTY_DIR` it has no effect. With `NESTED_REPO` it is rejected, because the existing history is the repo itself. The confirmation summary always says which mode is used: "history: preserved (N commits)" or "history: fresh snapshot".
- `--name`: defaults to the path.
- `-b`: recorded as `submodule.<name>.branch`.
- `--push`: default on when `-u` is given and the remote is empty. It pushes the split or snapshot history to the URL.
- `-m`: the parent commit message. The default is `"Add submodule <name>"` or `"Convert <path> into submodule <name>"`.

### 3.4 Case A: folder missing or empty
1. Prompt to create the folder (skipped with `--yes`; refused in non-TTY mode).
2. `mkdir` with parents. Undo: remove only the directories we created.
3. **With `-u`:** `git clone [-b] [--depth] <url> <path>` into the created folder, then register it with `git submodule add` (git adopts the existing clone). *Verified: `git submodule add` refuses a pre-existing empty folder, so pygitc clones itself.* Relative URLs (`./x`, `../x`) are resolved like git does (against the parent's `origin`, else its folder); `--depth` with a local path uses a `file://` URL.
4. **Without `-u`:** in `<path>`, run `git init -b <branch or main>`, then make an empty commit `"Initial commit"`. It is always made: git cannot register a repository that has no commit.
   - Register with `git submodule add ./<path> <path>`; git adopts the existing repo.
   - Then **warn**: the URL is local-only, so clones of the parent cannot fetch it until `pygitc subm url set` is run and the repo is pushed.
5. `git submodule absorbgitdirs <path>`. This moves the `.git` into `.git/modules/<name>`.
6. Commit `.gitmodules` + the gitlink (unless `--no-commit` is given).

### 3.5 Case B: nested repo (adopt)
1. Validate the nested repo: it has at least one commit, its work tree is clean (or it is stashed with consent), and it is not in a detached or rebase state.
2. URL: `-u`, else the nested repo's `origin`, else local-only (same warning as A.4).
3. If the parent tracks files under `<path>`, run `git rm -r --cached <path>`. Undo: `git reset <backup> -- <path>`.
4. `git submodule add [--name] [-b] <url> <path>`. Git prints "Adding existing repo at…".
5. `absorbgitdirs`, then commit.

### 3.6 Case C: tracked folder → submodule with history
*(This is the default. With `--fresh`, steps 2–3 are replaced by: copy the tracked files of `<path>` into `<tmp>/<name>`, `git init -b <branch>`, `git add -A`, commit `"Initial import of <path>"`. The remaining steps are the same.)*

1. Write the backup ref. Check that `git subtree` exists; if it does not, error with install hints and suggest `--fresh` (do **not** silently lose history).
2. `git subtree split --prefix=<path> -b pygitc/split/<name>` (add `--rejoin` only on request). Print the number of commits extracted.
3. Run `git clone --no-local --branch pygitc/split/<name> --single-branch <parent> <tmp>/<name>`, using a temp dir that pygitc creates.
   - Rename the branch to `-b`, or to `main`.
4. If `-u`: `git remote set-url origin <url>`; otherwise remove `origin`.
   - If `--push` is set: `git ls-remote <url>` must be empty (unless `--force-push`), then run `git push -u origin <branch>`.
   - The plan says clearly that **pushing cannot be undone automatically**.
5. Move untracked and ignored files from `<path>` into a holding dir (`<tmp>/holding`).
6. `git rm -r --cached <path>`, then `safe_rmtree(<path>)` (Windows-safe).
7. Move `<tmp>/<name>` to `<path>` (atomic move, with a copy+delete fallback across drives).
8. `git submodule add [--name] [-b] <url or ./path> <path>` (adopts), then `absorbgitdirs`.
9. Restore the files from the holding dir into `<path>`.
10. A single parent commit holds the removal of the tracked files, `.gitmodules` and the gitlink.
11. Clean up: delete `pygitc/split/<name>` and the temp dirs, and keep the backup ref unless `--drop-backup` is given.
12. Verify:
    - `git submodule status <path>` shows the expected SHA;
    - the submodule HEAD tree equals the tree of `<backup>:<path>` (`git rev-parse <backup>:<path>` == submodule `HEAD^{tree}`);
    - the parent `git status` is clean.

**Undo for case C:**
- `git reset --hard <backup>` (safe, because a clean tree was required);
- restore the holding dir;
- remove the moved repo, the `.git/modules/<name>` folder and the split branch.

### 3.7 Case D: untracked folder (snapshot)
1. `git init` inside the folder.
2. `git add -A` and commit `"Initial import"`. Respect a `.gitignore` inside the folder; files ignored by the parent are included only with `--force-ignored`.
3. Then continue as in case B, steps 2 to 5.

### 3.8 Other subcommands

| Command | Behavior |
|---------|----------|
| `subm list [--recursive]` | Table / JSON columns: name, path, url, branch, recorded SHA, checked-out SHA, state (`ok`, `uninitialized`, `modified`, `out-of-sync`, `missing`, `local-only-url`) |
| `subm status [<path>...]` | Detailed view: ahead/behind of the tracked branch, dirty files, URL mismatch between `.gitmodules` and `.git/config` |
| `subm update [<path>...] [--init] [--recursive] [--remote] [--jobs N] [--depth N]` | Wraps `git submodule update`; `--remote` follows the tracked branch |
| `subm sync [--recursive]` | Copies the URLs in `.gitmodules` into local config |
| `subm url set <path> <url> [--push]` / `subm url get <path>` | Updates `.gitmodules` + config + the submodule's origin; optionally pushes. This is how local-only submodules get fixed |
| `subm branch set <path> <branch>` / `get` / `unset` | Sets `submodule.<name>.branch` |
| `subm foreach [--recursive] -- <cmd…>` | Runs a command in each submodule; aggregates exit codes |
| `subm absorb [<path>...]` | `git submodule absorbgitdirs` |
| `subm remove <path> [--keep-files] [-f] [--no-commit]` | Planned and transactional: `git submodule deinit -f`, `git rm -f`, removal of `.git/modules/<name>`, cleanup of empty `.gitmodules`, commit. `--keep-files` converts the folder back into plain tracked files in the parent (the reverse of case C, as a snapshot) |

### 3.9 Tests (`tests/core/test_submodule_*.py`, `tests/cli/test_subm.py`)
- **Fixtures:** `parent_repo`, `bare_remote` (empty), `parent_with_tracked_folder(history=N commits)`, `parent_with_nested_repo`, `parent_with_untracked_folder`.
- **One test per PathState**, checking the resulting `.gitmodules`, the gitlink mode `160000`, `.git/modules/<name>`, and a clean status.
- **History preserved:** `git log --oneline` in the submodule has N commits, and the tree equality holds.
- **`--fresh`:** the submodule has exactly 1 commit, the tree equality still holds, and it works with `git subtree` mocked as unavailable. `--fresh` on a nested repo → usage error.
- **Prompt behavior:**
  - `input="n\n"` → exit 4 and nothing created;
  - `--yes` → created;
  - non-TTY without `--yes` → exit 4.
- **`--dry-run`:** the repo is byte-identical before and after (compare `git status`, the refs and the filesystem listing).
- **Rollback:** inject a failure into step N (monkeypatch `Step.do`) and assert the repo state equals the backup and the temp dirs are gone.
- **Remove:**
  - removes every trace;
  - `--keep-files` restores the files as tracked.
- **Windows:** read-only `.git` objects get deleted, and paths with spaces and backslashes work.

---

## 4. Documentation with Zensical
- `zensical.toml` at the root (site name, nav, theme features: search, code copy, tabs, admonitions). Check the config format against the installed Zensical version during implementation.
- `docs/` layout:
  - `index.md`: overview and feature list.
  - `getting-started/installation.md`: pipx/Poetry install, git requirement.
  - `getting-started/quickstart.md`.
  - `guide/global-options.md`: `--repo`, `--json`, `--dry-run`, `--yes`, exit codes.
  - `guide/<group>.md`: one page per command group.
  - `guide/submodules.md`: the **long guide**. It covers:
    - the state table;
    - each case (A to D) with before/after trees;
    - mermaid flow diagrams of the plan/rollback flow;
    - the history-preservation explanation;
    - the local-only URL workflow;
    - recovery from the backup ref;
    - FAQ.
  - `reference/cli.md`: generated by `scripts/gen_cli_docs.py` from the Click tree, so it never drifts.
  - `development/architecture.md`, `development/contributing.md`, `changelog.md`.
- Commands: `poetry run zensical serve` (preview), `poetry run zensical build` (output to `site/`). CI builds the docs on every PR.

---

## 5. Other enhancements (lower priority)
- Shell completion: document `_PYGITC_COMPLETE=…` for bash, zsh, fish and PowerShell.
- A `--version` flag that shows the pygitc, GitPython and git versions.
- Logging: `-v` prints each underlying git command (via `GIT_PYTHON_TRACE` or our own wrapper). This is useful for teaching and debugging.
- Use Rich for tables only if you want it; Click styles alone are enough.

---

## 6. Implementation status (v0.1.0, built 2026-12-10)

Everything in §0 to §4 is implemented. 106 tests, 89% coverage, ruff + mypy --strict clean, Zensical docs build with no issues. Where the implementation differs from the original plan:

| Topic | Change | Why |
|---|---|---|
| `--initial-commit/--no-initial-commit` | Removed; the initial commit is always made | git cannot register a submodule repository with no commits |
| Case A with URL | pygitc clones, then adopts | `git submodule add` refuses an existing empty folder |
| `subm remove` | `.git/modules/<name>` is **moved** to `.git/pygitc/removed-modules/` (deleted only with `--drop-backup`) | Commits that were never pushed are not lost |
| `subm remove` | Untracked or ignored leftovers are set aside before `git rm` | `git rm` fails on a non-empty folder |
| `--keep-files` | Only the files the submodule tracked become tracked in the parent | Untracked files stay untracked |
| Rollback | The failed step's own undo also runs; all undos are idempotent | A step can fail after doing part of its work |
| Submodule queries | Short-lived `git` processes, not `git.Repo` objects | GitPython helper processes keep a working directory inside the submodule, which blocks deleting it on Windows |
| Zensical | Docs dependency restricted to Python >= 3.11 | Zensical requires it; the tool itself supports 3.10+ |

## 7. Implementation order (historical)
1. Scaffold the project: `poetry new --src`, then pyproject, core/commands skeleton, conftest.
2. Implement the core infrastructure: context, errors, output, prompts, fsutil.
3. Implement `core/submodule` in this order: inspect → planner → steps → executor. Then the CLI wrapper, then tests.
4. Implement the remaining command groups with tests.
5. Docs: Zensical config, pages, gen script; CI workflow.

## Verification
- `poetry install --with docs` succeeds; `poetry run pygitc --help` lists all groups.
- `poetry run pytest --cov=pygitc` passes on Windows (locally) and in the CI matrix.
- Manual submodule scenario on a scratch repo:
  1. Create a repo with `libs/foo` tracked across 3 commits.
  2. Run `pygitc subm add libs/foo --dry-run`; check the plan.
  3. Run it for real; check that `git -C libs/foo log` shows 3 commits and the parent status is clean.
  4. Run `pygitc subm add newdir`; answer the prompt with `n`, then `y`.
  5. Run `pygitc subm remove libs/foo --keep-files`.
- `poetry run zensical build` finishes without warnings; `reference/cli.md` is regenerated.
- Repo resolution (`tests/core/test_repo_resolution.py`):
  - cwd at the repo top level → used, no prompt;
  - cwd in a subfolder → prompt; `y` uses the parent repo; `n` → exit 4;
  - `--yes` → no prompt; non-TTY without `--yes` → exit 4;
  - `-r` pointing at a subfolder → used, no prompt; no repo anywhere → exit 3;
  - `init`/`clone` never prompt.
- `ruff check` and `mypy --strict src` are clean.
