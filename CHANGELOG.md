# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-10

### Added

- `subm add` handles every state of the target folder: missing (asks to create it), empty,
  tracked (converted with history via `git subtree split`, or `--fresh`), untracked
  (snapshot), ignored (`--force-ignored`) and nested repositories (adopted).
- Transactional plans with a backup ref, a single confirmation, `--dry-run`, and automatic
  rollback on failure, for `subm add`, `subm remove` and `subm url set`.
- `subm list|status|update|sync|absorb|foreach`, `subm url get|set`, `subm branch get|set|unset`.
- Command groups `branch`, `stage`, `commit`, `remote`, `tag`, `stash`, `merge`, `rebase`,
  `cherry-pick`, `config`, plus `init`, `clone` and `status`.
- Repository resolution: the current folder by default; a repository in a parent folder is
  used only after confirmation.
- Global `--json`, `--dry-run`, `--yes`, `--quiet`, `--verbose`, `--no-color`.
- Documented exit codes, Zensical documentation and a generated CLI reference.
