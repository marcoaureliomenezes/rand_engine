---
description: What rand-engine 1.x keeps - public names, spec grammar, command line, error codes and seeded values - and what it does not promise.
---
# What 1.0 keeps

This page is the promise of version 1.0. Every 1.x release will keep what is listed here.

## Public names

You will be able to import each of these from `rand_engine`:

- `DataGenerator`
- `SparkGenerator`
- `RandSpecs`
- `RandSpec`
- `RandEngineError`
- `SpecValidationError`

Their public methods and arguments will stay, and so will those of the writers that `write` and
`writeStream` return. The [Reference](reference.md) and [Writing files](writing-files.md#returned-writer-reference)
pages show them.

## Spec grammar

Every method, parameter and column key of 1.0 will keep its name, meaning and default. So will the dataset
document, `{"tables": ...}`. The `randspec.schema.json` file inside the package will describe this grammar.

## Command line

`rand-engine` will keep the commands `list`, `get-started`, `generate` and `benchmark`, their options and
the starter names. It will exit with 0 when it worked, 1 when it refuses a file or a write, and 2 when the
command line is wrong. The text it prints may change.

## Errors

The errors the library raises on purpose will be `RandEngineError`. A wrong value given to a public call
raises it too. A refused spec raises `SpecValidationError`, which is a `RandEngineError`. Its `.errors`
holds one record for each problem, with `column`, `path`, `code`, `message`, `fix` and `did_you_mean`.

An error from your own callable spec, callable size or `transformers()` function reaches you as it is.

## Error codes

These codes will keep their meaning. A later release may add codes. The [errors page](errors.md) explains each one.

`not_a_dict`, `empty_spec`, `missing_method`, `unknown_method`, `unknown_key`, `unknown_param`, `renamed`,
`legacy_kwargs`, `missing_param`, `wrong_type`, `out_of_domain`, `cols_required`, `cols_count`,
`duplicate_output`, `key_rule`, `apply_invalid`, `cannot_generate`, `stream_collision`

## Same seed, same values

On `DataGenerator`, the same spec, seed, size and NumPy version will give the same values. This holds for
every 1.x release, when a new generator gets the same calls in the same order.

The limits:

- Without a seed, each run gives other values.
- The `timestamp_created` field of `stream_dict` comes from the clock.
- Your own functions must give the same results for the same input.
- A Faker pool also depends on your Faker version.
- `zipf`, and `compose` with two or more random parts, can give other values when the output is made in
  pieces: by `write`, `writeStream` or `stream_dict` above `max_memory`, or with `maxRowsPerBatch`.
  Another release may cut the pieces at other sizes.
- Above `max_memory`, your `apply` and `transformers()` functions are called differently. See
  [Memory budget and chunks](writing-files.md#memory-budget-and-chunks).
- On `SparkGenerator`, the seed covers `pk` and `fk` columns only.

## What is not promised

- The text of an error message, `fix` included.
- Names that start with an underscore.
- Equal values between NumPy versions.

## How a name is retired

A name on this page is removed only in a new major version, such as 2.0. The
[changelog](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CHANGELOG.md) names what replaces it.
