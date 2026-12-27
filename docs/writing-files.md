---
description: Batch write and writeStream for csv, json, parquet and SQLite, with accepted options, numFiles and append rules, CSV output details and writer classes.
---
# Writing files — `write` and `writeStream`

`DataGenerator.write` writes a batch once; `DataGenerator.writeStream` writes a microbatch per
trigger until a timeout. Both take `.format()`, `.mode()`, `.option()` / `.options()`.
The examples on this page build on each other: run them in order.

```python
import os
from rand_engine import DataGenerator

spec = {
    "id": {"method": "pk", "start": 1},
    "name": {"method": "choice", "values": ["ana", "bia"]},
    "active": {"method": "boolean"},
}
gen = DataGenerator(spec, seed=1).size(1_000)

gen.write.format("parquet").save("out/clients.parquet")
gen.write.format("csv").option("compression", "gzip").save("out/clients.csv")
gen.write.format("json").options(numFiles=4).mode("overwrite").save("out/clients_json")

assert os.path.exists("out/clients.parquet") and os.path.exists("out/clients.csv.gz")
assert len(os.listdir("out/clients_json")) == 4
```

## Writer contract

- `csv` and `parquet` are written by pyarrow; `json` by pandas (`orient="records"`, one record per line).
- Only the options below are accepted. Any other raises `RandEngineError` naming it and listing the
  accepted ones, before any file is deleted or written.
- An option with a value of the wrong type, such as `force_ascii="no"`, raises `RandEngineError` too.
- A path is a non-empty text, or an `os.PathLike` such as `pathlib.Path`, with no NUL character. A
  `save` of one file needs a file name: `"."` and `"out/"` are refused.

