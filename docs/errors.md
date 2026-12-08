---
description: Exception reference with the error classes, the 17 spec error codes and a catch example.
---
# Errors

Catch `RandEngineError` when one recovery path covers the library's errors. More
specific classes identify where the operation failed.

- `SpecValidationError` reports a spec that fails validation, at construction,
  before any row is generated.
- `RandEngineError` is raised at generation for size faults, a foreign key with
  no eligible parent, a pk outside its domain or past int64, a global transformer
  that changes the row count or drops a modifier column, anomaly values that cannot
  keep the dtype the column's transformers (embedded or global) left, and the writers.
- `ColumnGenerationError` wraps the method call, conversion and multi-column unpack.
- `TransformerError` wraps an exception from a per-column transformer and names
  its column and position.
- `FileWriterError` is declared for callers that need the exception taxonomy.

A catch example for the generation errors:

```python
from rand_engine import DataGenerator
from rand_engine.validators.exceptions import RandEngineError

spec = {"age": {"method": "integer", "min": 18, "max": 80}}
try:
    DataGenerator(spec).size(1).write.format("csv").option("engine", "fast").save("out/ages.csv")
except RandEngineError as error:
    assert "engine" in str(error)
else:
    raise AssertionError("expected RandEngineError")
```

## Spec validation errors

`SpecValidationError` is importable from `rand_engine`. Its `errors` attribute is a
list of records, one per defect, each a dict with the fields `column`, `path`,
`code`, `message`, `fix` and `did_you_mean`. `str(error)` prints one line per record,
in the form `<code> at <path>: <message> Fix: <fix>`.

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
missing_param at age.max: age.max: required by integer Fix: add max
unknown_method at plan.method: plan.method: no method choise Fix: use one of integer, float, normal, boolean, digit_string, epoch_seconds, exponential, lognormal, poisson, zipf, constant, uuid4, choice, weighted_choice, date_text, choice_map, weighted_choice_map, choice_levels, compose, pk, fk
```

The rules of the list:

- Every problem of the spec is collected in one raise, not only the first.
- There is one record per column, path and code.
- `column` is the spec's own key, so an integer key stays an integer. It is `None`
  only for a problem of the spec as a whole.

## The spec error codes

`SpecValidationError.errors` carries only these 17 codes:

- `not_a_dict`: the spec itself is not a dict.
- `empty_spec`: the spec has no columns.
- `missing_method`: a column has no `method`.
- `unknown_method`: `method` names no method of the engine; on Spark a method with no Spark engine is also
  unknown; so is a catalog method that cannot be a `compose` part, such as `pk`.
- `unknown_key`: `RandSpecs.from_schema` receives an override for a field the schema does not have.
- `unknown_param`: a column carries a key its method does not take, or a modifier that Spark does not support.
- `renamed`: a method, column key or parameter uses a name that was renamed; the fix names the new one.
- `legacy_kwargs`: a column still wraps its parameters in `kwargs`.
- `missing_param`: a parameter the method requires is absent.
- `wrong_type`: a value has the wrong type, such as a column that is not a dict or a parameter of the wrong type.
- `out_of_domain`: a value lies outside its domain, such as a `min` above its `max`.
- `cols_required`: a method that produces named outputs has no `cols`.
- `cols_count`: the length of `cols` differs from the number of outputs the method produces.
- `duplicate_output`: two columns produce the same output name.
- `key_rule`: one of four triggers: a modifier on `pk` or `fk` (NumPy; Spark `unknown_param`); a `pk`
  or `fk` value rule, such as `step` 0 (both engines); a modifier on a correlated column, such as
  `choice_map` (NumPy; Spark `unknown_method`); two column names with the same crc32 stream key (NumPy only).
- `apply_invalid`: `apply` is not a list of callables.
- `cannot_generate`: the spec passes validation but a column cannot generate its values, such as anomaly values of another dtype. Only the construction check of `DataGenerator` raises it.

## Engine differences

The same spec can be refused by one engine and accepted by the other.

- A modifier or key that Spark does not support is `unknown_param` on `SparkGenerator`, with a fix that names `DataGenerator`. For example `integer` with `null_rate` is accepted by NumPy and reports `integer takes no null_rate on Spark` on Spark.
- A method without a Spark engine is `unknown_method` on `SparkGenerator`, with a fix that names `DataGenerator`. For example `zipf` reports `zipf has no Spark engine`.
- On a key column, NumPy answers `key_rule`: `pk` with `null_rate` reports `pk takes no null_rate`. Spark answers `unknown_param` for the same spec, with the `DataGenerator` fix.

## The JSON Schema

The packaged JSON Schema, `randspec.schema.json` in the `rand_engine` package, is for
editors and for validators outside Python. It states the column grammar: each method's
name, its parameters with their types, the required ones, a declared minimum, maximum or
list of allowed values, and that no other key is accepted. A JSON document cannot carry
`apply` (a callable), so the schema refuses that key. The library alone decides these:

- a rule between two keys: `anomaly_rate` needs `anomaly_values`;
- a rule about a nested column: a `compose` part cannot be `pk`;
- a check on the contents of a value: `weights` holds whole numbers, so `1.5` is refused;
- a number too large for a float where no bound is declared: `"mean": 1e400` on `normal`;
- the key rules, duplicate output names and `cannot_generate` named above.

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

::: rand_engine.validators.exceptions.FileWriterError
    options:
      show_docstring_description: false
      show_docstring_examples: false
      show_source: false
