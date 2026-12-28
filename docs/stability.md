---
description: What rand-engine 1.x keeps - public names, spec grammar, command line, error codes and seeded values - and what it does not promise.
---
# What 1.x keeps

This page is the promise of version 1.0. Every 1.x release keeps what is listed here.

## Public names

You can import each of these from `rand_engine`:

- `DataGenerator`
- `SparkGenerator`
- `RandSpecs`
- `RandSpec`
- `RandEngineError`
- `SpecValidationError`

Their public methods, arguments and defaults stay, and so do those of the writers that `write` and
`writeStream` return, writer options included. The [Reference](reference.md) and
[Writing files](writing-files.md#returned-writer-reference) pages show them, and the
[writer contract](writing-files.md#writer-contract) lists the writer options.

## Spec grammar

Every method, parameter and column key of 1.0 keeps its name, meaning and default. So does the dataset
document, `{"tables": ...}`. The `randspec.schema.json` file inside the package describes this grammar.

## Spec types

`rand_engine.randspec_types` holds a typed dictionary for each method, and two for a dataset document.
1.x keeps these names. They are typing aids for an editor or a type checker: nothing is checked at run
time by them.

- `IntegerSpec`
- `FloatSpec`
- `NormalSpec`
- `BooleanSpec`
- `DigitStringSpec`
- `EpochSecondsSpec`
- `ExponentialSpec`
- `LognormalSpec`
- `PoissonSpec`
- `ZipfSpec`
- `ConstantSpec`
- `Uuid4Spec`
- `ChoiceSpec`
- `WeightedChoiceSpec`
- `DateTextSpec`
- `DateSpec`
- `TimestampSpec`
- `DecimalSpec`
- `ChoiceMapSpec`
- `WeightedChoiceMapSpec`
- `ChoiceLevelsSpec`
- `ComposeSpec`
- `PkSpec`
- `FkSpec`
- `TableSpec`
- `DatasetSpec`

## Command line

`rand-engine` keeps the commands `list`, `get-started`, `generate` and `benchmark`, their options with
their defaults, and the starter names. It exits with 0 when it worked, 1 when it refuses your input or
a write, and 2 when the command line is wrong. The text it prints may change.

## Errors

A wrong argument, or a column value that a writer cannot write, raises `RandEngineError`. So do the
other errors the library raises on purpose. A refused spec raises `SpecValidationError`, which is a
`RandEngineError`. Its `.errors` holds one record for each problem, with `column`, `path`, `code`,
`message`, `fix` and `did_you_mean`.

These reach you as they are:

- an error from your own code: a `transformers()` function, a callable spec or size, or a method of an
  object you pass;
- Python's `TypeError` for a missing or unknown argument;
- what the system refuses while a CSV, JSON or Parquet file is being written, such as a full disk;
- running out of memory.

## Error codes

These codes keep their meaning. A later release may add codes. The [errors page](errors.md) explains each one.

`not_a_dict`, `empty_spec`, `missing_method`, `unknown_method`, `unknown_key`, `unknown_param`, `renamed`,
`legacy_kwargs`, `missing_param`, `wrong_type`, `out_of_domain`, `cols_required`, `cols_count`,
`duplicate_output`, `key_rule`, `apply_invalid`, `cannot_generate`, `stream_collision`

## Same seed, same values

On `DataGenerator`, the same spec, seed, size and NumPy version give the same values. This holds across
1.x releases, when a new generator gets the same calls in the same order.

The limits:

- Without a seed, the values are not promised to repeat from one run to the next.
- The `timestamp_created` field of `stream_dict` comes from the clock.
- Your own functions must give the same results for the same input.
- A Faker pool also depends on your Faker version.
- `zipf`, and `compose` with two or more random parts, can give other values when the output is made in
  pieces: by `write`, `writeStream` or `stream_dict` above `max_memory`, or with `numFiles` or `maxRowsPerBatch`.
  Another release may cut the pieces at other sizes.
- Above 100,000 rows in one `get_df` call, file or microbatch, your `apply` functions can get 100 extra rows,
  even within `max_memory`. `plan()` calls them on 100 rows at any size.
- Above `max_memory`, `write`, `writeStream` and `stream_dict` call your `transformers()` functions once per chunk.
  `write` also calls them once per file with `numFiles` and once per batch with `maxRowsPerBatch`, even within
  `max_memory`. See [Memory budget and chunks](writing-files.md#memory-budget-and-chunks).
- On `SparkGenerator`, the seed covers `pk` and `fk` columns only.

## What is not promised

- The text of an error message, `fix` included.
- Names that start with an underscore.
- Equal values between NumPy versions.
- Module paths, such as `rand_engine.validators.exceptions`: import the public names from `rand_engine`.
  The one exception is `rand_engine.randspec_types`, for the [spec types](#spec-types).
- The last digits of a float on another operating system or processor.
- The columns and values inside a ready-made spec, such as `RandSpecs.customers()`.
- The lowest Python, NumPy, pandas and pyarrow versions.
- That a value refused today stays refused.

## How a name is retired

A name on this page is removed only in a new major version, such as 2.0. The
[changelog](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CHANGELOG.md) names what replaces it.
