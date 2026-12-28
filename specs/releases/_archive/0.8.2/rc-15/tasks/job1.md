# Job 1 — every wrong call argument, the silent cases, the two hanging streams

Wave 1. FR107, FR108, D109.5 (the KB text), D111.2. One agent, `wt-main`. Commit order per change: RED tests (`test(…)`, test paths only), then source. `utils/stream_handler.py` is not touched. `bugs.py resolve` lands after the merge (main thread).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J1.T1 | sr | AC107.1, AC107.3, AC107.4 | `tests/integrations/test_public_api.py`, `tests/test_2_data_generator.py`, `tests/test_5_files_write_batch.py`, `tests/test_1_dataset.py` | RED `test(call-arguments-raise-raw-errors)`, `test(csv-dict-pool-raises-raw-arrow-error)`; asserts of rows 1, 2, 6 | — |
| J1.T2 | sr | AC108.1, AC108.2, AC108.3, AC108.4 | `tests/test_2_data_generator.py`, `tests/test_6_stream_objects.py` | RED, one `test(<bug id>)` commit for each of the four bugs | J1.T1 |
| J1.T3 | sr | AC107.1, AC107.2, AC107.3, AC108.1 | `rand_engine/validators/arguments.py`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/validators/dataset.py`, `rand_engine/cli.py`, `rand_engine/__init__.py`, `docs/reference.md` | one judge of arguments; the export; D109.5 KB | J1.T2 |
| J1.T4 | sr | AC107.1, AC107.4, AC107.5 | `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py` | one option table; path, interval, mkdir; dicts in CSV and SQLite | J1.T3 |
| J1.T5 | sr | AC108.2, AC108.3, AC108.4 | `rand_engine/main/data_generator.py` | D108.2, D108.3, D108.4 | J1.T3 |
| J1.T6 | sr | AC111.2 | `rand_engine/file_handlers/file_handler.py` | D111.2, only if the diff of this change is negative; else cancelled with the count | J1.T4 |

## Commits and bugs

`call-arguments-raise-raw-errors` is a REBUILD (SPEC, bug window): `refactor(bugs): call-arguments-raise-raw-errors — REBUILD call argument judging: …`. `csv-dict-pool-…` (REBUILD `_CsvFile.write`) and the three `stream-dict-…` (REBUILD `DataGenerator.stream_dict`) are `refactor(bugs): <ids> — REBUILD <unit>: …`; `transformers-iterator-…` is `fix(bugs): <id> — <cause>`. Lineage block per `dd-bug-resolution`. The export and the KB text are `feat(J1.T3)`: `refusal-texts-mislead` is resolved from Job 2's commit, not from here.

## Tests

- AC107.1: one parametrized test over (entry point, argument, wrong value): both `__init__` and `from_dataset` (`seed`, `table`), `size` (through `get_df`), `transformers`, `stream_dict` rates, `mode`, `format`, `option`, `options`, `trigger`, `save`, `start`, `plan`. Each: `RandEngineError`, `error.fix` set, `tmp_path` stays empty (run with `chdir(tmp_path)`). Spark: `seed`, `size`, `table` refuse before the session is touched, so pass `object()` for `spark` and `F`. A bad dataset or `random_spec` is the validator's (`errors[*].fix`), not this test's. An error from the user's own callable stays theirs.
- Rows of SPEC section 6: row 1, `__all__ == ["DataGenerator", "SparkGenerator", "RandSpecs", "SpecValidationError", "RandSpec", "RandEngineError"]` (that order) and `len` 6; row 2, `seed=1`. Row 6 (listed under Job 2; done here because Job 1 owns the file): the pool `[(1, 2)]` becomes `[np.array([1, 2])]`, which gives `cannot_generate` with no fix both before and after Job 2.
- AC108.3 is red only on pandas 2.2.0. Build `S/old`: `python3 -m venv S/old && S/old/bin/pip install numpy==1.26.4 pandas==2.2.0 pyarrow==19.0.0 faker==28.4.1 pytest`, run with `PYTHONPATH=<tree>`. Before the fix it never returns: run it under `timeout`.
- AC108.2 and every stream test: never `next()` on a size 0 stream without a `timeout` around the run while it is RED.

## Source

`validators/arguments.py` (`seed`, `path`, `transformers`, `size` = today's `resolve_size`, `interval`, the rate judge). Each raises `RandEngineError` with `fix`. No `try/except` around an entry point.
- Seed: `None` or `numbers.Integral`, not `bool`, `>= 0`. Call it in both `__init__`s and in `validators/dataset.py` `table_seed` (line 26, where `from_dataset`'s seed reaches NumPy). Today: `data_generator.py:114`, `spark_generator.py:112`.
- `size`: move `resolve_size`, its messages verbatim (asserted in four test files), add `fix`; `spark_generator.py` and `cli.py` import it from the new module; no re-export. The `unknown table` error of `dataset.py:87` gains a `fix`.
- `transformers`: a `list` or `tuple` of callables; `[]` is legal. Today `data_generator.py:270` stores anything.
- Path: a non-empty `str` or `pathlib.PurePath` without NUL; return `os.fspath(path)`. Call it first in `save` (before the SQLite branch) and in `start`. `save("")` writes `./.csv` today and in 0.8.1: it is refused now. Turn `OSError` into `RandEngineError` only around the four folder creations (`_writer_batch.py:70,:220,:406`, `os.makedirs` in `_writer_stream.py`); an `OSError` while writing stays as it is (tests assert it).
- `trigger`: a real number, not `bool`, finite, `>= 0`. `timeout`: the same but `inf` allowed; `0` stays legal.
- Rates: move the check of `data_generator.py:446-455`; convert to `float` only after the type test (a `float16` overflows); `10**400` raises `OverflowError` in `float()`: refuse it like the others. `stream_dict(np.float32(0.1), 0.1)` stays refused. The message keeps the values as passed.
- Option table in `file_handler._documented`: `{option: (accepts, text)}` for `timeout`, `force_ascii` (bool), `numFiles`, `maxRowsPerBatch` (`int` not `bool`, > 0; `None` legal for the second), `sep` (one character), `index` (only `False`), `orient` (only `"records"`), `compression`, `table`. Keep today's messages word for word (tests match them, the order of the accepted list included). Delete `_positive_integer`, the `sep` try, the `index` and `orient` ifs, the SQLite ifs. `pa.Codec.is_available` stays. Every refusal there, in `mode` and in `_session` gains a `fix`.
- `option(key, value)`: a key that is not `str` is refused in `writer.py` (a list key raises at the dict assignment today).
- D107.8: `pa_csv.write_csv` (`file_handler.py:256`) raises `ArrowInvalid` for dicts; wrap it as `_arrow_table` does. SQLite already raises `RandEngineError`: add the `fix`. Parquet and JSON unchanged.
- D108.2: in `stream_dict` only, on the first `next()`; `get_df` and `write` of size 0 are unchanged.
- D108.3: `records = df.to_dict("records") if df.shape[1] else [{} for _ in range(len(df))]`.
- D108.4: after `_native_as_text` and before `convert_dt_to_str`, on a shallow copy (that call may return the transformer's own frame): each column whose dtype is an Arrow list, large list or fixed-size list becomes an `object` Series of `to_pylist()`.
- D109.5: `data_generator.py:355`, below 1 MB print `<n> KB`; test in `test_2_data_generator.py`.
- The docstrings at `data_generator.py:79,:142` say "1000-row": write 10,000 (Job 3 changes the floor).
- D111.2: `_CsvFile` and `_JsonFile` repeat `schema`, `__enter__`, `__exit__`, `_open`, `_close_stream` (about 31 lines); `_ParquetFile` repeats the first three in shape. `write` and `close` stay per format.
- `docs/reference.md`: add ``Import as `from rand_engine import RandEngineError`.`` and `::: rand_engine.validators.exceptions.RandEngineError`; `test_docs.py` is red without it.

## Checks

`pytest tests/integrations/test_public_api.py tests/test_1_dataset.py tests/test_2_*.py tests/test_3_spark_generator.py tests/test_5_*.py tests/test_6_stream_objects.py tests/test_8_consistency.py tests/test_9_cli.py tests/test_docs.py`; the `ruff check --select D` part of `verify:`. AC107.2: run the AC107.1 test with the new judges removed and quote the red ids. AC107.5: `git grep -n "_positive_integer" -- rand_engine`.
