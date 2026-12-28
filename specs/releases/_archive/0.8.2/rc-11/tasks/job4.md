# Job 4 — generate CLI

Wave 3; waits on Job 3. The CLI imports only the stdlib and `rand_engine`; `generate` reads no stdin. Name safety is `dataset.legal_name`'s (rulings A6, A12), called for a table by the dataset check and for a column map's file stem by `generate`; the CLI has no rule of its own. `generate` writes one file per table, replaces a same-named file and deletes nothing (ruling A16).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | sr | AC73.1, AC73.2, AC73.3, AC73.8, AC73.9 | `tests/test_9_cli.py` | RED `generate` on a dataset: three formats, equals `from_dataset`, same bytes, `--rows` exits 2, overwrite (a re-run's files equal the first run's) and a file in `DIR` the run did not write unchanged byte for byte (ruling A16), a table named `method` | Job 3 |
| J4.T2 | sr | AC73.4-AC73.7, AC73.10 | `tests/test_9_cli.py` | RED single table with `--rows`, refused spec (exit 1, no file, no traceback), unreadable and non-JSON file, usage exits, path-traversal names, a column map's stem refused by the name rule (`CON.json`, `con.json`, `orders.v2.json`: exit 1, one `error:` line naming the stem, no file; ruling A12), no stdin, imports | J4.T1 |
| J4.T3 | sr | AC73.1-AC73.10 | `rand_engine/cli.py` | the subparser, `is_dataset`, `legal_name` for a column map's stem, the writer call, exit codes, `--help` stating that a same-named file is replaced and nothing is deleted (ruling A16); owner `tests/test_9_cli.py` | J4.T2 |

Delivered where it differs from a row (reasons: the grill record of the PLAN's Sources, under each ruling id):

- J4.T3 (main thread, 2026-12-13, A31, A33): `generate` judges the whole dataset with `check_dataset` before any table is built (`{"tables": {}}` exits 1); it reads the document as bytes; the decoder's depth failure (`RecursionError`) is one `error:` line, exit 1.
