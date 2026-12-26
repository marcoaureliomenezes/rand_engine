---
description: Batch write and writeStream for csv, json, parquet and SQLite, with accepted options, numFiles and append rules, CSV output details and writer classes.
---
# Writing files — `write` and `writeStream`

`DataGenerator.write` writes a batch once; `DataGenerator.writeStream` writes a microbatch per
trigger until a timeout. Both take `.format()`, `.mode()`, `.option()` / `.options()`.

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

<!-- derived-from: writers-and-streaming sha256:a1bf2326d735 -->

- `csv` and `parquet` are written by pyarrow; `json` by pandas (`orient="records"`, one record per line).
- Only the options below are accepted. Any other raises `RandEngineError` naming it and listing the
  accepted ones, before any file is deleted or written.

| Format | Options |
|---|---|
| `csv` | `sep` (delimiter, default `,`); `compression`: `gzip`, `bz2`, `xz`, `zip`; `index`: only `False` (Arrow writes no index) |
| `parquet` | `compression`: `snappy` (default), `gzip`, `zstd`, `brotli`, `lz4` |
| `json` | `force_ascii`, `compression` (`gzip`, `bz2`, `xz`, `zip`); `orient`: only `"records"` |
| `sqlite` | `table` (required, non-empty table name); `overwrite` or `append`; no file batching or file-format options |
| `write` (batch) | `numFiles` (default 1); `maxRowsPerBatch` (positive int; rows generated and written per batch; it replaces the [memory budget](#memory-budget-and-chunks)'s chunks) |
| `writeStream` | `timeout` in seconds (default 20) |

- A column holding mixed types (e.g. ints and strings in one object column) raises
  `RandEngineError` naming the column for `csv` and `parquet`.
- Parquet reads back equal to the frame in values, tz-aware columns included, and in dtype for every non-text column except `decimal`: a `decimal` column reads back as `Decimal` objects (dtype `object`) with the default read, and as `decimal128(p, scale)[pyarrow]` with `pd.read_parquet(..., dtype_backend="pyarrow")`. A generated text column reads back as `pd.StringDtype("pyarrow")` under the default read and as the frame's `pd.ArrowDtype(pa.string())` with `pd.read_parquet(..., dtype_backend="pyarrow")`.
- A `date`, `timestamp` or `decimal` column the library generates is written by `csv`, `json` and `sqlite` in one text form: `2024-01-02` for a date, `2024-01-02T03:04:05Z` for a timestamp (whole seconds, UTC), and `12.30` for a decimal with `scale` 2 (`17` at `scale` 0). A timestamp batch that holds a sub-second value gets six fraction digits for every row of that batch (`2024-01-02T03:04:05.000000Z`); a batch is one `maxRowsPerBatch` chunk or one budget chunk, or the whole file when neither cuts it. Any other type, a decimal of precision above 18 included, is written as it is. A null is an empty CSV field, JSON `null` and SQLite `NULL`. `parquet` keeps the native types.
- Three refusals, each a `RandEngineError` raised before anything is written or deleted:
  - a `mode` other than `"overwrite"` or `"append"` is refused by `mode()`, for batch and stream writers alike: `mode must be 'overwrite' or 'append', not 'replace'`;
  - a batch destination of the wrong shape: a `numFiles` folder onto a regular file gives `destination '<path>' is a file, not a folder`, and a single file onto a folder gives `destination '<path>' is a folder, not a file`;
  - a stream destination of the wrong shape: `start` onto a regular file gives `destination '<path>' is a file, not a folder`.

```python
from rand_engine.validators.exceptions import RandEngineError

try:
    gen.write.format("parquet").option("engine", "fastparquet").save("out/bad.parquet")
except RandEngineError as error:
    assert "engine" in str(error) and "numFiles" in str(error)
else:
    raise AssertionError("expected RandEngineError")
```

Spark: a text column with nulls holds `pd.NA`. To convert such a frame with `spark.createDataFrame`, enable `spark.sql.execution.arrow.pyspark.enabled` first. Without it, `spark.createDataFrame` raises `PySparkTypeError` (`[CANNOT_MERGE_TYPE]`).

## Memory budget and chunks

Above the [memory budget](1_DATA_GENERATOR.md#memory-budget) (`"1GB"` by default), `write`, `writeStream`
and `stream_dict` generate and write their output in chunks of near-equal size, in order, on one thread.
Below it nothing changes: the bytes equal those of `max_memory=None` (a 150,000-row CSV was byte-identical
in a probe). Above it, Parquet holds one row group per chunk: 200,000 rows at `"151MB"` gave 67 chunks and
67 row groups, and a `writeStream` part of the same rows had 67 too. `maxRowsPerBatch` wins: 200,000 rows
with `maxRowsPerBatch` 50,000 gave 4 row groups, and no budget cut them.

Chunking changes these values against `max_memory=None`:

- `zipf`, and `compose` with two or more random parts, can differ from `get_df` with the same seed:
  132,689 of 200,000 `zipf` rows differed in a probe at `"151MB"`.
- A `transformers()` function gets one chunk per call: 111 calls of 1,802 rows for 200,000 rows at `"151MB"`.
- A mixed-type column of integers and text saves as JSON above the budget.
- Each chunk is typed by its own values, so a column whose value type shows only in rare values can be refused.
  Probed at `"151MB"`: a `weighted_choice_map` `None` at a weight of 1 in 1,000 (about 5 per 5,077-row JSON chunk),
  and at 1 in 1,000,000, is refused with `column 'v' changes type between chunks; max_memory=None judges the whole column in one frame`,
  also in `stream_dict` on a later record; at 1 in 100 it saves.

Where chunking starts at the default 1 GB, `plan()` gives for these outputs (rows at which the output is first cut):

| Output | Ten-column mix (`pk`, integers, a normal float, boolean, text, dates, timestamps) | One `zipf` column | `compose` of two `uuid4` parts |
|---|---|---|---|
| Parquet | 2.57 M | 35.4 M | 3.68 M |
| CSV | 1.54 M | 21.3 M | 2.21 M |
| JSON lines | 0.51 M | 7.08 M | 0.74 M |
| SQLite | 0.55 M | 7.59 M | 0.79 M |
| one `stream_dict` microbatch | 0.64 M | 8.85 M | 0.92 M |

These rows come from one machine's constants (the 150 MB baseline and the per-format factors) and are not a
speed claim. `rand-engine benchmark --max-memory 1GB` measures this machine: it writes the customers spec as
2,000,000 rows of Parquet, 2,000,000 of CSV and 500,000 of JSON lines, and prints for each format its rows,
`chunk_rows`, rows per microsecond and the estimated peak in MB (on one run: Parquet 639 MB, CSV 966 MB, JSON 762 MB).

## Batch: `write`

<!-- derived-from: writers-and-streaming sha256:a1bf2326d735 -->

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
from rand_engine.validators.exceptions import RandEngineError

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

<!-- derived-from: writers-and-streaming sha256:a1bf2326d735 -->

`trigger(interval)` only configures the pause after each write and returns the stream writer.
`start(path)` writes one microbatch of `size` rows to `path/part-<uuid>.<ext>`, sleeps the
configured number of seconds and repeats until `timeout` seconds have passed. A relative `path`, a
bare name included, is a folder under the current directory. `mode("overwrite")`
(the default) first removes the `part-<uuid>.<ext>` and `part_<id>.<ext>` files already in the folder, the batch writer's parts included; other entries stay.
`start` blocks until the timeout.

```python
gen.writeStream.format("json").trigger(interval=0.1).option("timeout", 0.3).start("out/stream.json")
files = os.listdir("out/stream")
assert len(files) >= 2
```

## CSV written by pyarrow

<!-- derived-from: writers-and-streaming sha256:a1bf2326d735 -->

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
