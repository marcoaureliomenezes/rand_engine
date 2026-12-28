---
description: DataGenerator guide with the call table, seeds, every column method and its parameters, float, null and anomaly rules, maps, transformers, streaming.
---
# DataGenerator — pandas DataFrames from a RandSpec

`DataGenerator` turns a RandSpec (a dict, or a callable returning one) into a pandas DataFrame,
an infinite stream of dicts, files, or one SQLite output table. Every Python block in this guide runs in CI, in order.
The examples on this page build on each other: run them in order.

```python
from rand_engine import DataGenerator

spec = {
    "user_id": {"method": "digit_string", "length": 8},
    "age": {"method": "integer", "min": 18, "max": 80},
}

df = DataGenerator(spec, seed=42).size(1_000).get_df()
assert list(df.columns) == ["user_id", "age"]
assert df["age"].between(18, 80).all()
```

## API

| Call | Does |
|---|---|
| `DataGenerator(spec, seed=None, max_memory="1GB")` | validates the spec and generates one row of each column at once (`SpecValidationError`); `seed` fixes the [output](#seeds); `max_memory` is the [memory budget](#memory-budget) |
| `.size(n)` | rows per `get_df`, total rows in one batch `write`, or rows per stream microbatch; `n` may be a callable returning an int |
| `.transformers([f, ...])` | functions `DataFrame -> DataFrame`, applied in order after generation |
| `.get_df()` | one DataFrame of `size` rows |
| `.stream_dict(min_throughput=None, max_throughput=None)` | an infinite generator of dicts; a rate in records/s is drawn per microbatch of `size` rows, with one sleep after each; no limit by default |
| `.write` / `.writeStream` | file writers, see [writing-files.md](writing-files.md) |

Calling `get_df` without `.size` raises `RandEngineError`; so does a size, or a callable's return, that is not a non-negative integer.
An error inside your own callable spec or size reaches you as it is.

## Seeds

A seed fixes the output: the same spec, seed and size give the same frame. Each column draws from
its own `numpy.random.Generator` (PCG64) streams, so generators never share or reset NumPy's global state.
Calls on one generator continue its sequence; they do not repeat it.
A seed is `None` or a whole number from 0, and a NumPy integer counts. [What 1.0 keeps](stability.md#same-seed-same-values)
says when the values stay the same.

```python
a = DataGenerator(spec, seed=7).size(100).get_df()
b = DataGenerator(spec, seed=7).size(100).get_df()
assert a.equals(b)

gen = DataGenerator(spec, seed=7).size(100)
assert not gen.get_df().equals(gen.get_df())
```

## Methods

Each column is `{"method": <name>, <parameter>: <value>, ...}`: the parameters sit beside `method`. Bounds of `integer` are inclusive. A method that generates text gives a `string[pyarrow]` column (`pd.ArrowDtype(pa.string())`) whose nulls are `pd.NA`; numeric, boolean and datetime columns keep their pandas dtype. An embedded transformer's output dtype is pandas' inference of what the transformer returns.

<!-- catalog:methods:begin -->
| Method | Required parameters | Optional parameters | Column fields |
| --- | --- | --- | --- |
| `integer` | `min` (int), `max` (int) | `int_type` (text, one of int8, int16, int32, int64, uint8, uint16, uint32, uint64, default `int32`) | — |
| `float` | `min` (number), `max` (number) | `decimals` (int, -308 to 308, default `2`) | — |
| `normal` | `mean` (number), `std` (number, at least 0) | `decimals` (int, -308 to 308, default `2`) | — |
| `boolean` | — | `true_rate` (number, 0 to 1, default `0.5`) | — |
| `digit_string` | `length` (int, 1 to 18) | — | — |
| `epoch_seconds` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — |
| `exponential` | — | `scale` (number, above 0, default `1.0`), `decimals` (int, 0 to 308, default `2`) | — |
| `lognormal` | — | `mean` (number, default `0.0`), `std` (number, at least 0, default `1.0`), `decimals` (int, 0 to 308, default `2`) | — |
| `poisson` | — | `mean` (number, 0 to 1000000, default `1.0`) | — |
| `zipf` | — | `exponent` (number, above 1, default `2.0`) | — |
| `constant` | `value` (scalar) | — | — |
| `uuid4` | — | — | — |
| `choice` | `values` (list) | — | — |
| `weighted_choice` | `weights` (dict) | — | — |
| `date_text` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — |
| `date` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — |
| `timestamp` | `start` (text), `end` (text) | `date_format` (text, default `%Y-%m-%d`) | — |
| `decimal` | `min` (number), `max` (number) | `scale` (int, 0 to 18, default `2`) | — |
| `choice_map` | `map` (dict) | — | `cols` |
| `weighted_choice_map` | `map` (dict) | — | `cols` |
| `choice_levels` | `map` (dict) | — | `cols` |
| `compose` | `parts` (list) | `pattern` (text, default `x.x.x-x`), `slot` (text, default `x`) | — |
| `pk` | — | `style` (text, one of sequence, permuted, default `sequence`), `start` (int, default `0`), `step` (int, default `1`), `domain` (int), `key` (int), `format` (text) | — |
| `fk` | `references` (text) | `skew` (number, at least 0, default `0.0`), `born_before` (dict) | — |
<!-- catalog:methods:end -->

**Column fields** are required keys beside the method's parameters, not optional parameters. Only the three map
methods require `cols`; the global optional modifiers are documented separately below.

Weights of `weighted_choice` and `weighted_choice_map`:

- They are relative: `{"a": 3, "b": 1}` draws `a` about three times as often as `b`.
- Each is a finite `int` or `float`, 0 or more, never a `bool`. At least one is above 0, and their sum is finite.
- A weight of 0 is never drawn, so its value does not affect the column's type. In `weighted_choice_map`,
  each key needs a weight above 0.

The [errors page](errors.md) gives the code of each refusal.

The `pk` and `fk` parameters are explained on the [keys page](keys.md). A `uuid4` column cannot be a parent:
an `fk` follows only a `pk`. See [UUID keys](keys.md#uuid-keys).

The `values` of `choice` hold one type. Ints with floats, such as `[1, 2.5]`, are refused: write every value
as a float, `[1.0, 2.5]`. A missing value is not a `None` in the list; use `null_rate`.

Annotate a spec with `RandSpec` to have an editor or type checker check it, and the packaged JSON Schema checks the column grammar; `DataGenerator` accepts any dict, and the library decides the rest (value rules and cross-column rules), as the [errors page](errors.md) lists.

```python
from rand_engine import RandSpec

typed: RandSpec = {"age": {"method": "integer", "min": 18, "max": 65}}
assert DataGenerator(typed, seed=1).size(3).get_df().shape == (3, 1)
```

Annotate one column with its own type, because inside a whole `RandSpec` the editor marks the line of a
wrong key but does not name the key. Each method has its [type](stability.md#spec-types). The types only
help the editor and the type checker: nothing is checked at run time by them.

```python
from rand_engine.randspec_types import IntegerSpec

age: IntegerSpec = {"method": "integer", "min": 18, "max": 65}  # "mx" for "max" is named here
assert DataGenerator({"age": age}, seed=1).size(3).get_df().shape == (3, 1)
```

```python
import json
from importlib.resources import files

grammar = json.loads((files("rand_engine") / "randspec.schema.json").read_text(encoding="utf-8"))
print(grammar["$schema"])
```

`date_text` and `epoch_seconds` parse `start` and `end` with `date_format`. A `date_text` value is a
string drawn at whole-second resolution in UTC; its `date_format` may use only the directives
`%Y %m %d %H %M %S %f` (`%f` renders `000000`). Any other directive fails validation on both
engines, naming the supported set. A repeated directive is accepted and each occurrence renders the same value (`%Y %Y` gives `2020 2020`); an empty `date_format` gives the empty text for every row, and a format with no directive gives that literal, on both engines. A bound must parse under `date_format` or as `%Y-%m-%d`; one that parses neither way fails validation with `out_of_domain`, naming the column.

A bound that carries a timezone (for example `date_format` `%Y-%m-%d %z`) fails validation, naming the column.

`date`, `timestamp` and `decimal` are native columns. `get_df()` gives `date32[day][pyarrow]` for `date`, `timestamp[us, tz=UTC][pyarrow]` for `timestamp` (whole seconds, in UTC) and `decimal128(p, scale)[pyarrow]` for `decimal`. They take `null_rate` and refuse the anomaly keys. The precision `p` of a `decimal` is the digit count of the bound of larger magnitude at that `scale`, and never less than `scale`: `min` 0 and `max` 99.99 at `scale` 2 give `decimal128(4, 2)`, `max` 0.05 at `scale` 2 gives `decimal128(2, 2)`, and `max` 1000000000000 at `scale` 1 gives `decimal128(14, 1)`; a precision above 18 is refused.

CSV, JSON lines, SQLite and `stream_dict` write them as text, in [one form](writing-files.md#writer-contract). Parquet keeps the native types.

```python
from rand_engine import SpecValidationError

for length in (1, 18):
    DataGenerator({"id": {"method": "digit_string", "length": length}})

for length in (0, 19):
    try:
        DataGenerator({"id": {"method": "digit_string", "length": length}})
    except SpecValidationError:
        pass
    else:
        raise AssertionError("expected digit_string length refusal")

spec = {
    "price": {"method": "float", "min": 1, "max": 100, "decimals": 2},
    "status": {"method": "weighted_choice", "weights": {"paid": 9, "refunded": 1}},
    "created_at": {"method": "date_text", "start": "2024-01-01 00:00:00", "end": "2024-12-31 23:59:59",
        "date_format": "%Y-%m-%d %H:%M:%S"},
    "epoch": {"method": "epoch_seconds", "start": "2024-01-01", "end": "2024-12-31"},
}
df = DataGenerator(spec, seed=1).size(1_000).get_df()
assert df["created_at"].str.match(r"^2024-\d\d-\d\d \d\d:\d\d:\d\d$").all()  # .str.* predicates return bool[pyarrow]
```

```python
days = DataGenerator({"day": {"method": "date_text", "start": "2020-01-01", "end": "2021-01-01", "date_format": "%d/%m/%Y"}}, seed=1).size(100).get_df()
assert days["day"].str[-4:].isin(["2020", "2021"]).all()  # '2020-01-01' is not %d/%m/%Y, so it is read as %Y-%m-%d
```

```python
text_df = DataGenerator({"status": {"method": "choice", "values": ["paid", "refunded"]}}, seed=1).size(10).get_df()
assert str(text_df["status"].dtype) == "string[pyarrow]"
```

`exponential`, `lognormal`, `poisson`, `zipf` and `constant` run on the NumPy engine only.

```python
from rand_engine import SpecValidationError

spec = {
    "wait_s": {"method": "exponential", "scale": 2.5},
    "amount": {"method": "lognormal", "mean": 3.0, "std": 0.5},
    "visits": {"method": "poisson", "mean": 4},
    "rank": {"method": "zipf", "exponent": 1.5},
    "source": {"method": "constant", "value": "web"},
}
df = DataGenerator(spec, seed=8).size(1_000).get_df()
assert (df["wait_s"] > 0).all() and (df["rank"] >= 1).all()
assert (df["source"] == "web").all()
```

### Float rules

- `decimals` is an integer with |decimals| ≤ 308 for every float method; beyond that the spec fails validation. `exponential` and `lognormal` take only `decimals ≥ 0`.
- `float` draws on the `decimals` grid between `min` and `max`. A grid of more than 2^53 steps, or a grid end (bound times 10^`decimals`) beyond int64, draws uniformly within [`min`, `max`] instead.
- Bounds are compared in float64: an integer bound above 2^53 that a double cannot hold may round to the nearest double.
- Rounding never turns a finite draw into `inf`. Parameters near the float64 limit can still draw `inf` from the distribution itself; that is accepted.
- `poisson` `mean` is capped at 10^6.

```python
for bad in ({"method": "float", "min": 0, "max": 1, "decimals": 309},
            {"method": "poisson", "mean": 2_000_000}):
    try:
        DataGenerator({"x": bad})
    except SpecValidationError:
        pass
    else:
        raise AssertionError("expected SpecValidationError")
```

### Null and anomaly rates

`null_rate` sets a share of the rows to null. `anomaly_rate` replaces a share with values drawn from
`anomaly_values`. Both rates go from 0 to 1. Anomalies apply first, then nulls.

| Method | `null_rate` | `anomaly_rate` |
| --- | --- | --- |
| `date`, `timestamp`, `decimal` | yes | refused |
| `pk`, `choice_map`, `weighted_choice_map`, `choice_levels`, `compose` | refused | refused |
| `fk` | only in `DataGenerator.from_dataset` | refused |
| every other method | yes | yes |

`anomaly_values` is a list of scalars, required when `anomaly_rate` is above 0 and refused without `anomaly_rate`. A value the column's type
cannot hold is refused: at construction (`SpecValidationError`), or at generation (`RandEngineError`) when
`apply` or `transformers()` decide the type. `SparkGenerator` refuses both rates.

```python
spec = {
    "age": {"method": "integer", "min": 18, "max": 80, "null_rate": 0.1},
    "price": {"method": "float", "min": 1, "max": 100,
              "anomaly_rate": 0.05, "anomaly_values": [-1.0, 9999.0]},
}
df = DataGenerator(spec, seed=5).size(2_000).get_df()
assert df["age"].isna().any() and df["price"].isin([-1.0, 9999.0]).any()

for bad in ({"id": {"method": "pk", "start": 1, "null_rate": 0.1}},
            {"d": {"method": "choice_map", "cols": ["device", "os"], "null_rate": 0.1,
                   "map": {"phone": ["android", "ios"]}}},
            {"x": {"method": "exponential", "scale": 2, "decimals": -1}}):
    try:
        DataGenerator(bad)
    except SpecValidationError:
        pass
    else:
        raise AssertionError("expected SpecValidationError")
```

### Multi-column methods (NumPy engine only)

These take a `cols` list naming the columns they produce.

| Method | `map` shape | Columns |
|---|---|---|
| `choice_map` | `{key: [value, ...]}` | `cols[0]` = the key, `cols[1]` = a value |
| `weighted_choice_map` | `{key: [(value, weight), ...]}` | `cols[0]` = the key, `cols[1]` = a value |
| `choice_levels` | `{key: [[a, ...], [b, ...]]}` | the key, then one column per inner list (cartesian product); `cols` must name levels + 1 columns, any other count fails validation |

`compose` fills each `slot` character of `pattern` with one template column.

```python
spec = {
    "device_os": {"method": "choice_map", "cols": ["device", "os"],
                  "map": {"phone": ["android", "ios"], "desktop": ["linux", "windows"]}},
    "company": {"method": "choice_levels", "cols": ["sector", "sub_sector", "size"],
                "map": {"tech": [["software", "hardware"], ["small", "large"]]}},
    "ip": {"method": "compose", "pattern": "x.x.x.x", "slot": "x",
        "parts": [
            {"method": "choice", "values": ["10", "192"]},
            {"method": "integer", "min": 0, "max": 255},
            {"method": "integer", "min": 0, "max": 255},
            {"method": "integer", "min": 1, "max": 254},
        ]},
}
df = DataGenerator(spec, seed=1).size(500).get_df()
assert list(df.columns) == ["device", "os", "sector", "sub_sector", "size", "ip"]
assert set(zip(df["device"], df["os"])) <= {("phone", "android"), ("phone", "ios"), ("desktop", "linux"), ("desktop", "windows")}
```

## Transformers

A column may carry `"apply"`: functions applied value by value. With `cols`, they run on the output
named like the column's key, or else on the first name in `cols`. `.transformers([...])` takes
whole-frame functions, run after the column ones. It takes a list or tuple of functions.

```python
import pandas as pd

spec = {
    "name": {"method": "choice", "values": ["ana", "bia"],
             "apply": [str.upper]},
    "age": {"method": "integer", "min": 10, "max": 30},
}

def age_group(df):
    df["adult"] = df["age"] >= 18
    return df

df = DataGenerator(spec, seed=3).size(100).transformers([age_group]).get_df()
assert set(df["name"]) <= {"ANA", "BIA"}
assert (df["adult"] == (df["age"] >= 18)).all()
assert df["name"].dtype == pd.Series([str.upper("ana")]).dtype  # a transformer's output dtype is pandas' inference of its plain Python result
```

## Validation

An invalid spec raises `SpecValidationError` (a `RandEngineError`) on construction, listing every
error as a record, and each record's `fix`, when it has one, names the action; a misspelled method or parameter name sets the
record's `did_you_mean` to the name it resembles.

```python
try:
    DataGenerator({"age": {"method": "integer", "min": 0}})
except SpecValidationError as error:
    assert "max" in str(error)
else:
    raise AssertionError("expected SpecValidationError")
```

## Memory budget

`max_memory` is the budget for the peak memory of the whole Python process: `"1GB"` by default, a
positive number of bytes, a text such as `"512MB"` or `"2GB"` (decimal units), or `None` for no budget.
It works from an estimate; the system does not enforce it.

```python
from rand_engine import DataGenerator

spec = {"user_id": {"method": "digit_string", "length": 8}, "age": {"method": "integer", "min": 18, "max": 80}}
plan = DataGenerator(spec, seed=1).size(3_000_000).plan("parquet")
assert set(plan) == {"rows", "row_bytes", "chunk_rows", "chunks", "peak_bytes"}
```

`plan(format, max_memory)` shows, before you run, how the rows split: `rows`, `row_bytes`,
`chunk_rows`, `chunks` and `peak_bytes` (the estimated peak of one chunk). `format` is `"get_df"`,
`"parquet"` (the default), `"csv"`, `"json"`, `"sqlite"` or `"stream_dict"`.

Above the budget, `get_df` raises `RandEngineError`: generate fewer rows, raise the budget, pass `None`, or
use `write`. `write`, `writeStream` and `stream_dict` instead
[cut the output into chunks](writing-files.md#memory-budget-and-chunks). A `get_df` call, file or
microbatch of 100,000 rows or fewer is never refused or cut.

What to expect from the estimate:

- Above 100,000 rows it calls each `apply` function on 100 extra rows, for each `get_df` call, file
  part and stream microbatch; a stateful `apply` sees them.
  `max_memory=None` skips the estimate, except in `plan()`, which makes those calls at any size.
- `int8`, `uint8`, `int16` and `uint16` columns take more memory to generate than it assumes (the 8-bit
  ones over twice as much), so a very large `get_df` made of them can go over the budget.
- Python and the libraries already take about 150 MB. With a budget of 150 MB or less, the process
  goes over it, `get_df` above 100,000 rows is refused, and writes run in chunks of 1,000 to 10,000 rows, fewer for wider rows, more slowly.

## Streaming dicts

`stream_dict` never ends: it generates `size` rows per microbatch, converts datetime columns to
strings and adds `timestamp_created` (epoch seconds) to each record. Stop it yourself. A microbatch
above the [memory budget](#memory-budget) is generated in chunks.
`stream_dict` needs a size of at least 1. Each microbatch has a fixed cost, so a high rate needs a larger `size`.

A rate is a positive real number, one bound alone sets both, and `inf` never pauses. Text, a `bool`, a `Decimal`, zero, a negative
number, `nan`, a `min_throughput` above `max_throughput`, or a rate so low that the pause is longer than
the platform can sleep raises `RandEngineError` on the first `next()`.

For a given rate, start with a `size` of about one hundredth of it:

| Rate, records a second | `size` |
| --- | --- |
| up to 100 | 1 |
| 1,000 | 10 |
| 10,000 | 100 |
| 100,000 | 1,000 |

This is a rule of thumb, not a promise: the rate you get depends on the machine and on the spec, and a
wide spec needs the larger `size` most. Near 1,000,000 records a second, building the dicts is itself the
limit, and a larger `size` does not remove it. Count the records you receive, or use `write` for files.

```python
from itertools import islice

spec = {"user_id": {"method": "digit_string", "length": 8}}
stream = DataGenerator(spec, seed=1).size(10).stream_dict(min_throughput=500, max_throughput=1000)
records = list(islice(stream, 25))
assert len(records) == 25 and set(records[0]) == {"user_id", "timestamp_created"}

scalar_records = list(islice(
    DataGenerator({"value": {"method": "integer", "min": 1, "max": 3}}, seed=3)
    .size(2).stream_dict(500, 1000), 2
))
nested_records = list(islice(
    DataGenerator({"value": {"method": "choice", "values": [{"nested": [1, 2]}]}}, seed=3)
    .size(1).stream_dict(500, 1000), 1
))
assert isinstance(nested_records[0]["value"], dict)
```
