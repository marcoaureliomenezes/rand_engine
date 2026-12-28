# Job 7 — migration and error docs (wave 4)

Waits on: Job 5.

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J7.T1 | jr | AC67.3 | `docs/compatibility.md` | "Move from 0.8 to 1.0": every row of the rename table, the flat rewrite, one `.errors` example, the one-time seed change and what stays |
| J7.T2 | jr | AC67.4, AC66.2 | `docs/errors.md` | the 17 codes, `SpecValidationError` imported from `rand_engine`, what the schema cannot express |
| J7.T3 | jr | AC67.4 | `CHANGELOG.md` | one bullet per FR under the existing `## [Unreleased]` |

Done when, per task: `verify:`; `python -m pytest -q -p no:cacheprovider tests/test_docs.py`; `git grep -n 'Move from 0.8 to 1.0' -- docs/compatibility.md` prints one line; `docs/errors.md` names each of the 17 codes.
