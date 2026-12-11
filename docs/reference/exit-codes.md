# Exit codes

| Code | Name | Meaning |
|---:|---|---|
| 0 | OK | Success. |
| 1 | ERROR | Generic failure, or a "soft" failure: `config get` of an unset key, a merge or rebase stopped on conflicts, `subm foreach` failed in some submodule. |
| 2 | USAGE | Invalid command line or options that do not make sense together. |
| 3 | NOT_A_REPO | No repository found, or a path outside the repository. |
| 4 | CONFIRMATION | A question was needed but the input is not interactive and `--yes` was not given, or you answered *no*. |
| 5 | DIRTY | Uncommitted or staged changes, or a merge/rebase/cherry-pick in progress, block the command. |
| 6 | GIT_FAILED | A git command failed; its message is shown. |
| 7 | ROLLED_BACK | A planned operation failed part-way; every completed step was undone. |
| 8 | ROLLBACK_FAILED | A planned operation failed and undoing it failed too; follow the printed recovery hint. |

In shell scripts:

```bash
pygitc --yes subm add libs/foo -u "$URL"
case $? in
  0) echo "done" ;;
  5) echo "commit or stash your changes first" ;;
  7) echo "failed, nothing changed" ;;
  *) echo "error" ;;
esac
```
