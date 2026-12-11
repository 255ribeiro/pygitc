# pygitc

A friendly, safe Git command line built on [GitPython](https://github.com/gitpython-developers/GitPython),
with first-class **submodule** support.

```console
$ pygitc subm add libs/foo -u https://example.com/foo.git
Add submodule 'libs/foo' at libs/foo
  path          : libs/foo
  state         : tracked-dir
  action        : convert tracked folder into a submodule
  history       : preserved (up to 12 commits touching libs/foo/)
  ...
Proceed? [y/N]
```

## Highlights

- **`subm add` handles any folder:**
  - **missing:** it asks before creating it;
  - **already tracked:** the folder is turned into a submodule and *keeps its history* (or
    starts from one commit with `--fresh`);
  - **untracked:** the files become the submodule's first commit;
  - **already a git repository:** it is adopted as-is.
- **Safe by design:**
  - every change is planned, shown and confirmed once;
  - a backup ref is written first;
  - a failure undoes every completed step;
  - `--dry-run` shows the plan without changing anything.
- **One consistent command shape:** `pygitc <group> <verb> <thing> [options]`.
- **Script friendly:**
  - `--json` gives machine-readable output;
  - `--yes` answers prompts;
  - pygitc never hangs waiting for input in a script;
  - exit codes are documented.

## Install

```console
pipx install pygitc          # once published
# from source:
poetry install
poetry run pygitc --help
```

Requires Python 3.10+ and git 2.38+.

## Documentation

```console
poetry install --with docs
poetry run zensical serve
```

The sources are in [`docs/`](docs/). The submodule guide is
[`docs/guide/submodules.md`](docs/guide/submodules.md).

## Development

```console
poetry install
poetry run pytest -n auto --cov
poetry run ruff check . && poetry run mypy
```

## License

MIT
