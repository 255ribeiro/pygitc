# Contributing

```console
poetry install --with docs
poetry run pre-commit install
```

| Task | Command |
|---|---|
| Tests (parallel, with coverage) | `poetry run pytest -n auto --cov` |
| One test file | `poetry run pytest tests/test_submodule_add.py -q` |
| Lint / format | `poetry run ruff check . --fix` · `poetry run ruff format .` |
| Types | `poetry run mypy` |
| Regenerate the CLI reference | `poetry run python scripts/gen_cli_docs.py` |
| Preview the docs | `poetry run zensical serve` |
| Build wheel + sdist | `poetry build` |

## Test conventions

* **No network.** Remotes are local bare repositories (fixtures `bare_remote`,
  `lib_remote`).
* **Isolated git configuration.** An autouse fixture points `GIT_CONFIG_GLOBAL` at a
  temporary file with a test identity, `init.defaultBranch=main`,
  `protocol.file.allow=always` and `core.autocrlf=false`.
* **Prompts.** `run_cli(..., interactive=True, input="y\n")` sets
  `PYGITC_INTERACTIVE=1`. Without it, the CLI behaves as in a script.
* **"Nothing changed" assertions** compare `snapshot(repo)` before and after: files and
  hashes, refs, index, status, `.git/modules`, temp folders and local config.
* **Rollback tests** wrap a `Tx` step factory so that its step fails after doing its
  work. Then they assert the snapshot is unchanged.

## Adding a command

1. Put the logic in `core/<group>.py`. It returns data and raises `PygitcError`.
2. Add a thin Click command in `commands/<group>.py`:
    * use `@mutating` if it changes something;
    * call `dry_run_notice()` first;
    * render with `a.out.emit(data, human)`.
3. Follow the [conventions](../guide/global-options.md): a positional primary argument
   and the standard verbs and short options.
4. Add tests and regenerate `docs/reference/cli.md`.
