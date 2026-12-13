# Job 1 — the lock on pandas 3

Wave 0; waits on —. Alone: no other tree of this repo is open while it runs (B13), so no tree flips the shared venv's pandas under it.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J1.T1 | jr | AC84.1, AC84.2 | `poetry.lock` | In its own task tree, run `poetry update pandas --lock --no-interaction` (Poetry 2.5.1; env `PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring`). Expected diff, measured in scratch: pandas 2.2.3 to 3.x; numpy gains a second marker block; the pytz block leaves; tzdata gains a platform marker; `content-hash`, pyspark and pyarrow unchanged. `git diff` of `pyproject.toml` and `.github/workflows/` is empty. Install the new lock into the shared venv as the dispatch brief says, then run the repo's `verify:` unpiped with `time`, exit code recorded. The hand-back records the `verify:` duration on pandas 3 beside 181.60 s (pandas 2.2.3, log `.dadaia/tmp/main-thread/20261213/hotfix-sibling-codeql-merge.log`), each with its log path. No test is written or edited; a red `verify:` is reported, not patched. | — |

Done: `verify:` exits 0 on pandas 3.x; no other file changed.
