# Architecture

```text
src/pygitc/
├── cli.py            root group, global options, error -> exit code mapping
├── context.py        AppContext: options + lazily resolved repository
├── errors.py         PygitcError hierarchy and ExitCode
├── output.py         human / JSON output
├── prompts.py        confirm(): --yes, non-interactive detection
├── fsutil.py         safe_rmtree (Windows read-only files), move, copy_tree
├── commands/         thin Click layer, one module per group
└── core/             git logic, no Click
    ├── repo.py       resolve_repo(), preconditions, run()/run_in()
    ├── branch.py, stage.py, commit.py, remote.py, tag.py, stash.py,
    ├── ops.py        merge / rebase / cherry-pick with shared verbs
    ├── config.py, status.py, setup.py
    └── submodule/
        ├── models.py     PathState, PathInfo, SubmoduleInfo, Step, Plan
        ├── inspect.py    detect_path_state(), list_submodules()
        ├── planner.py    build_add_plan(), build_remove_plan(), build_set_url_plan()
        ├── steps.py      Tx: every mutating action paired with its undo
        ├── executor.py   render(), execute() with rollback
        ├── actions.py    update, sync, absorb, foreach, branch set
        └── gitmodules.py .gitmodules through `git config -f`
```

## Layers

* **`commands/`** parses arguments, calls `core`, and renders the result with
  `Output.emit(data, human_renderer)`. With `--json`, the same data is printed as JSON.
* **`core/`** takes a `git.Repo` and returns plain data. It raises `PygitcError`
  subclasses, and the root group turns them into a message and an exit code.
* **Repository resolution** is lazy (`AppContext.repo`). Commands that need no
  repository, such as `init`, `clone` and `config --scope global`, never trigger it, and
  so never ask a question.

## Git access

* **Reads and writes go through the git CLI** (`repo.git.execute([...])`). Git is the
  reference implementation: its submodule and subtree behavior is what users expect, and
  GitPython's `Submodule.add/remove` helpers have known edge cases.
* **GitPython is used for** repository discovery, commit and tag objects, and
  configuration.
* **Submodules are always queried with short-lived git processes**, never with `git.Repo`
  objects. GitPython keeps helper processes (`git cat-file --batch`) running with their
  working directory inside the repository, and on Windows a directory that is some
  process's working directory cannot be deleted.

## The plan/execute pattern

```mermaid
sequenceDiagram
    participant C as commands/subm.py
    participant P as planner
    participant T as steps.Tx
    participant E as executor
    C->>P: build_add_plan(repo, AddOptions)
    P->>P: inspect, check preconditions
    P->>T: tx.backup_ref(), tx.untrack(), tx.register(), ...
    T-->>P: Step(do, undo)
    P-->>C: Plan(summary, steps, warnings)
    C->>E: render(plan)  (dry-run stops here)
    C->>C: ask once
    C->>E: execute(plan)
    E->>T: step.do() ...
    E-->>C: on failure: undo completed steps (reverse) -> exit 7
```

Rules for steps:

* **Every `undo` is idempotent.** On failure, the executor also calls the undo of the
  failed step itself, because it may have done half its work.
* **Irreversible steps (pushes) set `irreversible=True`.** The plan shows them and the
  rollback reports them.
* **Cleanup steps are `best_effort`.** Their failures only warn.
* **Temporary files live in `.git/pygitc/tmp-<time>`**, on the same filesystem as the
  work tree, so moves are atomic renames.
