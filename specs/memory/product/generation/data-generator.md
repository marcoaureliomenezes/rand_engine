---
slug: data-generator
title: DataGenerator
tldr: "The pandas generator builds a RandSpec or a dataset table, proves one row per column, seeds each column apart, and returns DataFrames, files or streams."
summary: "DataGenerator(spec, seed) is the pandas composition root, and DataGenerator.from_dataset(dataset, table, seed) builds one table of a dataset with the table's rows and its own seed; construction refuses a spec that validates but cannot generate one row; size, resolved by one decider, and transformers feed get_df, stream_dict, write and writeStream, with four NumPy streams per column keyed by the seed and the column name, a fixed column-to-modifier order, continuous key offsets and one normalized pandas record path that preserves public Python values."
tags: [pandas, numpy, generator, dataframe]
sources:
  - rand_engine/main/data_generator.py
  - rand_engine/main/_rand_generator.py
  - rand_engine/utils/stream_handler.py
---

## Role

- The NumPy-first composition root: it returns pandas DataFrames and record dicts, while the file writers provide the built-in sinks ([[writers-and-streaming]]).
- A user can build a small value pool with `RandSpecs.faker_pool` and pass it as a `choice` column; Faker is optional and never called during generation ([[templates-and-examples]]).

## Construction and randomness

- `DataGenerator(random_spec, seed=None)` accepts a RandSpec dict or a zero-argument callable and validates its current value at construction with the engine `check(spec, "numpy")`, raising `SpecValidationError` with every record ([[rand-spec-grammar]]). Its `random_spec` annotation is `Callable[[], RandSpec] | RandSpec | Callable[[], dict] | dict`, so a plain dict type-checks.
- `DataGenerator.from_dataset(dataset, table, seed=None)`, a classmethod, checks the whole dataset document (`SpecValidationError` with every record, before any row), raises `RandEngineError` for a table the document lacks, compiles the table's columns with each fk reference resolved, and builds the generator seeded with `table_seed(seed, table)` ([[rand-spec-grammar]], [[pk-fk-constraints]]). Its `get_df` and its writers yield exactly the table's `rows`, and `size(n)` raises `RandEngineError`, on a referenced parent and on a child alike. A table's `pk` values equal a constructor's for the same columns; its ordinary columns differ from the same spec given to `DataGenerator(spec, seed)`. Both construction paths pass one setup, which runs the one-row check below.
- After validation, construction generates one row of every column through its method on a private generator that the instance's seed and key seed never feed, then applies the column's modifiers unless the column has `apply`; no transformer runs. Each column that cannot generate gives one `cannot_generate` record naming the column, its message the error's text (the cause's, when the failure wraps one), its `fix` the one that cause carries — the anomaly values that cannot keep the dtype, an `fk` child with no eligible parent — else `None`, and the records raise together as `SpecValidationError`.
- Anomaly values must keep their column's dtype, judged twice. At construction, a column without `apply` is judged on its method's dtype by that one-row check (`cannot_generate`); global transformers are set after construction, so anomaly values that fit only after a global transformer changes the dtype are refused there. At generation, modifiers run after the embedded and global transformers, and anomaly values the transformed column cannot keep raise `RandEngineError`, for any column.
- Each column draws from its own four `numpy.random.Generator` streams — values, null mask, anomaly mask, anomaly pick — spawned from `SeedSequence([root entropy, crc32(key bytes)])`, where the root is `SeedSequence(seed)` and the key bytes are the column name's UTF-8 text for a `str`, else the byte `0xFF` then the UTF-8 text of `str(key)`; one function, `stream_key`, decides these bytes and the validator's collision check, which refuses two names whose crc32 is equal (`stream_collision`). The streams are created once per column and persist across `get_df`, stream and writer calls; a `cols` column is keyed by its spec key, never an output name. Generation never reads or resets NumPy's global random state.
- A column's seeded values do not change when another column is appended, inserted, removed or reordered, or when `null_rate` is added to it or to another column; renaming a column changes its values.
- Chunk invariance: for `integer`, `digit_string`, `float`, `normal`, `boolean`, `poisson`, `choice`, `weighted_choice`, `epoch_seconds`, `date_text`, `date`, `timestamp`, `decimal`, `exponential`, `lognormal`, `constant` and `uuid4`, with or without `null_rate` and `anomaly_rate`, ten `get_df` calls of 100 rows on one generator equal one call of 1000 rows on a fresh generator with the same seed, and `maxRowsPerBatch` files read back equal `get_df`. `zipf` and the four correlated methods are outside this guarantee.
- The key seed is `generate_state(1)` of the root sequence; the values of `pk`, `fk` and `constant` do not depend on the column streams ([[pk-fk-constraints]]). A constructor's spec holds no `fk`: an fk is refused outside a dataset.
- A callable spec is evaluated once for each `get_df`, each stream microbatch and each final file of a batch save; each evaluation is validated, and an invalid value raises `SpecValidationError` before any row. The one-row check runs only at construction.

## Builder and pipeline

- `.size(n)` sets the row count; `n` may be a callable evaluated by the output operation. `.size` checks nothing: one decider, `resolve_size`, judges the value when an output operation resolves it — `get_df`, `stream_dict`, both writers and `SparkGenerator.get_df` alike.
- An unset size raises `RandEngineError` `No size set: call .size(n) with an int or a callable returning one.`; a value, or a callable's return, that is not a non-negative integer (a bool included; a NumPy integer passes) raises `RandEngineError` `size must be a non-negative integer, got <value>`, before any row. `size(0)` gives an empty frame.
- `.transformers([fn, ...])` sets DataFrame transformers; a global transformer that returns anything but a DataFrame of the same row count raises `RandEngineError`.
- A frame is built in a fixed order: each column through the NumPy method map, its arguments from the catalog's `call_args`; per-column `apply` functions; global transformers; the `anomaly_rate` write; the `null_rate` mask, which wins on a shared row ([[generation-methods]]).
- `pk` and `fk` receive the row offset, key seed and column name ([[pk-fk-constraints]]).
- Modifier draws come from the column's null-mask, anomaly-mask and anomaly-pick streams after every column is built; an absent modifier or one with rate 0 consumes no draw.
- The generator never removes or mutates a key in the caller's spec.

## Outputs

- `.get_df()` returns one DataFrame and begins key row indexes at zero on every call.
- `.stream_dict(min_throughput, max_throughput)` yields records forever; each microbatch advances the key row offset, `date`, `timestamp` and `decimal` columns become their one text form ([[writers-and-streaming]]), other datetime columns become strings, nulls become Python `None` and each record gains `timestamp_created`.
- After datetime and missing-value normalization, every microbatch converts through pandas records, preserving scalar, nested, mixed, custom and extension values, non-string labels, exact Python types and key order.
- `.write` and `.writeStream` bind the same generator pipeline to the file writers; one batch save distributes its total size across file parts, while stream microbatches each use the configured size ([[writers-and-streaming]]).
