---
description: Exception reference with the error classes, the 18 spec error codes and a catch example.
---
# Errors

Catch `RandEngineError` when one recovery path covers the library's errors. It is importable from
`rand_engine`. More specific classes identify where the operation failed.

- `SpecValidationError` reports a spec that fails validation, at construction
  (`DataGenerator`, `SparkGenerator`, `from_dataset` or `RandSpecs.from_schema`), before any row is generated.
- `RandEngineError` is raised at generation for size faults, a foreign key with
  no eligible parent, a pk outside its domain or past int64, a global transformer
  that changes the row count or drops a modifier column, anomaly values that cannot
  keep the dtype the column's transformers (embedded or global) left, and the writers.
  A wrong value given to a public call, such as `seed=-1`, raises it too.
- `ColumnGenerationError` wraps the method call, conversion and multi-column unpack.
- `TransformerError` wraps an exception from a per-column transformer and names
  its column and position.

A catch example for the generation errors:

```python
from rand_engine import DataGenerator
from rand_engine import RandEngineError

spec = {"age": {"method": "integer", "min": 18, "max": 80}}
try:
    DataGenerator(spec).size(1).write.format("csv").option("engine", "fast").save("out/ages.csv")
except RandEngineError as error:
    assert "engine" in str(error)
else:
    raise AssertionError("expected RandEngineError")
```

The text of a message may change in any release. Match on the class, and on a record's `code` and `path`.

## Spec validation errors

`SpecValidationError` is importable from `rand_engine`. Its `errors` attribute is a
list of records, one per defect, each a dict with the fields `column`, `path`,
`code`, `message`, `fix` and `did_you_mean`. `str(error)` prints one line per record,
in the form `<code> at <path>: <message> Fix: <fix>`; the ` at <path>` part is left out
when `path` is empty (the spec itself), and the ` Fix: <fix>` part when there is no fix.

```python
from rand_engine import DataGenerator, SpecValidationError

spec = {
    "age": {"method": "integer", "min": 18},
    "plan": {"method": "choise", "values": ["free", "pro"]},
}
try:
    DataGenerator(spec)
except SpecValidationError as error:
    for record in error.errors:
        print(record["column"], record["path"], record["code"], record["did_you_mean"])
    print(str(error))
    assert [record["code"] for record in error.errors] == ["missing_param", "unknown_method"]
```

Output:

```text
age age.max missing_param None
plan plan.method unknown_method choice
missing_param at age.max: required by integer Fix: add max
unknown_method at plan.method: no method choise Fix: use one of integer, float, normal, boolean, digit_string, epoch_seconds, exponential, lognormal, poisson, zipf, constant, uuid4, choice, weighted_choice, date_text, date, timestamp, decimal, choice_map, weighted_choice_map, choice_levels, compose, pk, fk
```

The rules of the list:

- Every problem of the spec is collected in one raise, not only the first.
- There is one record per column, path and code.
- `column` is the spec's own key, so an integer key stays an integer. It is `None`
  only for a problem of the spec as a whole.
- `message` holds no path; the path is in `path`.
- `fix` is an action, such as `add max`; it does not repeat the message.

A dataset document (`{"tables": ...}`, checked by `from_dataset`) uses the same record.
A defect inside a column of a table sets `column` to that column's key and `path` to
`tables.<table>.columns.<column>.<name>`. A defect of a table as a whole (its `rows`, a
key beside them, an empty `columns`) has `column` `None` and a `path` such as
`tables.<table>.rows`. A defect of the dataset as a whole (no `tables`, a document that
is not a dict) has `column` `None` and a `path` of `tables`, or an empty path.

## The spec error codes

`SpecValidationError.errors` carries these 18 codes, in this order. A column of a dataset
table is judged by the same rules as a flat column, at `tables.<table>.columns.<column>`.

