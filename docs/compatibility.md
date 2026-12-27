---
description: Supported Python, pandas, pyarrow, NumPy and Spark bounds, what SparkGenerator refuses, the 0.8 to 1.0 migration, and fixes for common errors.
---
# Compatibility, migration and recovery

## Choose an environment

`rand-engine` requires Python 3.11 or newer. Continuous integration tests Python 3.11 through
3.14; later Python releases may work, but are not part of that tested set. The supported
dependency bounds are pandas `>=2.2,<4`, pyarrow `>=19`, numpy `>=1.26`; Faker is uncapped.

```bash
pip install rand-engine
pip install "rand-engine[faker]"  # only for RandSpecs.faker_pool
```

The core install includes Python, NumPy and pandas generation. PySpark is deliberately a
caller-supplied dependency: use `SparkGenerator` only when your application already has a
Spark session and `pyspark.sql.functions`. Spark CI runs Spark 3.5 and 4.x: Spark 3.5 on
Python 3.11 and Spark 4.x on Python 3.12 through 3.14, on Linux, macOS and Windows. It uses
Java 17. The Windows Spark skip applies from Python 3.12: those Spark tests skip on Windows,
so use the pandas generator or a supported Spark/Python partition there instead.

## Pick the generator

Use `DataGenerator` for seeded pandas DataFrames, record streams and files. The same spec,
seed and size reproduce its NumPy-generated frame; generated values still depend on the
installed NumPy version, RandSpec and requested batch/row bounds. Use `SparkGenerator` for
ordinary columns in an existing Spark job. Its seed controls only `pk` and `fk` key columns;
ordinary Spark columns, `date`, `timestamp` and `decimal` included, remain unseeded.

