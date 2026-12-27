# Job 9 — refusals, schema and types after the second scoring

Wave 7, beside Job 10. One agent, `wt-main`.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J9.T1 | sr | AC109.1 | `rand_engine/validators/**`, `rand_engine/core/**`, `tests/test_1_*.py`, `tests/test_2_*.py` | an empty `date_format`, and two output names with the same text, are refused on both engines | Job 8 |
| J9.T2 | sr | AC109.1 | `rand_engine/validators/**`, `rand_engine/file_handlers/file_handler.py`, `tests/test_1_*.py`, `tests/test_5_files_write_batch.py` | six refusals whose fix, followed to the letter, gives a spec or a file that works | J9.T1 |
| J9.T3 | sr | AC109.1 | `scripts/catalog_artifacts.py`, `rand_engine/validators/**`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/methods.md`, `docs/errors.md`, `tests/test_1_*.py` | the schema refuses what it can express; the editor names the wrong key | J9.T2 |
