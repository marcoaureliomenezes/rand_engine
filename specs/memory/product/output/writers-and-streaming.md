---
slug: writers-and-streaming
title: Writers and streaming
tldr: "DataGenerator writes CSV, JSON lines, Parquet or an output-only SQLite table through a Spark-style builder; file streams support the three file formats."
summary: "The batch writer distributes file output across numFiles with optional row batching, or atomically persists one generated frame to a selected SQLite table; the modes are overwrite and append only, and a folder overwrite removes only the part files the writers own. CSV and Parquet use PyArrow, JSON uses pandas, SQLite uses the standard library, every format accepts only documented options, and the text formats write date, timestamp and decimal columns in one text form."
tags: [writers, streaming, files, csv, json, parquet, sqlite]
sources:
  - rand_engine/file_handlers/**
---

## Scope

- Built-in sinks are local or mounted CSV, JSON-lines and Parquet files plus an output-only SQLite batch table. Callers forward DataFrames or records to every other sink ([[data-generator]]).
- Both writers expose `format`, `mode`, `option` and `options`; an unsupported or malformed option raises `RandEngineError` before any output is touched. `mode` accepts exactly `"overwrite"` (the default) and `"append"`, on every format and on `start`; any other value raises `RandEngineError` in `mode()` itself.
- A destination of the wrong shape — `numFiles` onto a regular file, a single-file save onto a folder, `start` onto a regular file — raises `RandEngineError` before anything is written; an operating-system failure (permission, disk) stays `OSError`.
- An unsupported write format raises `RandEngineError: unsupported write format '<format>'` on `save` and on `start`, before anything is written.

## Batch writer

- `generator.write.format(f).mode(m).option(k, v).save(path)` uses the generator's configured size as the total row count; both writers resolve it through the generator's one size decider, so an unset or invalid size raises `RandEngineError` before any output ([[data-generator]]).
- `numFiles` splits that total as evenly as possible across parts; offsets follow the cumulative part sizes, so keys do not repeat between files. A part that receives zero rows is written as an empty file with the schema of the other parts, else of the method catalog.
- A single file uses the requested path. Multiple files use a folder of `part_<8 hex>-<4 hex>-<4 hex>.<ext>` files.
- `maxRowsPerBatch` (absent or `None` disables it; otherwise a positive integer) generates each final file in contiguous row batches of at most that many rows, so no generated frame exceeds it. Global transformers run once per row batch, and keys keep their row-index semantics across batches. Each column continues its own seeded streams across batches, so for the chunk-invariant methods the files read back equal `get_df` with the same seed; `zipf` and the four correlated methods carry no such promise ([[data-generator]]).
- The spec is evaluated once per final file, and a callable spec's value is validated at each evaluation; one schema holds across a final file's batches, and a batch whose columns or types differ raises `RandEngineError` before the destination changes. Typed nulls take the type of the file's schema, else of the method catalog.
- Output is staged beside the destination and moved in only after every file closes, so a failure in a transformer, modifier, schema check or option leaves any existing output intact. A single-file overwrite replaces the file atomically.
- `mode("append")` adds rows: a single file is rebuilt from its existing content plus the new rows, and a multi-file save adds only new part files beside the existing ones, which are never copied or rewritten.
- A writer owns, per shape: a single file, its path; in a folder, the regular files named `part[_-]<uuid>.<ext>` with the current extension, one matcher for both writers' names, so a batch overwrite removes the stream writer's parts of that extension and a stream overwrite the batch writer's; in SQLite, the table named by `table`.
- A `numFiles` overwrite moves the new parts into the folder, then removes the parts it owned before; a foreign file, a subfolder, a link, a name with a prefix or a suffix and a part of another extension stay. A failure raised while a part moves in removes the parts already moved and is raised, leaving an existing folder as it was and a folder that did not exist as an empty one. Not atomic: a process killed between the move and the removal, or a failure during the removal, leaves old parts beside the new ones.
- A symlinked destination folder is written into, never replaced, while its target is on the filesystem of the staging folder beside the link; on another filesystem the first move raises `OSError` and the target keeps what it held.
- `format("sqlite").option("table", name).mode("overwrite" | "append").save(path)` writes the configured size in one generated frame. `table` is the only option and must be a non-empty NUL-free string; generated labels must be unique NUL-free strings, integers must fit signed 64 bits and unsupported values fail before publication.
- SQLite identifiers are quoted and every value is parameter-bound. Homogeneous scalar columns declare their SQLite type; mixed or all-null columns have no affinity so bound storage classes are preserved. Booleans and integers use INTEGER, floats REAL, strings and ISO dates/datetimes TEXT, bytes BLOB and missing values NULL.
- Overwrite copies an existing database to an adjacent staging file, replaces only the selected table, retains unrelated tables and atomically replaces the destination after commit. Append creates a missing database/table or checks the existing ordered schema, then inserts in one transaction; a mismatch or database failure rolls back. A database failure in either mode, an existing destination that is not a SQLite database or is a directory included, raises `RandEngineError: sqlite write failed: <reason>` and leaves the destination as it was.

## Stream writer

- `generator.writeStream.trigger(frequency).option("timeout", seconds).start(path)` writes repeated `size`-row microbatches, sleeping `frequency` seconds (a float, default 1) after each write, to `part-<uuid4>.<ext>` files; overwrite mode first removes the part files the writers own (the batch writer's included), every other entry staying, and `maxRowsPerBatch` is not an accepted stream option.
- A relative target, a bare name included, is a directory under the current directory; on Windows a drive-relative target such as `C:out` is under that drive's current directory.
- Each microbatch advances the row offset; `start` blocks until the timeout (default 20 seconds) expires.
- SQLite is batch-only: `writeStream.format("sqlite").start(...)` raises before touching its path.

## Formats

- CSV and Parquet convert the DataFrame to an Arrow table; mixed-type object columns fail with the column named. Parquet defaults to Snappy.
- Parquet keeps `date32`, `timestamp[us, UTC]` and `decimal128`. It reads back equal to the frame in values, timezone-aware ones included, and in dtype for every non-text column but `decimal`, which the default `pd.read_parquet` reads as `Decimal` objects and `dtype_backend="pyarrow"` as `decimal128`. A generated text column keeps its values and the String logical type; it reads back as `pd.StringDtype("pyarrow")` under the default `pd.read_parquet` and as the frame's `string[pyarrow]` with `dtype_backend="pyarrow"`.
- CSV accepts `sep`, `compression` (gzip, bz2, xz, zip) and `index=False`; one header per file, an empty field for a null, a naive timestamp's fraction sized by its column's unit (`ns` nine digits, `us` six, `ms` three, `s` none), and timezone-aware columns rendered to pandas strings before Arrow writes them.
- JSON is pandas JSON-lines output (`orient` is `records` only) and accepts `force_ascii` and `compression`; every record is one line, so `indent` is refused like any undocumented option; a null is `null`.
- Parquet accepts `compression` only and writes a typed null that keeps the column's logical type.
- CSV, JSON lines, SQLite (TEXT) and `stream_dict` records write the native columns in one text form, rendered with no time-zone database and decided by the column type alone: `date32` as `YYYY-MM-DD`; `timestamp[us, UTC]` as `YYYY-MM-DDTHH:MM:SSZ`, every row of a batch that holds a sub-second value with six fraction digits (`YYYY-MM-DDTHH:MM:SS.ffffffZ`), so one file can mix both forms across batches; `decimal128` of precision at most 18 and scale not negative as its exact text with `scale` digits (`12.30`). Any other type, a wider decimal or a negative scale included, is written as pandas and Arrow give it; a null is an empty CSV field, JSON `null`, SQLite `NULL`, a record's `None`.