`SparkGenerator` does not support every method or modifier. For example, `choice_map`, `weighted_choice_map`, `choice_levels`, and `compose` are refused, with a `SpecValidationError` that
points at `DataGenerator`. The [Spark method table](spark-generator.md#methods) lists each method, and that
page lists the other limits.

`digit_string` accepts an integer `length` from 1 through 18 in `DataGenerator`; invalid
lengths fail validation before generation. SQLite is one batch output table through
`write.format("sqlite")`; it is not a database lookup or a production database integration.
See [Writing files](writing-files.md#sqlite-table-sink) for its table, append and overwrite
semantics.

## Move from 0.7 to 0.8

Keep the supported imports:

```python
from rand_engine import DataGenerator, RandSpecs, SparkGenerator
```

Then run your existing RandSpecs through construction before a production job. Version 0.8
makes several invalid inputs fail earlier, including `digit_string` lengths outside 1..18. Use
the [errors guide](errors.md) to correct each problem the validators report, not one message at a time.

The unreleased changes refuse several specs that 0.8.1 accepted; the Unreleased [CHANGELOG](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CHANGELOG.md) entries name each refusal.

Read the [changelog](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CHANGELOG.md)
for the complete version history, including the 0.7 migration changes.

## Move from 0.8 to 1.0

Version 1.0 renames methods, parameters and column keys once, with no alias. A spec that
still uses an old name is refused with a `renamed` record whose `fix` gives the 1.0 spelling.

| 0.8 name | 1.0 name | Where it applies |
| --- | --- | --- |
| `integers` | `integer` | method |
| `int_zfilled` | `digit_string` | method |
| `floats` | `float` | method |
| `floats_normal` | `normal` | method |
| `booleans` | `boolean` | method |
| `distincts` | `choice` | method |
| `distincts_prop` | `weighted_choice` | method |
| `unix_timestamps` | `epoch_seconds` | method |
| `dates` | `date_text` | method |
| `distincts_map` | `choice_map` | method |
| `distincts_map_prop` | `weighted_choice_map` | method |
| `distincts_multi_map` | `choice_levels` | method |
| `complex_distincts` | `compose` | method |
| `true_prob` | `true_rate` | parameter of `boolean` |
| `lam` | `mean` | parameter of `poisson` |
| `a` | `exponent` | parameter of `zipf` |
| `distincts` | `values` | parameter of `choice` |
| `distincts` | `weights` | parameter of `weighted_choice` |
| `distincts` | `map` | parameter of `choice_map`, `weighted_choice_map` and `choice_levels` |
| `replacement` | `slot` | parameter of `compose` |
| `templates` | `parts` | parameter of `compose` |
| `transformers` | `apply` | column key |
| `args` | the parameters by name | column key |
| `constraints` | `pk` and `fk` columns | column key |

Columns are flat in 1.0: the parameters sit beside `method`, and the `kwargs` key is removed.
A 0.8 column with `kwargs` is refused with a `legacy_kwargs` record, and its `fix` writes the
same column flat with the new names:

```python
old_column = {"age": {"method": "integers", "kwargs": {"min": 18, "max": 80}}}  # 0.8
new_column = {"age": {"method": "integer", "min": 18, "max": 80}}  # 1.0
```

Construction validates the whole spec and reports every defect in `SpecValidationError.errors`,
one record per defect with the keys `column`, `path`, `code`, `message`, `fix` and `did_you_mean`:

```python
from rand_engine import DataGenerator, SpecValidationError

wrong_spec = {"age": {"method": "integers", "min": 18, "max": 80}}
try:
    DataGenerator(wrong_spec)
except SpecValidationError as error:
    for record in error.errors:
        print(record)
else:
    raise AssertionError("expected SpecValidationError")
```

```text
{'column': 'age', 'path': 'age.method', 'code': 'renamed', 'message': 'integers was renamed', 'fix': 'use integer', 'did_you_mean': None}
```

1.0 newly refuses these specs, which 0.8 accepted:

- A number 0.8 did not look at. On `normal`, a `mean` or `std` that is `nan` or `inf`, or a
  `mean` too large for a float such as `10**400`, with code `out_of_domain`.
- A modifier where the column cannot carry it. `null_rate` inside a `compose` part gets code
  `unknown_param`; `anomaly_values` on a `pk` column gets code `unknown_param`.
- A column name that is neither text nor an integer, such as the tuple `("a",)`, with code
  `wrong_type`.
- On Spark, a key Spark never read and two names with the same text. The `cols` key gets code
  `unknown_param`, and its `fix` names `DataGenerator`; the keys `1` and `"1"` get code
  `duplicate_output`.
- On `SparkGenerator`, an `integer` range past int32 with no `int_type`, with code `out_of_domain`.
  0.8 accepted it: its validator gave every Spark `integers` column without `int_type` the type `int64`.

Writers change in 1.0 too. `mode()` accepts only `"overwrite"` and `"append"`: 0.8 stored any value
without checking it, and SQLite alone refused a wrong one. An overwrite of a `numFiles` folder now
removes only the part files the folder owned, where 0.8 swapped in a new folder for a `numFiles` overwrite, and 0.8.1 emptied a stream folder file by file, failing with `IsADirectoryError` on a subfolder; other entries
stay. A part that fails to move in leaves the folder as it was. A stream overwrite keeps the old files
until the first new one is written.

Every file writer now refuses two columns whose names read the same as text, such as `1` and `"1"`:
0.8.1 wrote the name twice into CSV, JSON and Parquet files. Rename one of them. `get_df` still keeps both.

The seed contract changes once in 1.0:

- **What changes.** A seed gives different values than in 0.8: columns, nulls, anomalies, written files,
  `stream_dict` records and `fk` keys. Renaming a column also changes its values, because each column draws
  from a random stream named after it.
- **What stays.** For the same seed, `pk` values and the value of a `constant` are as in 0.8, though its
  nulls can fall on other rows. Adding, removing or reordering other columns no longer changes a column's values.
- **Weighted and count methods.** `weighted_choice`, `weighted_choice_map`, `poisson` and `zipf` draw in a new
  way, so their values change too, even with integer weights.
- **What to do.** Record your seeded snapshots and expected values again, once. On `SparkGenerator`, only a
  seeded `fk` value changes; `pk` values stay, and ordinary columns are still unseeded.

Chunked generation is invariant for these methods: `integer`, `digit_string`, `float`, `normal`,
`boolean`, `choice`, `weighted_choice`, `epoch_seconds`, `date_text`, `date`, `timestamp`, `decimal`, `exponential`, `lognormal`,
`constant`, `uuid4`, `poisson`, `choice_map`, `weighted_choice_map` and `choice_levels`, and for a column with `null_rate` and `anomaly_rate`. Ten `get_df` calls
of 100 rows on one generator equal one call of 1000 rows on a fresh generator with the same seed,
and files written with `maxRowsPerBatch` read back equal to `get_df` in values. The guarantee does not cover
`zipf`, or `compose` with two or more random parts.

### Call arguments

1.0 refuses more of what you pass to a call, and the last row is a path it reads in another way:

| 0.8.1 | 1.0 | What to do |
| --- | --- | --- |
| `seed` took a list, a tuple or a bool | `seed` is `None` or a whole number from 0 | Pass one whole number. Write `1` for `True`. |
| `anomaly_values` without `anomaly_rate` was ignored | it is refused | Add `anomaly_rate`, or remove `anomaly_values`. |
| `transformers()` took any iterable | it takes a list or tuple of functions | Wrap a generator or set in `list(...)`. |
| A writer option of the wrong type, such as `force_ascii="no"`, was accepted | it is refused | Pass `True` or `False`. `timeout` and `trigger` take a number of seconds, 0 or more. |
| `sep=None` wrote commas | it is refused | Leave `sep` out. |
| A `Decimal` or negative `timeout` was accepted | it is refused | Pass an `int` or a `float`, 0 or more. |
| A pause longer than the platform can sleep raised `OverflowError` after the first write | `trigger` refuses it | Pass a shorter pause. |
| `save(".")` or `save("out/")` wrote a hidden file, such as `out/.csv` | a path without a file name is refused | End the path with a file name. |
| `numFiles` and `maxRowsPerBatch` had no upper bound | they must be below 2**63 | Pass a smaller number. |
| A wrong argument raised `TypeError`, `ValueError`, or an `OSError` such as `FileNotFoundError`, `PermissionError` or `FileExistsError` | it raises `RandEngineError` | Catch `rand_engine.RandEngineError`. |
| `RandSpecs.faker_pool` accepted a seed such as `"x"`, `True` or `-1`, and `locale=True` | they are refused | Pass `None` or a whole number as `seed`, and a locale such as `"en_US"`. |
| `stream_dict` with size 0 never returned | it is refused | Use a size of at least 1. |
| `save("")` wrote the file `./.csv` | an empty path is refused | Pass the file name. |
| JSON took `indent` | it is refused | Remove the option; each record is one line. |
| `start("tmp")`, a bare folder name, wrote to `/tmp` | it writes to `tmp` under the current folder | Pass the full path, `/tmp`, if you want that folder. |

### Breaking and seeded-value changes

These change a result without an error:

- **A stateful `apply`.** It was called once per row. Above 100,000 rows it now also gets 100 extra
  rows, so its values shift. Pass `max_memory=None` to keep them.
- **`transformers()` above the [memory budget](writing-files.md#memory-budget-and-chunks).** A function
  got the whole output, or one part or batch with `numFiles` or `maxRowsPerBatch`, in one call; a write or stream above the budget now calls it once per chunk, so
  one that uses the whole frame (a total, a rank, a sort) gives another result. Pass `max_memory=None`
  to keep the old call.
- **Seeded `int8`, `uint8`, `int16` and `uint16` columns.** A seed gives other values than in 0.8,
  and they no longer depend on the batch size. Record your snapshots again.
- **`from_schema` date and timestamp fields.** They gave text, shaped by `date_format`; now they give
  native dates and UTC timestamps, and `date_format` only says how `start` and `end` are read. For text,
  override with `"method": "date_text"`, `start`, `end` and `date_format`.
- **`stream_dict` speed.** It gave 1 to 10 records per second; now it has no limit. A rate you pass now
  pauses once per `size` records, not after each one. One bound alone now sets both: `stream_dict(5)` gave
  5 to 10 per second and now gives 5. Use `.size(1).stream_dict(1, 10)` for the old pace.
- **`zipf` and `compose` above the [memory budget](writing-files.md#memory-budget-and-chunks).** Written
  or streamed values can differ from `get_df`. Pass `max_memory=None` if they must match.
- **Nulls and datetimes made by `apply` or `transformers()`, above the budget.** Each chunk is typed by its own
  values, so they can be [written with other text](writing-files.md#memory-budget-and-chunks) than with no chunking.
  Pass `max_memory=None`.
- **A fraction of a second added to a library `timestamp` column, above the budget.** When a transformer adds one,
  only the chunks that hold it are written with six fraction digits. Pass `max_memory=None`.

These raise an error:

- **Large `get_df`.** It returned any size; now it refuses one above 1 GB, from a few million rows.
  Generate fewer rows, pass a larger `max_memory` or `None`, or use `write.save()`, which generates in chunks.
- **A large write or stream with a rare second type.** It can now be
  [refused](writing-files.md#memory-budget-and-chunks). Pass `max_memory=None`.
- **An `apply` that reads a finite iterator** can run out above 100,000 rows and raise `TransformerError`, because it
  gets 100 extra rows. Pass `max_memory=None`.
- **A `stream_dict` rate that is not valid**, such as 0 or text, raises `RandEngineError`. Pass a positive number.
- **`from_schema` `anomaly_rate` or `anomaly_values` on a date or timestamp field** is refused. Use the
  `date_text` override above.
- **`trigger(frequency=)`** is `trigger(interval=)`. Rename the keyword.
- **`SparkGenerator(metadata=)`** is `random_spec=`, and the `.metadata` attribute is `.random_spec`. Rename both.
- **`wrapped_df_generator`** is gone. Use `.size(n).get_df()`.
- **`FileWriterError`** is gone. Catch `RandEngineError`.
- **`SparkGenerator.map_methods`, `DataGenerator.lazy_random_spec` and the writers' `freq`, `size_def`,
  `microbatch_def`, `file_def`, `write_format`, `write_mode` and `write_options`** are private now. Remove any use.
  Setting one, such as `writer.write_format = "csv"`, has no effect and raises no error. Call `format()`, `mode()` or `option()`.
- **The writers' `schema_def` and `writer_method`** are gone. Remove any use.

A `from_schema` `decimal` or time-zoned timestamp field, refused before, now generates. A decimal takes
its precision from its bounds: a `decimal128(10, 2)` field gives `decimal128(6, 2)`.

### fk: the dataset form

1.0 has no hand form of `fk`. A dataset declares each table's `rows`, an `fk` names its parent
column as `references: "table.column"`, and each table is built with
`DataGenerator.from_dataset(dataset, table, seed)` (or `SparkGenerator.from_dataset(spark, F, dataset, table, seed)`).
The same parent and child in 0.8 and in 1.0:

```text
# 0.8: the child repeats the parent's pk spec and types its size
from rand_engine import DataGenerator

parent = {"method": "pk", "kwargs": {"start": 1}}
customers = DataGenerator({"customer_id": parent}, seed=7).size(4).get_df()
orders = DataGenerator({
    "order_id": {"method": "pk", "kwargs": {"start": 1}},
    "customer_id": {"method": "fk", "kwargs": {"parent": parent, "parent_size": 4}},
}, seed=7).size(6).get_df()
```

```python
# 1.0: one dataset document, one table per call
from rand_engine import DataGenerator

dataset = {"tables": {
    "customers": {"rows": 4, "columns": {"customer_id": {"method": "pk", "start": 1}}},
    "orders": {"rows": 6, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id"},
    }},
}}
customers = DataGenerator.from_dataset(dataset, "customers", seed=7).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=7).get_df()
```

With seed 7 the `pk` values are the same in both: the customer ids are `1` to `4` and the order
ids `1` to `6`. Every `fk` value changes once: `orders["customer_id"]` is `[2, 4, 2, 2, 3, 3]` in
0.8 and `[4, 3, 4, 4, 1, 2]` in 1.0.

A 0.8 `fk` with `kwargs` is refused with `legacy_kwargs`, and a constructor refuses an `fk` with
`key_rule`, whose fix names `from_dataset`. The `fk` takes `references` and no `parent_size`:
write the child as in the 1.0 block.

### `rand-engine generate` and `--rows`

`rand-engine generate` is new in 1.0. A dataset table declares its own `rows`, so `--rows` is
for a column map only, and the command refuses it for a dataset (both exit with status 2):

```text
rand-engine generate dataset.json --rows 3 --out DIR
rand-engine: error: --rows applies to a column map, not a dataset
rand-engine generate columns.json --out DIR
rand-engine: error: a column map needs --rows
```

A column map without `--rows` exits 2 whether or not it holds a defect. A `tables` object is read as a dataset unless it has a text `method`, which makes it a column named `tables`. A non-empty object without a `tables` key is read as a column map, so a dataset whose key is misspelled gets the `--rows` message. A document that is not a column map, such as a dataset with a defect or a JSON list, exits 1 with its records.

### Error codes

1.0 has 18 error codes, each listed with its triggers in `docs/errors.md`. Three cases:

- Two column names that give one stream key, such as `plumless` and `buckeroo` in one spec, get
  `stream_collision` at the second name. 0.8 accepted that spec.
- A modifier a column cannot carry gets `unknown_param`, from `DataGenerator.from_dataset` and from
  `SparkGenerator.from_dataset`: an anomaly key on an `fk` column is one. `DataGenerator.from_dataset`
  accepts `null_rate` on an `fk`; `SparkGenerator.from_dataset` refuses it with `unknown_param`.
- A `pk` or `fk` value rule and a reference rule get `key_rule`: a `pk` with `step` 0 (`key_rule` at
  `id.step`), or `references: "customers.name"` where `name` is not a `pk` column.

### Error records

`SpecValidationError.errors` and its record fields are new in 1.0; 0.8 raised one text message.
Match on `code` and `path`. A record's `message` holds no path, and its `fix` is an action that
does not repeat `message`:

```python
from rand_engine import DataGenerator, SpecValidationError

try:
    DataGenerator({"c": {"method": "integer", "min": 1, "max": 0}}, seed=1)
except SpecValidationError as error:
    print(error.errors[0])
```

```text
{'column': 'c', 'path': 'c.max', 'code': 'out_of_domain', 'message': 'must satisfy min <= max', 'fix': 'change max', 'did_you_mean': None}
```

### A table's seed

A table of a dataset is seeded from the dataset seed and the table's name, so two tables share no
stream. Its `pk` values match a constructor's, but an ordinary (non-key) column does not. With seed 1
and five rows, `amount` (`integer`, 0 to 9000) from `DataGenerator.from_dataset` of a table named
`orders` gives `[5593, 6060, 7923, 7914, 3150]`, and `DataGenerator({"amount": ...}, seed=1)` gives
`[7567, 5236, 8869, 3483, 112]`.

## Recover from common symptoms

| Symptom | Cause | Recovery |
| --- | --- | --- |
| `faker` cannot be imported | Faker is optional. | Install `pip install "rand-engine[faker]"`, then rebuild the pool with `RandSpecs.faker_pool`. |
| Spark cannot start or Java is missing | Spark and its JDK are supplied by the caller. | Install/configure PySpark and a compatible Java runtime; use Java 17 for the tested setup, or use `DataGenerator` for a pandas path. |
| A Spark spec raises `SpecValidationError` | The method or boundary is unsupported by Spark. | Use the [Spark table](spark-generator.md#methods); generate the unsupported portion with `DataGenerator` and create a Spark DataFrame when that suits the workload. |
| A RandSpec is invalid | Construction validates the whole spec. | Read every reported record and its `fix`, fix the spec, then construct a new generator. |
| A starter target already exists | Starters create files exclusively to protect project work. | Keep the existing file, choose a different `--out` directory, or review and merge the starter manually. |
