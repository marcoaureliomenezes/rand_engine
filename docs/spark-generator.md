---
description: SparkGenerator guide with the call table, the supported and refused method table, mixed-type pools, digit_string and integer width limits, and key columns.
---
# SparkGenerator — Spark DataFrames from a RandSpec

One spec runs on a laptop with `DataGenerator` and on Databricks with `SparkGenerator`. On Spark,
dbldatagen is faster: 0.516 s against 1.341 s at 1M rows
([one CI run, three samples, medians](https://github.com/marcoaureliomenezes/rand_engine/blob/0.8.1/docs/comparison.md)).

`SparkGenerator` builds ordinary columns with native Spark expressions. Its `pk` and `fk` values equal
the ones `DataGenerator` gives for the same dataset and seed.

PySpark is not a dependency of `rand-engine`: bring your own session. CI runs the Spark tests on Linux,
macOS and Windows with Python 3.11–3.14; on Windows they are skipped from Python 3.12.

```python
from pyspark.sql import SparkSession, functions as F
from rand_engine import DataGenerator, SparkGenerator

spark = SparkSession.builder.getOrCreate()

spec = {
    "user_id": {"method": "digit_string", "length": 8},
    "age": {"method": "integer", "min": 18, "max": 80},
    "is_active": {"method": "boolean", "true_rate": 0.7},
    "signup": {"method": "date_text", "start": "2020-01-01", "end": "2023-12-31", "date_format": "%Y-%m-%d"},
}

df = SparkGenerator(spark, F, spec).size(1_000).get_df()
assert df.count() == 1_000
assert df.columns == ["user_id", "age", "is_active", "signup"]
```

## API

| Call | Does |
|---|---|
| `SparkGenerator(spark, F, random_spec, seed=None)` | validates the spec at once (`SpecValidationError`); 0.8's `metadata` keyword is gone, see [compatibility](compatibility.md#breaking-and-seeded-value-changes) |
| `.size(n)` | rows to generate: a non-negative integer, or a callable returning one, called once per `get_df` |
| `.get_df()` | a Spark DataFrame; the `spark.range` `id` column is dropped unless the spec names `id` |

`seed` applies to `pk` and `fk` only; ordinary Spark methods, `date`, `timestamp` and `decimal` included, remain unseeded. There is no
`.transformers` or `.write`: use Spark's own `withColumn` and `df.write`.

## Methods

The table records validation's current outcome for every RandSpec method. `yes` means Spark produces
the column; `refused` means use `DataGenerator`.

<!-- catalog:spark-methods:begin -->
| Method | Spark |
| --- | --- |
| `integer` | yes |
| `float` | yes |
| `normal` | yes |
| `boolean` | yes |
| `digit_string` | yes |
| `epoch_seconds` | yes |
| `exponential` | refused |
| `lognormal` | refused |
| `poisson` | refused |
| `zipf` | refused |
| `constant` | refused |
| `uuid4` | yes |
| `choice` | yes |
| `weighted_choice` | yes |
| `date_text` | yes |
| `date` | yes |
| `timestamp` | yes |
| `decimal` | yes |
| `choice_map` | refused |
| `weighted_choice_map` | refused |
| `choice_levels` | refused |
| `compose` | refused |
| `pk` | yes |
| `fk` | yes |
<!-- catalog:spark-methods:end -->

A method marked `yes` takes the same parameters as on [DataGenerator](data-generator.md). A `seed`
affects `pk` and `fk` columns only.

### Mixed `choice` pools

`DataGenerator` refuses a pool that mixes types. Spark accepts some of them:

| Pool in `values` | On Spark |
| --- | --- |
| `["x", None]` | text, with nulls |
| `[1, 2.5]` | double |
| `[1, "x"]`, `[True, "x"]`, `["x", 1, 2.5]` | text, such as `"1"` and `"true"` |
| `[1, None]` | double; the missing value is null with Arrow on, `NaN` with Arrow off |
| lists, dicts or other containers | refused |
| nothing but `None` | refused |
| `[1, True]`, `[1, 2.5, "x"]` | refused: Spark cannot merge these types in this order |
| a date, timestamp or binary value beside text | refused |
| an integer outside `int64` among numbers | refused |

A refusal names the column.

### Other limits

- A column with `cols`, `apply`, `null_rate`, `anomaly_rate` or `anomaly_values` is refused. Use `DataGenerator`.
- `digit_string` works up to `length` 15.
- `uint64` is refused, and so is an `integer` range that holds more than 2**53 values.
- `integer` without `int_type` gives `int32`, as on `DataGenerator`. A range past `int32` is refused; set
  `"int_type": "int64"` for a 64-bit column.
- A `date_text` `date_format` takes `%Y %m %d %H %M %S %f` only, as on `DataGenerator`.

### Dates and decimals

```python
typed = SparkGenerator(spark, F, {
    "day": {"method": "date", "start": "2024-01-01", "end": "2024-12-31"},
    "at": {"method": "timestamp", "start": "2024-01-01", "end": "2024-12-31"},
    "price": {"method": "decimal", "min": 0, "max": 99.99},
}).size(10).get_df()
assert typed.dtypes == [("day", "date"), ("at", "timestamp"), ("price", "decimal(4,2)")]
```

- The columns are `DateType`, `TimestampType` and `DecimalType(p, s)`, with the same precision as on
  [DataGenerator](data-generator.md). On Spark they take no `null_rate` and no anomaly keys.
- `toPandas()` gives `date` and `Decimal` objects. A timestamp comes back without a time zone, in the session
  time zone: `03:04:06` UTC shows as `00:04:06` on an `America/Sao_Paulo` session.

A Spark `decimal` draws on the 2**53 carrier, so its lattice may hold at most 2**53 values:
`(max − min) × 10**scale + 1` ≤ 2**53. At `scale` 0 a span of 2**53 − 1 is accepted and 2**53 is
refused; at `scale` 2 with `min` 0, a `max` of `90071992547409` is accepted and `90071992547410` is refused. A
span past the limit gets `out_of_domain` at `<column>.max`, with the message `the lattice of min
(…) and max (…) at scale=… holds … values, above 2**53` and the fix `change max`. A narrow range
keeps full precision: `min` 9999999999999998 and `max` 9999999999999999 at `scale` 2 give
`DecimalType(18, 2)`.

```python
from rand_engine.validators.exceptions import SpecValidationError

correlated_specs = {
    "pair": {"method": "choice_map", "cols": ["kind", "value"],
             "map": {"a": ["b"]}},
    "weighted_pair": {"method": "weighted_choice_map", "cols": ["kind", "value"],
                      "map": {"a": [["b", 1]]}},
    "levels": {"method": "choice_levels", "cols": ["kind", "value"],
               "map": {"a": [["b"]]}},
    "templated": {"method": "compose",
                  "pattern": "<x>", "slot": "x", "parts": []},
}
for column, definition in correlated_specs.items():
    try:
        SparkGenerator(spark, F, {column: definition})
    except SpecValidationError as error:
        assert "DataGenerator" in str(error)
    else:
        raise AssertionError("expected SpecValidationError")
```

```python
dataset = {"tables": {
    "customers": {"rows": 8, "columns": {"customer_id": {"method": "pk", "start": 100}}},
    "orders": {"rows": 8, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "buyer_id": {"method": "fk", "references": "customers.customer_id"},
    }},
}}
keyed = SparkGenerator.from_dataset(spark, F, dataset, "orders", seed=7).get_df()
assert keyed.columns == ["order_id", "buyer_id"]
spark_keys = [tuple(row) for row in keyed.orderBy("order_id").collect()]
pandas_keys = list(DataGenerator.from_dataset(dataset, "orders", seed=7).get_df().itertuples(index=False, name=None))
assert spark_keys == pandas_keys

from rand_engine.validators.exceptions import SpecValidationError

for length in (15,):
    SparkGenerator(spark, F, {"id": {"method": "digit_string", "length": length}})

for spec in (
    {"id": {"method": "digit_string", "length": 16}},
    {"id": {"method": "integer", "min": 0, "max": 10, "int_type": "uint64"}},
    {"id": {"method": "integer", "min": 0, "max": 2**53, "int_type": "int64"}},
):
    try:
        SparkGenerator(spark, F, spec)
    except SpecValidationError:
        pass
    else:
        raise AssertionError("expected Spark carrier or width refusal")

try:
    SparkGenerator(spark, F, {"visits": {"method": "poisson", "mean": 4}})
except SpecValidationError as error:
    assert "DataGenerator" in str(error)
else:
    raise AssertionError("expected SpecValidationError")
```

## Writing

Use Spark's own `df.write`; rand-engine does not own Spark writing.