- `not_a_dict`: the spec is not a dict of columns, or the dataset document is not a dict. `RandSpecs.from_schema` refuses a schema that is not a `pyarrow.Schema`, overrides that are not a dict, and an override that is not a dict.
- `empty_spec`: a flat spec has no column (`{}`); a dataset has no table, or a table has no column (at `tables.<table>.columns`).
- `missing_method`: a column has no `method`.
- `unknown_method`: `method` names no method of the engine (`integr`). On Spark a method with no Spark engine is refused the same way (`zipf has no Spark engine`), and so is `compose` (`compose has no Spark engine`). On NumPy, a `compose` part that is `pk` or a correlated method is refused the same way (`pk cannot be a part`).
- `unknown_key`: `RandSpecs.from_schema` gets an override for a field the schema lacks (`the schema has no field idd`). A spec or a dataset does not raise it.
- `unknown_param`: a column carries a key its method does not take (`integer takes no nul_rate`), or a table carries a key other than `rows` and `columns` (`tables.orders.x`). An `anomaly_rate` or `anomaly_values` on a `pk`, `fk` or correlated column, a `null_rate` on a `pk` or correlated column, and an `apply` on a `pk`, are refused on both engines. Spark also refuses a modifier it does not support (`integer takes no null_rate on Spark`).
- `renamed`: a method, column key or parameter uses a renamed name; the fix names the new one (`integers` gives `integer`, `true_prob` gives `true_rate`). A spec-level `constraints` key is renamed too.
- `legacy_kwargs`: a column still wraps its parameters in `kwargs`; the fix writes it flat.
- `missing_param`: a required parameter is absent (`integer` with no `max`, an `fk` with no `references`). A dataset with no `tables`, or a table with no `rows` or no `columns`, is refused the same way.
- `wrong_type`: a value has the wrong type (`min` given as text, a weight that is a `bool` or text); a column name is neither text nor an integer (`1.5`). In a dataset, a table's `rows` is text or a bool, `tables` is not a dict, or a `references` is not text.
- `out_of_domain`: a value lies outside its domain (`max` below `min`, a negative or non-finite weight, all weights at 0 (for `weighted_choice_map`, all weights of one key), a weight sum past the float range (for `weighted_choice_map`, the sum over every pair of the map), a pool holding two types, an `integer` range past its `int_type` (its fix names `int_type` when that type is narrower than 64 bits, else `change max`)). In a dataset, `rows` below 1, or a table name with a character outside letters, digits, `_` and `-`, or a Windows device name.
- `cols_required`: a method with named outputs, such as `choice_map`, has no `cols`.
- `cols_count`: `cols` has a different length than the outputs the method produces.
- `duplicate_output`: two outputs of one column, or a column and an earlier column, produce one name (`cols: ["k", "k"]`). In a dataset, two table names are equal ignoring case (`orders` and `Orders`). `RandSpecs.from_schema` refuses a schema that repeats a field name.
- `key_rule`: a `pk` value or reference rule. In a flat spec: a parameter the `pk`'s `style` does not take (`domain` on a sequence `pk`, `step` on a permuted one), a permuted `pk` with no `domain` or a `domain` outside `[1, 2**62]`, `step` 0, a `format` without exactly one integer field. An `fk` in a `DataGenerator` spec is refused at its column, with the fix `from_dataset`. In a dataset: a `references` that names no table, or a column that is not a `pk`, and a table with more rows than its permuted `pk`'s domain (at `tables.<table>.columns.<column>.domain`).
- `apply_invalid`: `apply` is not a list, or one of its items is not callable.
- `cannot_generate`: a column validates but its values cannot be generated, such as `integer` with `anomaly_values: ["abc"]`, which cannot keep the `int32` dtype; its `fix` is `give anomaly_values values of the column's dtype`. Only the construction of `DataGenerator` and of `from_dataset` raises it.
- `stream_collision`: two column names of one spec share a crc32 stream key on NumPy (`plumless` and `buckeroo`, reported at `buckeroo`); Spark has no per-column stream. Two table names of a dataset share one on both engines (`tables.buckeroo`).

## Engine differences

The same spec can be refused by one engine and accepted by the other.

