# Job 7 — the red runs on Windows and macOS

Wave 5. One agent, `wt-main`.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J7.T1 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py` | a refused Parquet schema leaves no open file, on every system | Job 5 |
| J7.T2 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `tests/integrations/test_public_api.py` | the stream tests make one pass whatever the clock step | J7.T1 |
| J7.T3 | sr | AC108.1 | `tests/test_1_spec_validator.py`, `rand_engine/validators/**` | a huge `range` is judged without being expanded, on Python 3.11 to 3.14 | Job 2 |
| J7.T4 | sr | AC112.2 | `docs/compatibility.md`, `CHANGELOG.md`, `skills/rand-engine/SKILL.md`, `rand_engine/validators/exceptions.py` | the texts Job 6's review left: covered methods, public imports, the `get-started` line | Job 6 |
