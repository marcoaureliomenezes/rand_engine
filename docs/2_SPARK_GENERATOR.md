---
description: SparkGenerator guide with the call table, the supported and refused method table, mixed-type pools, digit_string and integer width limits, and key columns.
---
# SparkGenerator — Spark DataFrames from a RandSpec

One spec runs on a laptop with `DataGenerator` and on Databricks with `SparkGenerator`. On Spark,
dbldatagen is faster: 0.516 s against 1.341 s at 1M rows (one CI run, three samples, medians; run
39153239357, see [comparison.md](comparison.md)).

`SparkGenerator` builds ordinary columns with native Spark expressions over `spark.range(size)`.
For `pk` and `fk`, it passes source row indexes to the same stateless key authority as
`DataGenerator` through a key-only `mapInPandas` adapter. PySpark is not a dependency of
`rand-engine`: bring your own session. CI runs the
Spark tests on Linux, macOS and Windows with Python 3.11–3.14; the Windows Spark skip applies from Python 3.12.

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

<!-- derived-from: spark-generator sha256:c7ce7555b0bc -->

| Call | Does |
|---|---|
| `SparkGenerator(spark, F, random_spec, seed=None)` | validates the spec at once (`SpecValidationError`); 0.8's `metadata` keyword is gone, see [compatibility](compatibility.md#breaking-and-seeded-value-changes) |
| `.size(n)` | rows to generate: a non-negative integer, or a callable returning one, called once per `get_df` |
| `.get_df()` | a Spark DataFrame; the `spark.range` `id` column is dropped unless the spec names `id` |

`seed` applies to `pk` and `fk` only; ordinary Spark methods, `date`, `timestamp` and `decimal` included, remain unseeded. There is no
`.transformers` or `.write`: use Spark's own `withColumn` and `df.write`.

## Methods

<!-- derived-from: spark-generator sha256:c7ce7555b0bc -->
<!-- derived-from: generation-methods sha256:882f79034f7d -->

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

The accepted ordinary methods take the same parameters as [1_DATA_GENERATOR.md](1_DATA_GENERATOR.md).
`pk` and `fk` use the same stateless definitions as `DataGenerator`; a Spark `seed` affects those
key columns only. A `date_text` `date_format` is limited to `%Y %m %d %H %M %S %f`, as on the NumPy
engine. The five NumPy-only distributions/constants, and `null_rate` / `anomaly_rate`, are refused.
`DataGenerator` refuses a mixed `choice` pool; Spark accepts these: `["x", None]` gives text
and null; `[1, 2.5]` gives doubles; `[1, "x"]` and `[True, "x"]` give text (`"1"`, `"true"`);
`["x", 1, 2.5]` gives text. Ints with `None` give a double column: null with Arrow on, NaN with
Arrow off. Construction refuses, naming the column: container values, a pool
with no inferable value, kinds Spark cannot merge in order (`[1, True]`, `[1, 2.5, "x"]`), date,
timestamp or binary beside text, and integers outside int64 in a numeric pool.
A column carrying `cols`, `apply`, `null_rate`, `anomaly_rate` or `anomaly_values` is also refused (`unknown_param`; use `DataGenerator`).
Spark accepts `digit_string` only through length 15, refuses `uint64`, and refuses integer domains
whose inclusive width exceeds 2**53 because it uses an exact double carrier for those bounds.
`integer` without `int_type` is int32 on Spark, as on NumPy; `"int_type": "int64"` gives a 64-bit
column. A range past int32 without `int_type` is refused with `out_of_domain`.

`date`, `timestamp` and `decimal` run on Spark as `DateType`, `TimestampType` and `DecimalType(p, s)`,
with the precision rule of [DataGenerator](1_DATA_GENERATOR.md). They take no `null_rate` and no
anomaly keys on Spark: each refusal is `unknown_param`; for `null_rate` the fix is `use DataGenerator for null_rate`, and for each anomaly key it is `remove anomaly_rate` or `remove anomaly_values`.
With Arrow on or off the schema is the same. `toPandas()` gives a `date` column of `datetime.date`
objects and a `decimal` column of `Decimal` objects (both dtype `object`), and a `timestamp` column
of naive `datetime64` values in the session time zone: a UTC instant of `03:04:06` shows as
`00:04:06` on an `America/Sao_Paulo` session and as `03:04:06` on a UTC one. The dtype is
`datetime64[ns]` with Arrow off and `datetime64[us]` with Arrow on.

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

<!-- derived-from: spark-generator sha256:c7ce7555b0bc -->

Use Spark's own `df.write`; rand-engine does not own Spark writing.
