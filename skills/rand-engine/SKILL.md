---
name: rand-engine
description: Generates synthetic data from a declarative RandSpec (a dict of column -> method + parameters) with the rand-engine Python library. Use it for fake or test data, mock pandas DataFrames, stress-test data, Kafka-style event streams, related tables with pk/fk, Spark DataFrames or Faker pools, and whenever rand-engine or RandSpec is mentioned.
---

# rand-engine

Python + NumPy library: one spec dict yields a seeded pandas DataFrame, an infinite dict stream, csv/json/parquet files, a bounded SQLite table, or a Spark DataFrame. Full docs: https://marcoaureliomenezes.github.io/rand_engine/ (machine-readable index: `llms.txt`; per-class API: the Reference page).

## Install

```bash
pip install rand-engine
pip install "rand-engine[faker]"   # only for Faker pools
```

PySpark is not a dependency: bring your own session. For tested Python/Spark/Java boundaries,
migration and recovery, read the [Compatibility guide](https://marcoaureliomenezes.github.io/rand_engine/compatibility/).

## Project context starter

For a project that wants a small package-use context, run:

```bash
rand-engine get-started agent --out PROJECT
```

It writes `PROJECT/AGENTS.md` for rand-engine use only. If the project already has `AGENTS.md`, preserve it and review both files before merging the package-use guidance into its existing instructions.

## The RandSpec grammar

A spec maps each column name to `{"method": ..., <parameters>}`. Build with `DataGenerator(spec, seed=None, max_memory="1GB")`, set rows with `.size(n)`, then `.get_df()` (pandas), `.stream_dict(min_throughput, max_throughput)` (endless dicts) or `.write` / `.writeStream`.

Optional column keys:

| Key | Effect |
|---|---|
| `null_rate` | share of rows set to null (0 to 1) |
| `anomaly_rate` + `anomaly_values` | share of rows replaced by a draw from the non-empty list `anomaly_values` |
| `apply` | list of functions applied value by value |
| `cols` | names of the columns a correlated method produces (`choice_map`, `weighted_choice_map`, `choice_levels`) |

`null_rate` and `anomaly_rate` are NumPy-engine modifiers. Single-column NumPy methods take both, except `pk`, which takes neither, and `date`, `timestamp` and `decimal`, which take `null_rate` and refuse the anomaly keys; on Spark they take neither. An `fk` takes `null_rate` only through `DataGenerator.from_dataset` and refuses the anomaly keys. `choice_map`, `weighted_choice_map`, `choice_levels` and `compose` refuse both. `.transformers([f, ...])` takes whole-frame functions (DataFrame -> DataFrame), run after the column ones. The same spec, seed and size always give the same frame.

```python
from rand_engine import DataGenerator

spec = {
    "user_id": {"method": "digit_string", "length": 8},
    "age": {"method": "integer", "min": 18, "max": 80, "null_rate": 0.1},
    "plan": {"method": "weighted_choice", "weights": {"free": 8, "pro": 2},
             "apply": [str.upper]},
    "spend": {"method": "float", "min": 0, "max": 500, "decimals": 2,
              "anomaly_rate": 0.05, "anomaly_values": [-1.0, 99999.0]},
    "device_os": {"method": "choice_map", "cols": ["device", "os"],
                  "map": {"phone": ["android", "ios"], "pc": ["linux", "windows"]}},
}

def flag_adult(df):
    df["adult"] = df["age"] >= 21
    return df

df = DataGenerator(spec, seed=42).size(1_000).transformers([flag_adult]).get_df()
assert df.shape == (1_000, 7) and set(df["plan"]) <= {"FREE", "PRO"}
assert DataGenerator(spec, seed=42).size(1_000).transformers([flag_adult]).get_df().equals(df)
```

## Choosing a method

Every method below runs on `DataGenerator` (NumPy). The last column says whether `SparkGenerator` accepts it.

<!-- catalog:skill-methods:begin -->
| Method | Required parameters | Optional parameters | Column fields | Produces | Spark |
| --- | --- | --- | --- | --- | --- |
| `integer` | `min` (int), `max` (int) | `int_type` (text, default `int32`) | — | ints in range | yes |
| `float` | `min` (number), `max` (number) | `decimals` (int, -308 to 308, default `2`) | — | uniform floats | yes |
| `normal` | `mean` (number), `std` (number, at least 0) | `decimals` (int, -308 to 308, default `2`) | — | normal floats | yes |
| `boolean` | — | `true_rate` (number, 0 to 1, default `0.5`) | — | bools | yes |
| `digit_string` | `length` (int, 1 to 18) | — | — | zero-padded digit string | yes |
| `epoch_seconds` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — | epoch seconds | yes |
| `exponential` | — | `scale` (number, above 0, default `1.0`), `decimals` (int, 0 to 308, default `2`) | — | skewed positive floats | refused |
| `lognormal` | — | `mean` (number, default `0.0`), `std` (number, at least 0, default `1.0`), `decimals` (int, 0 to 308, default `2`) | — | heavy-tailed floats | refused |
| `poisson` | — | `mean` (number, 0 to 1000000, default `1.0`) | — | counts | refused |
| `zipf` | — | `exponent` (number, above 1, default `2.0`) | — | rank-skewed ints | refused |
| `constant` | `value` (scalar) | — | — | the same scalar in every row | refused |
| `uuid4` | — | — | — | uuid strings | yes |
| `choice` | `values` (list) | — | — | uniform pick from a list | yes |
| `weighted_choice` | `weights` (dict) | — | — | weighted pick from a dict | yes |
| `date_text` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — | date strings | yes |
| `date` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — | UTC days | yes |
| `timestamp` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — | UTC instants, whole seconds | yes |
| `decimal` | `min` (number), `max` (number) | `scale` (int, 0 to 18, default `2`) | — | exact decimals | yes |
| `choice_map` | `map` (dict) | — | `cols` | correlated key/value columns | refused |
| `weighted_choice_map` | `map` (dict) | — | `cols` | weighted correlated pair | refused |
| `choice_levels` | `map` (dict) | — | `cols` | correlated columns, one per level | refused |
| `compose` | `parts` (list) | `pattern` (text, default `x.x.x-x`), `slot` (text, default `x`) | — | strings built from parts | refused |
| `pk` | — | `style` (text, default `sequence`), `start` (int, default `0`), `step` (int, default `1`), `domain` (int), `key` (int), `format` (text) | — | unique keys | yes |
| `fk` | `references` (text) | `skew` (number, at least 0, default `0.0`), `born_before` (dict) | — | references to parent keys | yes |
<!-- catalog:skill-methods:end -->

**Column fields** are required keys beside the method's parameters. Only the three map methods require `cols`;
`null_rate`, `anomaly_rate`, and `anomaly_values` are global NumPy-only modifiers.

Weights of `weighted_choice` and of the `(value, weight)` pairs of `weighted_choice_map` are finite `int` or `float` numbers, never `bool` and never negative, with at least one above 0. They are relative, and a weight of 0 is never drawn; a `bool`, a negative weight or an all-zero set is refused.

`date_text` `date_format` accepts `%Y %m %d %H %M %S %f` only. Spark refuses `uint64` and integer domains wider than 2**53; it also refuses `digit_string` length 16 or above. The four correlated methods are refused by Spark with `SpecValidationError`. `cols`, `apply`, `null_rate`, `anomaly_rate` and `anomaly_values` are NumPy only; Spark refuses them. `integer` without `int_type` is int32 on Spark as on NumPy; `"int_type": "int64"` gives a 64-bit column. `RandSpecs.faker_pool("name", locale="pt_BR", pool_size=500, seed=0)` returns a `choice` spec and needs `rand-engine[faker]`; `RandSpecs.from_schema(arrow_schema, overrides={...})` builds a validated RandSpec from supported Arrow families. For the complete boundaries, factory inventory and runnable examples, see the [method guide](https://marcoaureliomenezes.github.io/rand_engine/1_DATA_GENERATOR/) and [recipes](https://marcoaureliomenezes.github.io/rand_engine/5_RECIPES/).

## Related tables: pk and fk

`pk` is unique by construction: `style` `"sequence"` (default; `start`, `step`) or `"permuted"` (needs `domain`, optional `key`), with an optional `format` such as `"C-{:06d}"`. `fk` takes `references` (`"table.column"`, a `pk` column of another table of the same dataset) plus optional `skew` (> 0 gives Zipf hot parents). Relations live in a dataset built with `DataGenerator.from_dataset(dataset, table, seed)`: each table yields exactly its `rows`, `size(...)` is refused on it, and one seed gives each table its own stream. An `fk` given to `DataGenerator(...)` or `SparkGenerator(...)` directly is refused with `key_rule`, since an fk exists only in a `from_dataset` table. Nothing is stored: each table rebuilds its parents' keys from the dataset document.

```python
dataset = {"tables": {
    "customers": {"rows": 500, "columns": {
        "customer_id": {"method": "pk", "start": 1, "format": "C-{:04d}"},
        "city": {"method": "choice", "values": ["Rio", "Recife"]},
    }},
    "orders": {"rows": 2_000, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id", "skew": 1.1},
    }},
}}

customers = DataGenerator.from_dataset(dataset, "customers", seed=1).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=1).get_df()

assert customers["customer_id"].is_unique
assert orders["customer_id"].isin(customers["customer_id"]).all()
```

`SparkGenerator` accepts the same stateless key definitions. Its `seed` applies only to `pk` and
`fk`; ordinary Spark methods, `date`, `timestamp` and `decimal` included, remain unseeded. It computes key columns with a key-only
`mapInPandas` adapter over source row indexes and keeps ordinary columns native to Spark.

For event-time foreign keys, `born_before` has exactly `parent_start`, `parent_rate`,
`child_start`, and `child_rate`. They are finite built-in `int` or `float` values (not `bool`),
and rates are positive. Eligibility is inclusive: a parent born at the child's event time can be
selected. A child with zero eligible parents raises `RandEngineError` naming the FK column.

```python
from rand_engine.validators.exceptions import RandEngineError

event_time_born_before = {
    "parent_start": 0,
    "parent_rate": 1.0,
    "child_start": 2,
    "child_rate": 1.0,
}
event_time_dataset = {"tables": {
    "customers": {"rows": 4, "columns": {"customer_id": {"method": "pk", "start": 1}}},
    "orders": {"rows": 4, "columns": {"customer_id": {
        "method": "fk", "references": "customers.customer_id", "born_before": event_time_born_before}}},
}}
event_time_parents = DataGenerator.from_dataset(event_time_dataset, "customers", seed=1).get_df()
event_time_orders = DataGenerator.from_dataset(event_time_dataset, "orders", seed=1).get_df()
try:
    DataGenerator.from_dataset({"tables": {
        "customers": {"rows": 4, "columns": {"customer_id": {"method": "pk", "start": 1}}},
        "orders": {"rows": 1, "columns": {"customer_id": {
            "method": "fk", "references": "customers.customer_id",
            "born_before": {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1}}}},
    }}, "orders", seed=2).get_df()
except RandEngineError as error:
    event_time_zero_eligible = "customer_id" in str(error)
else:
    event_time_zero_eligible = False
assert event_time_orders["customer_id"].isin(event_time_parents["customer_id"]).all()
```

## Sinks

`gen.write` is a batch writer: `.format("csv" | "parquet" | "json" | "sqlite")`, `.mode("overwrite" | "append")` (any other value is refused by `mode()`), `.option(k, v)` / `.options(k=v, ...)`, then `.save(path)`. SQLite requires its single `table` option, is batch-only, quotes identifiers and binds values; it does not accept file batching/options. Its overwrite replaces only the named table atomically and append is transactional. Other formats accept documented options only; anything else raises `RandEngineError` naming the accepted ones. Common file options: `compression`, `sep` (csv), `numFiles` (a folder of `part_<id>` files), `maxRowsPerBatch` (bounded memory). `gen.writeStream` adds `.trigger(interval=seconds)` and the `timeout` option, writes a microbatch per trigger, and `.start(path)` blocks until the timeout.

```python
gen = DataGenerator({
    "id": {"method": "pk", "start": 1},
    "name": {"method": "choice", "values": ["ana", "bia"]},
}, seed=1).size(1_000)

gen.write.format("parquet").save("out/clients.parquet")
gen.write.format("csv").options(numFiles=2, sep=";").save("out/clients.csv")

import os
assert os.path.exists("out/clients.parquet") and len(os.listdir("out/clients")) == 2
```

For Kafka or any queue, iterate `.stream_dict(min_throughput=..., max_throughput=...)`: each record is a dict with `timestamp_created` added; send it with your own client. It never ends, so stop it yourself. Without rates it does not pace; `stream_dict(1, 10)` paces 1 to 10 records per second, and A rate that is not a positive real number (text, a `bool`, a `Decimal`, zero, a negative number, `nan`, `inf`, or a rate too low for the platform to pause by) raises `RandEngineError`.
Each microbatch converts to pandas records, preserving public Python values.

```python
from itertools import islice

stream = DataGenerator({"event_id": {"method": "pk", "start": 1}}, seed=3).size(10)
records = list(islice(stream.stream_dict(min_throughput=500, max_throughput=1000), 25))
assert [r["event_id"] for r in records] == list(range(1, 26))
```

## Spark

`SparkGenerator(spark, F, spec, seed=None).size(n).get_df()` returns a Spark DataFrame. Ordinary
columns use native expressions; `pk` and `fk` use a key-only `mapInPandas` adapter over source row
indexes, and `seed` affects only those key columns. It has no `.transformers` or `.write`: use
Spark's `df.write`. It refuses the methods marked "refused" above with a `SpecValidationError` that
points at `DataGenerator`.

```python no-run
from pyspark.sql import SparkSession, functions as F
from rand_engine import SparkGenerator

spark = SparkSession.builder.getOrCreate()
spec = {"age": {"method": "integer", "min": 18, "max": 80}}
df = SparkGenerator(spark, F, spec).size(1_000).get_df()
```

## Memory budget

`max_memory` (default `"1GB"`, or bytes, `"512MB"`-style text, or `None`) bounds the estimated process peak. `get_df` refuses a size above it, with the advice in the message. `write` and `stream_dict` cut output above it into chunks; a `zipf` or multi-part `compose` value can then differ from `get_df`, and a column whose type changes between chunks is refused. `max_memory=None` restores budget-free output.

`gen.plan("parquet")` returns `rows`, `row_bytes`, `chunk_rows`, `chunks` and `peak_bytes` before a write. `rand-engine benchmark --max-memory 1GB` times this machine's Parquet, CSV and JSON writes under a budget.

## Getting started

```bash
rand-engine list                  # slugs and what each teaches
rand-engine get-started lake      # writes a runnable example script; --out DIR picks the folder
rand-engine generate dataset.json --out DIR --seed 1  # a file per table; --format, --rows for a column map
```

Slugs: `test-data`, `lake`, `kafka`, `databricks`, `faker`. `get-started` refuses to overwrite an existing file. `generate` replaces a same-named file in `--out` and deletes nothing.

## Errors

`DataGenerator` and `SparkGenerator` validate the spec on construction. `SpecValidationError` (a `RandEngineError`) collects every problem at once, one line per record: `<code> at <path>: <message> Fix: <fix>`, where the `Fix:` part is left out when a record has no fix. Read the whole message and fix all items before retrying.

```python
from rand_engine.validators.exceptions import SpecValidationError

try:
    DataGenerator({"age": {"method": "integer", "min": 0}})
except SpecValidationError as error:
    assert "max" in str(error)
else:
    raise AssertionError("expected SpecValidationError")
```

## Rules when using this skill

- Generate synthetic data only; never put real or personal data in a spec.
- Keep examples small (at most 10^4 rows) and write to relative paths.
- Quote no speed numbers; point to the Benchmarks page instead.
- For contribution, support or a potential vulnerability, use the canonical
  [CONTRIBUTING.md](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CONTRIBUTING.md)
  and [SECURITY.md](https://github.com/marcoaureliomenezes/rand_engine/blob/master/SECURITY.md)
  routes rather than duplicating their intake details.
