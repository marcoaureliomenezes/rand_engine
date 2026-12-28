# Job 4 — memory budget, chunking, refusal, `plan`

Wave 1. FR92, and FR95's `wrapped_df_generator` rename. Rulings 43, 44, 46, 47, 48, 49; ADR 0009 (proposed). No thread, queue or process. Test tree (T1-T3), then source tree (T4-T7). Writer constructors gain only trailing optional arguments (`tests/test_5_empty_schema.py:356` builds one without them).

## Contract

`rand_engine/file_handlers/_memory.py`, new (imports only the standard library and `validators.exceptions`):

```python
# Measured on one machine (i5-1135G7, Python 3.12.3, NumPy 2.1.1, pandas 3.1.2, pyarrow 23.0.1), 2026-12: peak memory above the baseline per byte of frame.
BASELINE_BYTES = 150_000_000
FACTORS = {"get_df": 2, "parquet": 3, "csv": 5, "json": 15, "sqlite": 14, "stream_dict": 12}
MIN_CHUNK, MAX_CHUNK = 1_000, 1_000_000
SAMPLE_ROWS = 100
SMALL_ROWS = 100_000  # at or below: no sample, one frame, no refusal

def parse_max_memory(value: int | str | None) -> int | None
def chunk_rows(rows: int, row_bytes: Callable[[], float], sink: str, max_memory: int | None) -> int
def estimate_bytes(rows: int, row_bytes: float, sink: str) -> int   # BASELINE_BYTES + int(rows * row_bytes * FACTORS[sink])
```

- `parse_max_memory`: `None` stays; an int above 0 (not a bool) stays; a str fully matching `(\d+)(KB|MB|GB)` (10**3, 10**6, 10**9) gives `number * unit` above 0; else (`"1.5GB"`, `"1 GiB"`, `-1` included) `RandEngineError(f"max_memory must be None, a positive number of bytes or a text like '512MB' or '2GB', got {value!r}", fix="pass max_memory as bytes, '<n>KB', '<n>MB', '<n>GB' or None")`.
- `chunk_rows`: `rows` if `max_memory is None or rows <= SMALL_ROWS` (`row_bytes` not called); `fit = int((max_memory - BASELINE_BYTES) // (row_bytes() * FACTORS[sink]))`; `rows` if `rows <= fit`; else `min(max(fit, MIN_CHUNK), MAX_CHUNK)`.

`DataGenerator`:

- `__init__(self, random_spec, seed: int = None, max_memory: int | str | None = "1GB")`; `from_dataset(cls, dataset, table, seed=None, max_memory="1GB")`; `_setup` stores `parse_max_memory(max_memory)`.
- `_file_seam()` returns `(schema_def, batch, row_bytes)`; `row_bytes()` generates `SAMPLE_ROWS` rows from the already evaluated spec (`generate_first_level` with `key_seed=self._key_seed`, then `apply_embedded_transformers`, then `apply_modifiers`) on private streams `lambda key: [np.random.default_rng(0) for _ in range(4)]` and returns `frame.memory_usage(deep=True, index=False).sum() / SAMPLE_ROWS`. No global transformer, no second spec evaluation, no touch of `self._column_streams`. `evals/_check.py` passes the tuple through; unchanged.
- `get_df`: one `_file_seam()`; if `max_memory` is set, `size > SMALL_ROWS` and `need = estimate_bytes(size, row_bytes(), "get_df") > max_memory`, raise `RandEngineError(f"get_df of {size:,} rows needs about {T(need)}, above max_memory {T(max_memory)}; {fix}", fix=fix)` with `fix = "lower size(), pass a larger max_memory or None, or use write.save(), which generates in chunks"`, so `str(error)` carries the advice (ruling 49, C4), and `T(b)` = `f"{b / 1e9:.1f} GB"` when `b >= 1e9` else `f"{round(b / 1e6)} MB"`. Else `batch(size, 0)`.
- `plan(self, format: str = "parquet", max_memory: int | str | None = ...) -> dict` (`...` means the generator's): `{"rows", "row_bytes", "chunk_rows", "chunks", "peak_bytes"}`. `format` in `FACTORS`, else `RandEngineError(f"plan format must be one of get_df, parquet, csv, json, sqlite, stream_dict, got {format!r}")`. `row_bytes` always sampled; `chunk_rows` = `rows` for `get_df`, else `chunk_rows(...)`; `chunks = ceil(rows / chunk_rows)`, 0 for 0 rows; `peak_bytes = estimate_bytes(chunk_rows, row_bytes, format)`. No speed figure. Full numpy docstring (Parameters, Returns, Raises, Examples): `tests/test_docs.py` checks every public member.
- `stream_dict`: per microbatch one `_file_seam()`, `step = max(chunk_rows(size, row_bytes, "stream_dict", max), 1)`, one `batch(n, offset + start)` per `start in range(0, size, step)`; records as today, then `offset += size`. The per-record sleep stays (Job 5 changes it).
- `wrapped_df_generator` is renamed `_batch_def`, same body.

Writers:

- `FileWriter.__init__(self, size_def, microbatch_def, file_def=None, max_memory=None)` holds both; the default `file_def` (moved from `FileBatchWriter`) returns `(lambda exact=False: None, lambda size, offset: microbatch_def(size, offset)(), None)`. `DataGenerator.write` and `.writeStream` pass `self._file_seam` and `self._max_memory`.
- Batch (`_stage_files`): per file, `limit = batch_limit`; when it is `None`, `file_size > 0` and `chunk_rows(file_size, row_bytes, self.write_format, self.max_memory) < file_size`, `limit` is that chunk. `limit` replaces `batch_limit` below (expected schema, the loop, the indeterminate-schema error). An explicit `maxRowsPerBatch` wins. A file that fits keeps today's path and bytes.
- SQLite (`_save_sqlite`): `step = chunk_rows(total, row_bytes, "sqlite", self.max_memory)`; frames of `step` rows (one frame of 0 rows when `total` is 0), each through `_sqlite_frame(_native_as_text(...))`, inside the one existing transaction. The first creates or checks the table as today; each later one must pass `_sqlite_schema_matches(self._sqlite_existing_schema(database, table), columns, types)`, else `RandEngineError("sqlite batches differ in schema")`. Overwrite and append stay atomic.
- Stream (`start`): each pass calls `file_def()` once and writes its file through `FileHandler.open_session`, in batches of `chunk_rows(size, row_bytes, self.write_format, self.max_memory)` rows (one batch of 0 rows when `size` is 0); `catalog_def` is passed to `session.write` only when the pass has more than one batch; a pass that raises unlinks its file. Option validation still happens before the overwrite deletes anything.

## Test literals

Spec `{"x": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}` (8.0 bytes per row), `seed=1`, `size(200_000)`, `max_memory="151MB"`: parquet row groups `[41666, 41666, 41666, 41666, 33336]`; csv batches of 25000, json 8333, sqlite 8928, stream_dict 10416; `str(error)` of `get_df` is exactly `get_df of 200,000 rows needs about 153 MB, above max_memory 151 MB; lower size(), pass a larger max_memory or None, or use write.save(), which generates in chunks` and `error.fix` is the text after the semicolon (J4.T1 asserts both, by equality, in `tests/test_5_memory_budget.py`); `size(10_000_000)` at `"200MB"` raises with a `tracemalloc` peak below 10 MiB, `size(1_000_000)` returns, `None` returns 10_000_000 rows (AC92.5); `plan()` is `{"rows": 200000, "row_bytes": 8.0, "chunk_rows": 41666, "chunks": 5, "peak_bytes": 150999984}`; `plan("get_df")` is `{"rows": 200000, "row_bytes": 8.0, "chunk_rows": 200000, "chunks": 1, "peak_bytes": 153200000}`. Batch sizes are observed with a recording `.transformers()` (it sees each chunk; the sample never calls it).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | sr | AC92.1-AC92.3, AC92.5, AC92.6, AC92.11 | `tests/test_5_memory_budget.py` | RED, `test(J4.T1)`: `parse_max_memory` accepts `None`, `10**9`, `"1GB"`, `"512MB"`, refuses `0`, `-1`, `True`, `"1 GiB"`, `"1.5GB"`, `"abc"`, on both constructors too; `chunk_rows` bounds (at 100000 rows `row_bytes` is not called; floor 1000; cap 1000000; `None`); `get_df` refusal: `str(error)` and `error.fix` equal the two literals above; `get_df` under budget equals `None`'s; under the budget CSV, JSON lines and Parquet bytes equal `None`'s; `plan` literals and the unknown format; `plan` calls no transformer and a following `get_df` equals a fresh generator's. | — |
| J4.T2 | sr | AC92.3, AC92.4, AC92.7-AC92.9 | `tests/test_5_memory_budget.py` | RED, `test(J4.T2)`: parquet, csv, json, sqlite, `writeStream` (parquet, one short pass) and `stream_dict`: batch sizes from the literals; a 200_000-row spec of every chunk-invariant catalog method (not `zipf`, `compose`) read back equals `get_df` with `max_memory=None` in values, nulls and anomalies, CSV and JSON lines byte-identical, one Parquet row group per chunk (200_000 rows, not AC92.3's 5,000: at or under 100000 nothing chunks); a chunked SQLite failure in a later chunk leaves the existing table; above the budget an `apply` giving `None` in one chunk and text in another raises schema drift and saves with `None`; `maxRowsPerBatch=150_000` gives `[150000, 50000]`; at the default budget 200_000 rows of the same methods equal `None`'s (AC92.4); `None` gives one row group; `numFiles=2` of 400_000 rows chunks each 200_000-row file (a file at or under 100000 rows is never chunked); a failed stream pass leaves no file. | J4.T1 |
| J4.T3 | jr | AC92.11 | `tests/test_2_data_generator.py`, `tests/test_8_consistency.py`, `tests/integrations/test_public_api.py` | RED, `test(J4.T3)`: `:890` expects `["dataset", "table", "seed", "max_memory"]`; `tests/test_8_consistency.py:242` calls `_batch_def` (same arguments, same asserts); body names rulings 43 and 47. Green when written (AC92.11): `SparkGenerator` takes no `max_memory` parameter and `write.option("max_memory", 1)` is refused at `save` as not documented. | J4.T2 |
| J4.T4 | sr | AC92.1, AC92.2 | `rand_engine/file_handlers/_memory.py` | The module above. | J4.T3 |
| J4.T5 | sr | AC92.3, AC92.4, AC92.7 | `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py` | Base constructor, batch and SQLite chunking; the docstring of `save` states the budget. | J4.T4 |
| J4.T6 | sr | AC92.8 | `rand_engine/file_handlers/_writer_stream.py` | Stream pass chunking. | J4.T5 |
| J4.T7 | sr | AC92.5, AC92.6, AC92.9-AC92.11 | `rand_engine/main/data_generator.py` | The `DataGenerator` contract above; class and `from_dataset` docstrings document `max_memory`. The `writeStream` docstring (:429-449) calls `.trigger(0.1)` positionally and names no parameter, so Job 7 renames without touching this file. Hand-back: the time of one `int32` `get_df` of 1000000 rows before and after; and AC92.10, a scratch probe (not a test), one child process per budget, peak from `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss`, `mixed10` (STUDY §1, `scripts/study.py` `SPECS`), 10^7 rows, Parquet: at most 1.1 GB at `"1GB"`, at most 282 MB at `"256MB"`. | J4.T6 |

Between T5 and T7 the tree is red; the job's gate judges its head.