| Format | Options |
|---|---|
| `csv` | `sep` (delimiter, default `,`); `compression`: `gzip`, `bz2`, `xz`, `zip`; `index`: only `False` (Arrow writes no index) |
| `parquet` | `compression`: `snappy` (default), `gzip`, `zstd`, `brotli`, `lz4`, in any case |
| `json` | `force_ascii`, `compression` (`gzip`, `bz2`, `xz`, `zip`); `orient`: only `"records"` |
| `sqlite` | `table` (required, non-empty table name); `overwrite` or `append`; no file batching or file-format options |
| `write` (batch) | `numFiles` (default 1); `maxRowsPerBatch` (positive int; rows generated and written per batch; it replaces the [memory budget](#memory-budget-and-chunks)'s chunks) |
| `writeStream` | `timeout` in seconds (default 20) |

- A column holding mixed types (e.g. ints and strings in one object column) raises
  `RandEngineError` naming the column for `csv` and `parquet`.
- A column of dicts works with `get_df`, `json` and `parquet`. `csv` and `sqlite` refuse it.
- Parquet reads back equal to the frame in values, tz-aware columns included, and in dtype for every non-text column except `decimal`: a `decimal` column reads back as `Decimal` objects (dtype `object`) with the default read, and as `decimal128(p, scale)[pyarrow]` with `pd.read_parquet(..., dtype_backend="pyarrow")`. A generated text column reads back as `pd.StringDtype("pyarrow")` under the default read and as the frame's `pd.ArrowDtype(pa.string())` with `pd.read_parquet(..., dtype_backend="pyarrow")`.
- A `date`, `timestamp` or `decimal` column the library generates is written as text:

| Type | Text in CSV, JSON and SQLite |
| --- | --- |
| `date` | `2024-01-02` |
| `timestamp` | `2024-01-02T03:04:05Z`, whole seconds in UTC |
| `decimal` with `scale` 2 | `12.30`; at `scale` 0, `17` |
| a null | empty CSV field, JSON `null`, SQLite `NULL` |

- If a timestamp batch holds a fraction of a second, every row of that batch gets six fraction digits
  (`2024-01-02T03:04:05.000000Z`). A batch is one `maxRowsPerBatch` chunk, one budget chunk, or the whole file.
- Other types are written as they are. The `decimal` method refuses a precision above 18, so such a column
  only comes from a `transformers()` function: `csv` and `json` write it, and `sqlite` refuses it.
  `parquet` keeps the native types.
- Three refusals, each a `RandEngineError` raised before anything is written or deleted:
  - a `mode` other than `"overwrite"` or `"append"` is refused by `mode()`, for batch and stream writers alike: `mode must be 'overwrite' or 'append', not 'replace'`;
  - a batch destination of the wrong shape: a `numFiles` folder onto a regular file gives `destination '<path>' is a file, not a folder`, and a single file onto a folder gives `destination '<path>' is a folder, not a file`;
  - a stream destination of the wrong shape: `start` onto a regular file gives `destination '<path>' is a file, not a folder`.

```python
from rand_engine import RandEngineError

try:
    gen.write.format("parquet").option("engine", "fastparquet").save("out/bad.parquet")
except RandEngineError as error:
    assert "engine" in str(error) and "numFiles" in str(error)
else:
    raise AssertionError("expected RandEngineError")
```

Spark: a text column with nulls holds `pd.NA`. To convert such a frame with `spark.createDataFrame`, enable `spark.sql.execution.arrow.pyspark.enabled` first. Without it, `spark.createDataFrame` raises `PySparkTypeError` (`[CANNOT_MERGE_TYPE]`).

## Memory budget and chunks

Above the [memory budget](data-generator.md#memory-budget) (`"1GB"` by default), `write`, `writeStream`
and `stream_dict` generate the output in chunks of near-equal size, in order. Below it, chunking changes nothing. `maxRowsPerBatch`, when set, decides the batch instead.
`max_memory=None` turns chunking off, and `plan()` shows the split before you run.

Above the budget, these can differ from `max_memory=None`:

- Parquet holds one row group per chunk.
- `zipf`, and `compose` with two or more random parts, can give other values than `get_df` with the same seed.
- A `transformers()` function gets one chunk per call.
- A column made by `apply` or `transformers()` takes its type chunk by chunk. If it holds nulls or datetimes, it
  can be written, or yielded by `stream_dict`, with other text than with `max_memory=None`, or be refused with
  `RandEngineError`. Pass `max_memory=None` to avoid both.
- A library `timestamp` column does this too when a transformer adds a fraction of a second: it takes its
  chunk's text form, as the [writer contract](#writer-contract) says.

Each chunk is typed by its own values, so a column whose second type is very rare (fewer than about ten
values per chunk) can be refused with `RandEngineError`; `max_memory=None` judges the whole column.
`stream_dict` may have yielded records of earlier chunks by then.

At 1 GB, chunking (for `get_df`, the refusal) starts at about these row counts. It depends on the row,
so check yours with `plan()`.

| Output | Ten mixed columns (keys, numbers, text, dates) | One `zipf` column | `compose` of two `uuid4` |
|---|---|---|---|
| `get_df` | 3.9 M | 53 M | 5.5 M |
| Parquet | 2.6 M | 35 M | 3.7 M |
| CSV | 1.5 M | 21 M | 2.2 M |
| JSON lines | 0.5 M | 7 M | 0.7 M |
| SQLite | 0.55 M | 7.6 M | 0.8 M |
| one `stream_dict` microbatch | 0.65 M | 9 M | 0.9 M |

`rand-engine benchmark --max-memory 1GB` times Parquet, CSV and JSON lines writes of a sample customer
table on your machine and prints each format's chunk rows and estimated peak.

## Batch: `write`

- `save(path)` with `numFiles` 1 writes one file at `path`, the format and compression extension
  added when missing (`out/clients.csv` + `gzip` → `out/clients.csv.gz`; parquet never gets one).
- With `numFiles` > 1, `path` (extensions stripped) is a folder of `part_<id>.<ext>` files sharing
  the `size` rows. The batch writer stages every new file beside the destination, then moves the
  parts in.
- `mode("overwrite")` (the default) removes the regular files the folder owned before, after the new
  parts are in: the `part_<8 hex>-<4 hex>-<4 hex>.<ext>` and `part-<uuid>.<ext>` files of the same extension, whichever writer wrote them. A foreign file,
  a subfolder, a link and a part of another extension stay. A symlinked folder is written into only while its target is on the same filesystem as the staging folder beside the link; on another filesystem the first move raises `OSError` and the target keeps what it held.
- `mode("append")` adds the new parts and removes nothing.
- A single-file overwrite replaces the file in one step.
- A part that fails to move in removes the parts already moved, then raises, so the folder holds what
  it held before; a destination that did not exist is left as an empty folder. Two cases are not atomic: a process killed
  while the parts are moved in, or before the old ones are removed, leaves old and new parts side by
  side, and can leave a hidden `.<name>.<random>.staging` folder beside the destination; a failure
  raised while the old parts are removed leaves them beside the new ones.
- A final file has one schema: with `maxRowsPerBatch` every batch of a file must produce the same
  schema, and `mode("append")` to a single file must match the existing one.
- Keys continue across the files: `pk` values never repeat between parts.

```python
import pandas as pd

gen.write.format("csv").options(numFiles=3, sep=";").save("out/parts.csv")
parts = [pd.read_csv(f"out/parts/{f}", sep=";") for f in sorted(os.listdir("out/parts"))]
ids = pd.concat(parts)["id"]
assert len(ids) == 1_000 and ids.is_unique

spec_log = {"level": {"method": "choice", "values": ["info", "warn"]}}
log = DataGenerator(spec_log, seed=2).size(1_000)
log.write.format("csv").options(numFiles=2, maxRowsPerBatch=100).save("out/log.csv")
log.write.format("csv").options(numFiles=2).mode("append").save("out/log.csv")
logs = os.listdir("out/log")
assert len(logs) == 4
assert sum(len(pd.read_csv(f"out/log/{f}")) for f in logs) == 2_000
```

### SQLite table sink

SQLite is a batch-only output sink: use `write.format("sqlite").option("table", name)` and one
of `overwrite` or `append`. Identifiers are quoted and row values are bound. An overwrite stages
the selected table replacement while preserving unrelated tables; append is transactional. SQLite
stores bools and signed 64-bit integers as INTEGER, floats as REAL, strings and ISO dates as TEXT,
bytes as BLOB, and nulls as NULL. Mixed and all-null columns have no declared affinity. It does
not create a primary-key constraint from a RandSpec key, resume files, or accept `numFiles`,
`maxRowsPerBatch`, or other file options.

```python
import sqlite3
from rand_engine import RandEngineError

sqlite_path = "out/clients.sqlite"
sqlite_table = 'client "events"'
gen.write.format("sqlite").option("table", sqlite_table).mode("overwrite").save(sqlite_path)
gen.write.format("sqlite").option("table", sqlite_table).mode("append").save(sqlite_path)
with sqlite3.connect(sqlite_path) as database:
    quoted = sqlite_table.replace('"', '""')
    assert database.execute(f'SELECT COUNT(*) FROM "{quoted}"').fetchone()[0] == 2_000

try:
    gen.writeStream.format("sqlite").option("table", "events").start("out/events.sqlite")
except RandEngineError:
    pass
else:
    raise AssertionError("SQLite is batch-only")
```

## Stream: `writeStream`

`trigger(interval)` only configures the pause after each write and returns the stream writer.
`start(path)` writes one microbatch of `size` rows to `path/part-<uuid>.<ext>`, sleeps the
configured number of seconds and repeats until `timeout` seconds have passed. A relative `path`, a
bare name included, is a folder under the current directory.

`mode("overwrite")` (the default) replaces the `part-<uuid>.<ext>` and `part_<id>.<ext>` files already in the
folder, the batch writer's parts included; other entries stay. The old parts are removed only after the first new
part is written, so a first write that fails leaves them in place. That first write needs disk room for both,
and a reader can briefly see both.

`start` blocks until the timeout.

```python
gen.writeStream.format("json").trigger(interval=0.1).option("timeout", 0.3).start("out/stream.json")
files = os.listdir("out/stream")
assert len(files) >= 2
```

## CSV written by pyarrow

CSV output differs from `pandas.DataFrame.to_csv`:

- booleans are written `true` / `false`;
- integral floats are written `1`, so they read back as int;
- the header and every string value are quoted;
- a naive timestamp's fraction follows its column's unit: `ns` `.000000000`, `us` six digits,
  `ms` three, `s` none;
- an all-midnight naive datetime column is written with its full time
  (`2020-01-01 00:00:00.000000000`), not a bare date;
- a tz-aware column is written in its pandas string form, quoted
  (`2024-01-01 00:00:00+00:00`, `…-03:00`);
- a missing timestamp (NaT) in a multi-column frame is an empty field, never `NaT`;
- in a one-column frame a null is written as a blank line, which `pd.read_csv` skips by default,
  so that row is lost on read-back;
- line endings are always LF, on every OS.
- a `date`, `timestamp` or `decimal` column the library generates is written in the text form of the
  writer contract above, not in the pandas forms of the bullets.

```python
gen.write.format("csv").save("out/check.csv")
with open("out/check.csv", newline="") as file:
    header, first = file.read().split("\n")[:2]
assert header == '"id","name","active"'
assert first.split(",")[2] in ("true", "false")
```

## Returned writer reference

`DataGenerator.write` returns a `FileBatchWriter`; `DataGenerator.writeStream`
returns a `FileStreamWriter`. These are returned objects, not top-level
`rand_engine` exports. Both inherit the format, mode and option chain from
`FileWriter`; `save` completes a batch write, `trigger` configures a stream writer
and returns it, and `start` performs blocking stream writes until the timeout.

::: rand_engine.file_handlers.writer.FileWriter
    options:
      inherited_members: true

::: rand_engine.file_handlers._writer_batch.FileBatchWriter
    options:
      inherited_members: true

::: rand_engine.file_handlers._writer_stream.FileStreamWriter
    options:
      inherited_members: true
