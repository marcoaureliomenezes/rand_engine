---
description: DataGenerator guide with the call table, seeds, every column method and its parameters, float, null and anomaly rules, maps, transformers, streaming.
---
# DataGenerator — pandas DataFrames from a RandSpec

`DataGenerator` turns a RandSpec (a dict, or a callable returning one) into a pandas DataFrame,
an infinite stream of dicts, files, or one SQLite output table. Every Python block in this guide runs in CI, in order.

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

<!-- derived-from: data-generator sha256:59bf93827df7 -->

| Call | Does |
|---|---|
| `DataGenerator(spec, seed=None, max_memory="1GB")` | validates the spec and generates one row of each column at once (`SpecValidationError`); owns one `np.random.default_rng(seed)`; `max_memory` is the [memory budget](#memory-budget) |
| `.size(n)` | rows per `get_df`, total rows in one batch `write`, or rows per stream microbatch; `n` may be a callable returning an int |
| `.transformers([f, ...])` | functions `DataFrame -> DataFrame`, applied in order after generation |
| `.get_df()` | one DataFrame of `size` rows |
| `.stream_dict(min_throughput=None, max_throughput=None)` | an infinite generator of dicts; a rate in records/s is drawn per microbatch of `size` rows, with one sleep after each; no limit by default |
| `.write` / `.writeStream` | file writers, see [3_WRITING_FILES.md](3_WRITING_FILES.md) |

Calling `get_df` without `.size` raises `RandEngineError`; so does a size, or a callable's return, that is not a non-negative integer.

## Seeds

<!-- derived-from: data-generator sha256:59bf93827df7 -->

A seed fixes the output: the same spec, seed and size give the same frame. Each generator owns
its own `numpy.random.Generator` (PCG64), so generators never share or reset NumPy's global state.
Calls on one generator continue its sequence; they do not repeat it.

```python
a = DataGenerator(spec, seed=7).size(100).get_df()
b = DataGenerator(spec, seed=7).size(100).get_df()
assert a.equals(b)

gen = DataGenerator(spec, seed=7).size(100)
assert not gen.get_df().equals(gen.get_df())
```

## Methods

<!-- derived-from: generation-methods sha256:882f79034f7d -->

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

A weight is a finite `int` or `float`, never negative and never a `bool`; at least one weight must be above 0, and their sum must be finite. Weights are relative: `{"a": 3, "b": 1}` draws `a` about three times as often as `b`, and a weight of 0 is never drawn: its value is not in the pool on any engine, so the column's type comes from the values that can be drawn. This rule holds for `weighted_choice` and for the `(value, weight)` pairs of `weighted_choice_map`, where each key needs a weight above 0 and the sum is judged over every pair of the map. A `bool` or text weight is refused as `wrong_type`; a negative or non-finite weight, all weights at 0, or a sum past the float range is refused as `out_of_domain`.

The `pk` and `fk` parameters are explained on the [keys page](4_CONSTRAINTS.md).

Annotate a spec with `RandSpec` to have an editor or type checker check it, and the packaged JSON Schema checks the column grammar; `DataGenerator` accepts any dict, and the library decides the rest (value rules and cross-column rules), as the [errors page](errors.md) lists.

```python
from rand_engine import RandSpec

typed: RandSpec = {"age": {"method": "integer", "min": 18, "max": 65}}
assert DataGenerator(typed, seed=1).size(3).get_df().shape == (3, 1)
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

CSV, JSON lines, SQLite and `stream_dict` write one text form for them: `2024-01-02` for a `date`, `2024-01-02T03:04:05Z` for a `timestamp`, and `12.30` for a `decimal` at `scale` 2. Parquet keeps the native types.

```python
from rand_engine.validators.exceptions import SpecValidationError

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
from rand_engine.validators.exceptions import SpecValidationError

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

Each NumPy method except `pk`, `fk`, `choice_map`, `weighted_choice_map`, `choice_levels` and `compose` may carry `null_rate` (share of rows set to null), and, except on `date`, `timestamp` and `decimal`, `anomaly_rate` (share
replaced by a draw from `anomaly_values`, a non-empty list of scalars required when the rate is
above 0). Both are in [0, 1]; anomalies apply first, then nulls. Anomaly values that the column's dtype
cannot keep are refused at construction (`SpecValidationError`) for a column with no embedded transformers;
at generation, after the embedded and global transformers, they raise `RandEngineError` for any column. `date`, `timestamp` and `decimal` take `null_rate` and refuse the anomaly keys. `pk`, `choice_map`, `weighted_choice_map`, `choice_levels` and `compose` refuse both keys, and `fk` refuses the anomaly keys and takes `null_rate` only in `DataGenerator.from_dataset`. SparkGenerator refuses both keys.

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

<!-- derived-from: data-generator sha256:59bf93827df7 -->

A column may carry `"apply"`: functions applied value by value. `.transformers([...])` takes
whole-frame functions, run after the column ones.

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

<!-- derived-from: rand-spec-grammar sha256:c7ad622db474 -->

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

<!-- derived-from: data-generator sha256:59bf93827df7 -->

`max_memory` bounds the estimated peak memory of the whole process, the interpreter's baseline
of about 150 MB included. Its default is `"1GB"`; it takes a positive number of bytes, a text such
as `"512MB"` or `"2GB"` (decimal units), or `None` for no budget. It is an estimate, not a limit the
system enforces. A budget under about 150 MB is exceeded by the estimate alone.

```python
from rand_engine import DataGenerator

spec = {"user_id": {"method": "digit_string", "length": 8}, "age": {"method": "integer", "min": 18, "max": 80}}
plan = DataGenerator(spec, seed=1).size(3_000_000).plan("parquet")
assert set(plan) == {"rows", "row_bytes", "chunk_rows", "chunks", "peak_bytes"}
```

`plan(format, max_memory)` returns `rows`, `row_bytes` (the bytes of one row, from a 100-row sample),
`chunk_rows`, `chunks` and `peak_bytes` (the estimated peak of one chunk). Its `format` is `"get_df"`,
`"parquet"`, `"csv"`, `"json"`, `"sqlite"` or `"stream_dict"`; any other value raises `RandEngineError`.

- `get_df` refuses a size whose estimate is above `max_memory`, with a `RandEngineError` that gives
  the rows, the estimate and the budget; the fix is a smaller `size`, a larger budget or `None`, or `write`:

```python
from rand_engine.validators.exceptions import RandEngineError

try:
    DataGenerator(spec, seed=1).size(50_000_000).get_df()
except RandEngineError as error:
    assert "max_memory" in str(error)
else:
    raise AssertionError("expected RandEngineError")
```

- `write`, `writeStream` and `stream_dict` cut what does not fit into chunks; where that starts, and
  what a chunk changes, is in [Writing files](3_WRITING_FILES.md#memory-budget-and-chunks).
- Above 100,000 rows the estimate calls each `apply` function on 100 extra rows, once per file part
  and once per stream microbatch. A stateful `apply` sees those rows, so its values change once
  against 0.8. `max_memory=None` skips the estimate.
- A lone `int8` or `uint8` column peaks at about 3.6 to 3.7 bytes per row while it is drawn, and an `int16`
  column at about 4.6, above the process baseline in a 10-million-row probe; `get_df`'s estimate for `int8` is 2 bytes per row.
- A budget near or under about 150 MB generates in 1,000-row chunks, which is slow: 200,000 rows of a
  ten-column mix of integers, floats, text and dates, written as CSV, took 0.82 s at `"100MB"` and
  0.14 s with `None`.

## Streaming dicts

<!-- derived-from: data-generator sha256:59bf93827df7 -->

`stream_dict` never ends: it generates `size` rows per microbatch, converts datetime columns to
strings and adds `timestamp_created` (epoch seconds) to each record. Stop it yourself. A microbatch
above `max_memory` is generated in chunks, as [Writing files](3_WRITING_FILES.md#memory-budget-and-chunks) describes.

A rate must be a positive real number. Text, a `bool`, a `Decimal`, zero, a negative number, `nan`, `inf`, a
`min_throughput` above `max_throughput`, or a rate too low for the platform to pause by raises `RandEngineError` on the first `next()`.

After that unchanged normalization, every microbatch uses pandas records, preserving public
Python values for scalar, nested, mixed, custom and extension values, and non-string labels.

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