- A modifier that Spark does not support on an ordinary column is `unknown_param` on `SparkGenerator`, with a fix that names `DataGenerator`. For example `integer` with `null_rate` is accepted by NumPy and reports `integer takes no null_rate on Spark` on Spark, with the fix `use DataGenerator for null_rate`.
- A method without a Spark engine is `unknown_method` on `SparkGenerator`, with a fix that names `DataGenerator`. For example `zipf` reports `zipf has no Spark engine`. A correlated method is refused this way before its modifiers are judged.
- A `null_rate`, `anomaly_rate`, `anomaly_values` or `apply` that a key column cannot carry (an `fk`'s `null_rate` is the exception below) is `unknown_param` on both engines. NumPy reports `pk takes no null_rate`, with the fix `change null_rate`; Spark reports `pk takes no null_rate on Spark`, with the fix `remove null_rate`.
- An `fk` takes `null_rate` on `DataGenerator.from_dataset`, which NumPy accepts; Spark refuses it as `fk takes no null_rate on Spark`, with the fix `use DataGenerator.from_dataset for null_rate`. Its anomaly keys are refused on both engines.

## Memory budget and rate errors

These are `RandEngineError` messages, not spec codes. When each is raised is in
[Memory budget](data-generator.md#memory-budget), [Writing files](writing-files.md#memory-budget-and-chunks)
and [Streaming dicts](data-generator.md#streaming-dicts).

- `max_memory must be None, a positive number of bytes or a text like '512MB' or '2GB', got '2TB'`
- `get_df of 50,000,000 rows needs about <estimate>, above max_memory 1.0 GB; generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks`
- `plan format must be one of get_df, parquet, csv, json, sqlite, stream_dict, got 'avro'`
- `min_throughput and max_throughput must be positive records per second with min <= max, got 0 and 10`
- `column 'v' changes type between chunks; max_memory=None judges the whole column in one frame`
- `sqlite batches differ in schema; max_memory=None judges the whole column in one frame`

## The JSON Schema

The packaged JSON Schema, `randspec.schema.json` in the `rand_engine` package, is for
editors and for validators outside Python. It states the column grammar: each method's
name, its parameters with their types, the required ones, a declared minimum, maximum or
list of allowed values, and that no other key is accepted. A JSON document cannot carry
`apply` (a callable), so the schema refuses that key. It also refuses an empty `values`, `weights`
or `map`, a `choice` pool that holds a list or mixes types, a `pk` `step` of 0, a permuted `pk` without
`domain`, a list or dict as a `constant` value, and `anomaly_values` without `anomaly_rate`. It never refuses a JSON
document that `DataGenerator` accepts. `SparkGenerator` alone also takes a `choice` pool that mixes types or holds a null beside values,
such as `["x", null]`, `[1, "x"]`, `[true, "x"]` or `[1, null]`, and the schema refuses those pools.

Some specs pass the schema and the library still refuses them. The library alone decides these:

- a whole number written with a point, such as `"decimals": 2.0` or `"rows": 3.0`: JSON Schema reads it as a whole number;
- a rule between two values: `max` below `min`, a `start` after its `end`, an `integer` range past its `int_type`, and `anomaly_rate` above 0 with no `anomaly_values`;
- a key a column cannot carry because of its method, such as `null_rate` on a `pk` column, and which keys a `pk` `style` takes;
- a rule about a `compose` part or its pattern: a part cannot be `pk`, and the parts must match the slots;
- a check on the contents of a value: a pool of whole numbers beside numbers with a point (`[1, 2.5]`), a date that does not parse, the `format` of a `pk`, and the weight rule of the [DataGenerator guide](data-generator.md) (finite, not negative, not a `bool`, at least one above 0);
- `cols`: the number of names the method produces, and names used twice;
- a number too large for a float where no bound is declared: `"mean": 1e400` on `normal`;
- `cannot_generate` and `stream_collision`.

## Exception reference

::: rand_engine.validators.exceptions.RandEngineError

::: rand_engine.validators.exceptions.SpecValidationError
    options:
      show_docstring_description: false
      show_docstring_examples: false
      show_source: false

::: rand_engine.validators.exceptions.ColumnGenerationError
    options:
      show_docstring_description: false
      show_docstring_examples: false
      show_source: false

::: rand_engine.validators.exceptions.TransformerError
    options:
      show_docstring_description: false
      show_docstring_examples: false
      show_source: false
