# Job 5 — the findings of Job 1's review, and a data loss

Wave 2; waited on Job 1. FR106 (D10, D11; intake 505, 509, 511). Added after approval; merged before the dispatch, since it touches measured code. Reviewed APPROVED three times, the last at `7294aae`. The tasks are the commits that landed; the resolve records of Job 1's four bugs land here too.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J5.T1 | sr | AC106.1 | `evals/_check.py`, `tests/integrations/test_eval_check.py`, `specs/bugs/BUGS.jsonl` | bug `eval-recorder-crashes-on-pypi-release`: Job 1's fix, merged with no record, was reverted (`6b3e69b`) and landed again behind its test (`8f5d118`, `3973064`, `d422346`, `26613eb`) | — |
| J5.T2 | sr | AC106.2 | `rand_engine/file_handlers/file_handler.py`, `rand_engine/validators/dataset.py`, `tests/test_5_files_write_batch.py`, `tests/test_1_dataset.py`, `specs/bugs/BUGS.jsonl` | bug `wrong-type-format-compression-table-raises-raw-typeerror` (`f515ff6`, `6495cce`, `01eb40d`, `b567568`) | — |
| J5.T6 | sr | AC106.3 | `rand_engine/file_handlers/_writer_stream.py`, `tests/test_5_files_write_stream.py`, `specs/bugs/BUGS.jsonl` | bug `stream-parquet-bz2-deletes-parts-then-raises` (`97109b0`, `3a08480`, `4253d01`, `f34845e`) | J5.T2 |
| J5.T7 | sr | AC106.4 | `rand_engine/file_handlers/file_handler.py`, `tests/test_5_files_write_batch.py`, `specs/bugs/BUGS.jsonl` | bug `parquet-compression-outside-the-page-raises-raw-error` (`2be9cb2`, `4298249`, `53705d3`, `fd8398f`) | J5.T6 |
| J5.T8 | sr | AC106.3 | `rand_engine/file_handlers/_writer_stream.py`, `tests/test_5_files_write_stream.py` | an earlier part already gone does not stop the stream (`838ed4b`, `7294aae`) | J5.T6 |
