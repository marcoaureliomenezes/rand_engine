# Job 8 — the finding batch of the file edge

Wave 6. The three findings of Job 7's second review. One agent, `wt-main`.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J8.T1 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py` | a path through a link and `..` saves and appends; a refusal at creation, or of a source that is not Parquet, leaves no open file | Job 7 |
