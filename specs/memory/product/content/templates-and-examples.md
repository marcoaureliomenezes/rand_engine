---
slug: templates-and-examples
title: Templates and examples
tldr: "Ready RandSpecs (ten cross-engine, ten pandas-only), a UTC WebServerLogs template, and Faker-pool and Arrow-schema spec builders."
summary: "Prebuilt specs a user runs without writing a grammar — CommonRandSpecs is exported as RandSpecs and runs on both generators; AdvancedRandSpecs demonstrates correlated pandas methods; WebServerLogs assembles Apache common log lines in UTC; faker_pool and from_schema return plain flat RandSpec fragments from Faker or Arrow field metadata."
tags: [templates, examples, rand-specs, faker, arrow]
sources:
  - rand_engine/examples/**
  - rand_engine/templates/**
---

## Example specs

- `CommonRandSpecs` (`RandSpecs` in the public API) supplies `customers`, `products`, `orders`, `transactions`, `employees`, `sensors`, `users`, `events`, `sales` and `devices`; each uses common methods and runs on both generators ([[data-generator]], [[spark-generator]]).
- `AdvancedRandSpecs` supplies ten pandas-oriented examples using correlated methods such as maps and patterns ([[generation-methods]]).
- Each example is a classmethod returning a fresh flat RandSpec dict that passes the engine's check ([[rand-spec-grammar]]).

## Spec builders

- `RandSpecs.faker_pool(provider, locale="en_US", pool_size=100, seed=None)` returns one `choice` column, `{"method": "choice", "values": [...]}`, holding `pool_size` values drawn from a local Faker instance; the same arguments with a `seed` give an equal pool, and no global random state changes. Generation samples that fixed pool through the generator's own random stream, so no Faker call happens at generation time.
- `faker_pool` raises `RandEngineError` for a missing Faker install (the optional extra `rand-engine[faker]`), an unknown provider or locale, a `pool_size` that is not a positive integer, a `seed` that is not `None` or a whole number from 0, a `locale` that is not `None`, a locale name or a list, tuple or dict of names, or non-scalar provider output.
- `RandSpecs.from_schema(schema, overrides=None)` accepts only a `pyarrow.Schema` and builds a validated flat RandSpec from field types; it reads no data and infers nothing from names. It raises one `SpecValidationError` with every record: a schema that is not a `pyarrow.Schema`, overrides or an override that is not a dict (`not_a_dict`), duplicate fields (`duplicate_output`), an override naming no field (`unknown_key`, with `did_you_mean`), a type with no default recipe and no override carrying `method` (`missing_method`), then the engine's own records for the result. The schema and overrides are never mutated.

| Arrow type | generated column |
|---|---|
| `bool` | `boolean` at `true_rate` 0.5 |
| signed and unsigned integers | `integer` from 0 to 100 with the matching `int_type` |
| floating point | `float` from 0 to 1, two decimals |
| `string`, `large_string` | `uuid4` |
| `date32`, `date64` | `date` spanning years 2000 to 2030 |
| `timestamp`, any unit, with or without a zone | `timestamp` over the same range, `timestamp[us, tz=UTC]` |
| `decimal32`, `decimal64`, `decimal128` with scale 0 to 18 | `decimal` at that `scale`, `min` 0, `max` `min(1000, (10**min(p, 15) - 1) / 10**scale)`; the precision follows the bounds |
| `null` | `constant` of `None` |

- Every other type (`decimal256`, a decimal scale outside 0 to 18, binary, time, duration, interval, nested, dictionary, extension) has no default and needs a complete override carrying `method`.
- Overrides are flat, like a column: an override with `method` replaces the whole column; one without it keeps the default recipe and replaces each parameter or column key it supplies (`{"id": {"max": 9}}` sets `max`); a `date_format` on a `date` or `timestamp` field reads only `start` and `end`, so it shapes no output. Nullability adds no null rate.

## Templates

- `WebServerLogs.metadata()` returns the flat columns for an Apache common log entry; the timestamp column's `apply` function renders UTC and the final line carries `+0000`.
- `WebServerLogs.transformers()` joins those columns and returns only `log_entry`.
- `rand_engine.templates` re-exports `RandSpecs`; its package docstring marks that import deprecated in favour of `from rand_engine import RandSpecs`.
