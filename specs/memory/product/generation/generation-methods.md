---
slug: generation-methods
title: Generation methods
tldr: "Thirteen common methods run on pandas and Spark; pk/fk share one indexed authority; distributions, correlated methods, constants and modifiers are pandas-only."
summary: "NPCore and PyCore provide the NumPy generator's method map, keyed by the catalog's method names, and every all-text column they generate is string[pyarrow] with pd.NA nulls; SparkCore supplies native expressions for the thirteen common methods. One alias sampler, one uniform number per row, draws the weighted and table-sampled methods; date, timestamp and decimal are native Arrow columns. Pandas and Spark both call Keys for deterministic pk/fk values, while extra distributions, the four correlated methods, constants and modifiers remain pandas-only."
tags: [methods, numpy, spark, correlation, distributions, modifiers]
sources:
  - rand_engine/core/**
  - rand_engine/main/_rand_generator.py
  - rand_engine/validators/catalog.py
---

## Common methods

| method | main parameters | produces |
|---|---|---|
| `integer` | `min`, `max`, `int_type` | inclusive random integers |
| `digit_string` | `length` (1 to 18; at most 15 on Spark) | zero-padded numeric strings of `length` digits |
| `float` | `min`, `max`, `decimals` | uniform values on the decimal grid, inside `[min, max]` |
| `normal` | `mean`, `std`, `decimals` | rounded normal values |
| `boolean` | `true_rate` | booleans at the requested probability |
| `choice` | list `values` | uniform choices |
| `weighted_choice` | value-to-weight dict `weights` (relative `int` or `float` weights) | weighted choices |
| `epoch_seconds` | `start`, `end`, `date_format` | UTC epoch seconds |
| `date_text` | `start`, `end`, `date_format` | UTC date strings using `%Y %m %d %H %M %S %f` |
| `date` | `start`, `end`, `date_format` | the UTC day of the `epoch_seconds` draw, `date32` |
| `timestamp` | `start`, `end`, `date_format` | the instant of the `epoch_seconds` draw, whole seconds, `timestamp[us, UTC]` |
| `decimal` | `min`, `max`, `scale` (0 to 18, default 2) | exact decimals on the `10^-scale` lattice, `decimal128(precision, scale)` |
| `uuid4` | none | RFC 4122 version-4 UUID strings |

- The catalog maps each public parameter name to the core function's argument (`true_rate` to `true_prob`, `values` and `weights` to `distincts`, for example); the core functions keep their own argument names ([[rand-spec-grammar]]).
- `epoch_seconds`, `date_text`, `date` and `timestamp` draw over the whole `[start, end)` before, across or after 1970; epoch seconds before 1970 are negative. Both engines parse each bound through one shared decider — under `date_format`, else, or when the format cannot be compiled, as `%Y-%m-%d` — and turn the two bounds into epoch seconds through one shared `epoch_seconds`; a bound that carries a timezone is refused at validation ([[rand-spec-grammar]]).
- On pandas these methods draw from the column's values stream ([[data-generator]]). `uuid4`, `digit_string` and `date_text` build their text as fixed-width Arrow rows from those draws. `date_text` splits its format into runs of date and of time directives, renders each run once per distinct day or second of day and gathers the rows, and formats every row directly when the distinct keys outnumber the rows; a directive may repeat (`%Y %Y`), and an empty `date_format` gives the empty text. At size 0, `uuid4` and `digit_string` return an empty Arrow text column.
- A column whose generated values are all text — `digit_string`, `date_text`, `uuid4`, and `choice`, `weighted_choice` or `constant` with text values — is `string[pyarrow]` (`pd.ArrowDtype(pa.string())`) on every pandas; numeric and boolean columns keep the NumPy dtypes the methods return; a datetime column takes the unit the installed pandas gives Python datetimes, `ns` on pandas 2 and `us` on pandas 3. `date` is `date32[day][pyarrow]`, `timestamp` `timestamp[us, tz=UTC][pyarrow]` and `decimal` `decimal128(precision, scale)[pyarrow]` on every pandas; CSV, JSON lines, SQLite and `stream_dict` write them in one text form ([[writers-and-streaming]]).
- On Spark they are native `SparkCore` expressions; an explicit Spark seed affects key columns only, not these ordinary methods. A Spark `choice` or `weighted_choice` column takes the type Spark infers for its pool, a text pool keeping `None` as null; the pools Spark accepts and refuses are listed in [[spark-generator]].
- `integer` defaults to `int32` on both engines; its bounds must fit `int_type`. `int8`, `uint8`, `int16` and `uint16` draw at `int32` and cast, so their seeded values do not depend on how rows are split.

## Weights

- A `weighted_choice` weight, and the weight of each `[value, weight]` pair of `weighted_choice_map`, is an `int` or a `float`, never a `bool`, that converts to a finite float64 and is not negative; at least one is positive (in every pool of the map), and the float64 sum of the weights is finite (for the map, over its well-formed pairs across its pools). Weights are relative: the sampler normalises them.
- One alias sampler draws one uniform number per row for `weighted_choice`, `weighted_choice_map`, `poisson` and `zipf`; no engine builds a list of sum(weights) items, so a weight of 10^9 costs what a weight of 1 does. A value with weight 0 is not in the pool: it is never drawn and the column type comes from the drawable values. On Spark, `weighted_choice` draws one `rand()` per row against the cumulative thresholds of the positive weights.

## Decimal rules

- `decimal` takes number bounds `min` and `max` and an int `scale` from 0 to 18. A value is `k * 10^-scale`, with `k` uniform over the integers between the bounds rounded inward from their shortest decimal text, both ends inclusive; no float is computed on the way.
- The precision is derived: the digits of the lattice integer of larger magnitude, at least `scale`; a precision above 18, an empty lattice and `min` above `max` are refused at validation. On Spark the lattice holds at most 2^53 values.

## Float rules

- One predicate decides `decimals`: an `int` with absolute value at most 308. `exponential` and `lognormal` additionally need `decimals >= 0`; `float` and `normal` accept negative decimals.
- `float` draws a uniform integer on the grid `ceil(min*10^d)..floor(max*10^d)` and divides by `10^d`, so every value lies inside the bounds and both representable ends can occur. An empty grid or a span that overflows float64 is refused. Values are float64: an integer bound a double cannot hold comes out as the nearest double.
- A grid with more than 2^53 steps, or a grid end (bound times 10^`decimals`) outside `int64`, is drawn uniformly in `[min, max]` on pandas and Spark alike; rounding at that precision changes nothing.
- Rounding never turns a finite draw into infinity; a draw that is infinite itself, at a distribution's float64 limit, is returned as drawn.
- Spark float methods compute on the float form of their parameters, so Python ints beyond `int64` never reach a Spark expression.

## NumPy-only methods

- `exponential(scale=1.0, decimals=2)` and `lognormal(mean=0.0, std=1.0, decimals=2)` return rounded `float64`; `scale` is finite and positive, `std` finite and non-negative.
- `poisson(mean=1.0)` and `zipf(exponent=2.0)` return `int64` from alias tables drawn by the one alias sampler; `mean` lies in `[0, 10^6]` and `exponent` is finite and greater than 1. Zipf values beyond the table are drawn exactly from the tail, up to `int64`.
- `constant(value)` repeats a declared scalar (`None`, bool, int, float, str, bytes, date, datetime, Decimal) and consumes no random draw; a non-null value keeps its natural pandas dtype, `string[pyarrow]` for text, and `None` gives an object column of nulls. The declared Arrow type of a datetime value is the one the pandas -> Arrow conversion writes, so an empty file's schema equals a populated one's.
- `choice_map` and `weighted_choice_map` return a category column and a value column drawn as one row from `map`; every pool must be non-empty.
- `choice_levels` returns the category column followed by one column per declared level; `cols` therefore has exactly levels plus one names.
- A map-family level whose values are all text is `string[pyarrow]`; a level that mixes text with other values, `None` included, is an `object` column holding its Python values, so `None` stays `None`; any other level keeps pandas' inference.
- `compose` fills each `slot` character of `pattern`, in order, from its `parts`, flat columns of ordinary NumPy methods, and returns `string[pyarrow]` text; a pattern with no slot and no parts repeats its literal.

## Key methods

- `pk` emits unique sequence or permuted keys; `fk`, a column of a dataset table, rebuilds a parent key selected from the table's key seed, the column, its resolved parent definition and size, and the row index. Both run through the same indexed `Keys` authority on pandas and Spark; `fk.born_before` can restrict each child to parents whose derived event time is not later ([[pk-fk-constraints]]).

## Modifiers

- `null_rate` and `anomaly_rate` with `anomaly_values` are sibling column keys on ordinary pandas columns. Which keys a method refuses is catalog data: `date`, `timestamp`, `decimal` and an `fk` take `null_rate` and refuse the anomaly keys (an `fk` takes it only in `DataGenerator.from_dataset`); a `pk`, a correlated column, a `compose` part and every Spark column refuse all three with `unknown_param` ([[rand-spec-grammar]], [[pk-fk-constraints]]).
- Rates are independent per-row probabilities in `[0, 1]`, not exact counts. A positive `anomaly_rate` replaces rows with a uniform pick from the non-empty scalar list `anomaly_values`; the null mask runs last and wins on a shared row.
- Each modifier draws from its own stream of the column (null mask, anomaly mask, anomaly pick); a rate of 0, or an absent key, consumes no random draw; a seeded configuration reproduces its masks and values whatever the batch split ([[data-generator]]).
- Anomaly values must keep the column's dtype, judged at construction and again at generation after the transformers ([[data-generator]]). The write lands in a private copy of the column, never in the caller's or a sibling column's memory.
- Nulls keep the column's logical type: width-matched pandas nullable integers, nullable boolean, `NaN` for floats, `NaT` for datetimes, `pd.NA` for text, whose column stays `string[pyarrow]`, `pd.NA` in the Arrow-typed `date`, `timestamp` and `decimal` columns, and `None` for objects.

## Dispatch

- The NumPy engine has one method-name-to-callable map, `_py_core.METHODS`, keyed by the catalog's method names and shared by columns and `compose` parts.
- `RandGenerator` binds each column's values stream to ordinary methods, binds row/key context to `pk` and `fk`, passes the catalog's `call_args` of the flat column, and applies the modifiers.
- One `RandGenerator` decider makes each generated column `string[pyarrow]` when its values are all text, `pk` and `fk` with a text `format` included; an `apply` function runs on a plain-object view of the column, so its output takes the dtype the installed pandas infers from the returned Python values: a `pd.Timestamp` result is a datetime column, and on pandas 3 a `str` result is pandas `str` dtype, with `str` subclasses turned into plain `str`.
