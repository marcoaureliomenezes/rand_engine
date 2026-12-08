# Job 4 — generate CLI

Wave 3; waits on Job 3. The CLI imports only the stdlib and `rand_engine`; `generate` reads no stdin. Table-name safety is the dataset check's (ruling A6), not the CLI's.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | sr | AC73.1, AC73.2, AC73.3, AC73.8, AC73.9 | `tests/test_9_cli.py` | RED `generate` on a dataset: three formats, equals `from_dataset`, same bytes, `--rows` exits 2, overwrite, a table named `method` | Job 3 |
| J4.T2 | sr | AC73.4-AC73.7, AC73.10 | `tests/test_9_cli.py` | RED single table with `--rows`, refused spec (exit 1, no file, no traceback), unreadable and non-JSON file, usage exits, path-traversal names, no stdin, imports | J4.T1 |
| J4.T3 | sr | AC73.1-AC73.10 | `rand_engine/cli.py` | the subparser, `is_dataset`, the writer call, exit codes; owner `tests/test_9_cli.py` | J4.T2 |
