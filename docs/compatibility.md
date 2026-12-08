---
description: Supported Python, pandas, pyarrow, NumPy and Spark bounds, what SparkGenerator refuses, the 0.7 to 0.8 migration, and fixes for common errors.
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
ordinary Spark columns remain unseeded.

`SparkGenerator` accepts ordinary methods, stateless keys, and `digit_string` lengths through
15. It refuses `uint64`, inclusive integer domains wider than `2**53`, NumPy-only
distributions such as `poisson`, and modifiers such as `null_rate`. The four correlated
methods `choice_map`, `weighted_choice_map`, `choice_levels`, and `compose`
are refused too: Spark raises `SpecValidationError` and points at `DataGenerator`. See the
[Spark method table](2_SPARK_GENERATOR.md#methods) for the supported surface rather than
copying an exhaustive grammar into a job.

`digit_string` accepts an integer `length` from 1 through 18 in `DataGenerator`; invalid
lengths fail validation before generation. SQLite is one batch output table through
`write.format("sqlite")`; it is not a database lookup or a production database integration.
See [Writing files](3_WRITING_FILES.md#sqlite-table-sink) for its table, append and overwrite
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

For new work, use the CLI starters and rendered reference: `rand-engine list` shows six
starters, of which five are runnable Python tutorials; `rand-engine get-started agent --out
PROJECT` writes an opt-in project context in 0.8.0. Spark `pk` and `fk` definitions now work
through the shared stateless key path. SQLite output is available through the batch writer,
and normalized stream microbatches convert to pandas records that retain their public Python values.
Read the [changelog](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CHANGELOG.md)
for the complete version history, including the distinct 0.7 migration changes.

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

1.0 newly refuses these specs, which 0.8 accepted:

- A number 0.8 did not look at. On `normal`, a `mean` or `std` that is `nan` or `inf`, or a
  `mean` too large for a float such as `10**400`, with code `out_of_domain`.
- A modifier where the column cannot carry it. `null_rate` inside a `compose` part gets code
  `unknown_param`; `anomaly_values` on a `pk` column gets code `key_rule`.
- A column name that is neither text nor an integer, such as the tuple `("a",)`, with code
  `wrong_type`.
- On Spark, a key Spark never read and two names with the same text. The `cols` key gets code
  `unknown_param`, and its `fix` names `DataGenerator`; the keys `1` and `"1"` get code
  `duplicate_output`.

The seed contract changes once in 1.0. Each column draws from its own random streams, keyed by
its spec key, so a column's values do not change when another column is added, inserted or
reordered. Renaming a column changes its seeded values, because its key changes. Every seeded
`DataGenerator` value changes once, including nulls, anomalies, writer output and `stream_dict`
output, except `pk` and `fk` values and `constant`, which are byte-identical to 0.8 for the same
seed. A seed gives different values in 1.0 than in 0.8, so regenerate any seeded snapshot once.
`SparkGenerator` and unseeded output behave as in 0.8, and ordinary Spark columns stay unseeded.

Chunked generation is invariant for these methods: `integer`, `digit_string`, `float`, `normal`,
`boolean`, `choice`, `weighted_choice`, `epoch_seconds`, `date_text`, `exponential`, `lognormal`,
`constant` and `uuid4`, and for a column with `null_rate` and `anomaly_rate`. Ten `get_df` calls
of 100 rows on one generator equal one call of 1000 rows on a fresh generator with the same seed,
and files written with `maxRowsPerBatch` read back equal to `get_df`. The guarantee does not cover
`poisson`, `zipf`, `choice_map`, `weighted_choice_map`, `choice_levels` or `compose`.

## Recover from common symptoms

| Symptom | Cause | Recovery |
| --- | --- | --- |
| `faker` cannot be imported | Faker is optional. | Install `pip install "rand-engine[faker]"`, then rebuild the pool with `RandSpecs.faker_pool`. |
| Spark cannot start or Java is missing | Spark and its JDK are supplied by the caller. | Install/configure PySpark and a compatible Java runtime; use Java 17 for the tested setup, or use `DataGenerator` for a pandas path. |
| A Spark spec raises `SpecValidationError` | The method or boundary is unsupported by Spark. | Use the [Spark table](2_SPARK_GENERATOR.md#methods); generate the unsupported portion with `DataGenerator` and create a Spark DataFrame when that suits the workload. |
| A RandSpec is invalid | Construction validates the whole spec. | Read every reported item and its corrected example, fix the spec, then construct a new generator. |
| A starter target already exists | Starters create files exclusively to protect project work. | Keep the existing file, choose a different `--out` directory, or review and merge the starter manually. |
