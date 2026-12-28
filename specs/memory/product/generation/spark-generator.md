---
slug: spark-generator
title: SparkGenerator
tldr: "The Spark generator builds ordinary columns natively and stateless pk/fk columns, fk in a dataset table, through the shared indexed key authority."
summary: "SparkGenerator(spark, F, spec, seed) validates the whole spec with one engine call on the Spark overlay of the method catalog, SparkGenerator.from_dataset(spark, F, dataset, table, seed) builds one table of a dataset, names every column by its text, starts from spark.range(size), keeps ordinary generation native and computes partition-independent keys from source row indexes."
tags: [spark, pyspark, generator]
sources:
  - rand_engine/main/spark_generator.py
  - rand_engine/core/_spark_core.py
---

## Role and use

- `SparkGenerator(spark, F, random_spec, seed=None).size(n).get_df()` builds a Spark DataFrame; the generator holds the spec as `random_spec`; PySpark is supplied by the caller and is not a runtime dependency. It takes no memory budget.
- CI runs the Spark tests on PySpark 3.5 with Python 3.11 and on PySpark 4.x with Python 3.12 to 3.14, on Linux and macOS; on Windows they run with Python 3.11 and skip with Python 3.12 or later.
- On a constructor's generator, `.size(n)` takes a non-negative integer or a callable returning one, called once per `get_df`. `get_df()` resolves it through the decider `DataGenerator` uses: unset, or not a non-negative integer, it raises `RandEngineError` before any Spark work ([[data-generator]]); a size of 0 gives an empty frame.
- Construction validates the spec with one call, `check(spec, "spark")`, raising `SpecValidationError` with every record; unlike `DataGenerator`, it generates no row to check it. Each column is then named `str(key)`, key columns included. An `fk` in a constructor's spec is refused (`key_rule`, fix naming `from_dataset`), and `seed` follows the rule of `DataGenerator` ([[data-generator]]).
- `SparkGenerator.from_dataset(spark, F, dataset, table, seed=None)`, a classmethod, checks the whole document for Spark, raises `RandEngineError` for a table the document lacks or a table name that is not text, and builds the table seeded with `table_seed(seed, table)`; its `get_df` yields exactly the table's `rows`, and `size(n)` raises `RandEngineError` ([[pk-fk-constraints]], [[rand-spec-grammar]]).
- Generation starts from `spark.range(size)`, adds one column per spec entry and drops technical source-index columns. A user column named `id` or like an internal helper remains in the declared schema and order.

## Grammar and refusals

- The engine reads the same catalog for both generators; Spark's view holds only the overlay's differences, so `pk` and `fk` columns get the key rules `DataGenerator` applies ([[rand-spec-grammar]], [[generation-methods]]).
- `exponential`, `lognormal`, `poisson`, `zipf`, `constant` and the four correlated methods `choice_map`, `weighted_choice_map`, `choice_levels` and `compose` are refused with `unknown_method`; every column key but `method` — `cols`, `apply`, `null_rate`, `anomaly_rate`, `anomaly_values` — is refused with `unknown_param`; each `fix` names `DataGenerator`.
- Old names, the nested `kwargs` form and unknown keys are refused as on `DataGenerator`. Two spec keys with the same text, such as `1` and `"1"`, are `duplicate_output`; the crc32 collision of two names is not judged on Spark, which has no per-column stream.
- A `choice` pool, and the positive-weight keys of a `weighted_choice` pool, may mix value types; `DataGenerator` refuses such a `choice` pool ([[rand-spec-grammar]]). Spark accepts `['x', None]` as text and null — the in-spec way to get nulls on Spark — `[1, 2.5]` as doubles, and `[1, 'x']`, `[True, 'x']` and `['x', 1, 2.5]` as text (`'1'`, `'true'`). Integers with `None` give a double column: null with Arrow on, NaN with Arrow off.
- Construction refuses, naming the column, a pool Spark cannot write into one column unchanged: a collection of any kind as a value (a list, dict, `range` or array), no inferable value, kinds Spark cannot merge in order (`[1, True]`, `[1, 2.5, 'x']`), a date, timestamp or binary value beside text, and, in a numeric pool, an integer outside int64 (one from 2^63 to 2^64 - 1 beside a float or `None` is accepted and gives a double column); the pandas column Spark receives is built by the one builder generation uses.
- `integer` defaults `int_type` to `int32`, as on `DataGenerator`: `get_df` passes every catalog parameter default, each read from the NumPy gen's signature, under the spec's own values. It refuses `uint64` and any width `max - min + 1` above 2^53, at validation and in `SparkCore` alike, and a range past int32 with no `int_type` is `out_of_domain` with a fix naming `int_type`; `digit_string` refuses `length` above 15. Every other accepted integer domain, width 2^53 included, is exact and inclusive.

## Behaviour

- Ordinary values come from native Spark expressions and one broadcast lookup join per `choice` or `weighted_choice` column, keyed on helper columns named by a random token. No gen reads its drawn column back by name: each draw is a Column expression, so a column whose name holds a backtick or a dot generates, and a column named like one the frame holds replaces it in place, matched case-insensitively. Key-only `mapInPandas` batches call the shared indexed `Keys` methods and join by a collision-safe source index; no row-wise Python UDF, Spark hash approximation or driver parent table is used.
- `float` draws on the decimal grid inside `[min, max]`; a grid with more than 2^53 steps, or a grid end (bound times 10^`decimals`) outside `int64`, is drawn uniformly in `[min, max]` ([[generation-methods]]).
- `date_text` and `epoch_seconds` parse their bounds with the same decider as pandas, so a bound that does not parse under `date_format` is read as `%Y-%m-%d` on both engines. `date_text` translates the supported Python directives `%Y %m %d %H %M %S %f` to Spark patterns and renders UTC wall-clock text whatever the session time zone.
- `date` is a `DateType` column, the UTC day of the drawn second whatever the session time zone; `timestamp` a `TimestampType` column, the instant of the drawn whole second; `decimal` a `DecimalType(precision, scale)` column on the lattice of [[generation-methods]], drawn as an integer and scaled exactly.
- Ordinary Spark output is not seeded. An explicit `seed` derives the same key seed as `DataGenerator` and affects only `pk` and `fk`: for one dataset and seed, the key columns of `SparkGenerator.from_dataset` equal `DataGenerator.from_dataset`'s, for any partition count, and keys remain identical across non-contiguous Arrow batches. Writing is delegated to the returned DataFrame's own writer.
