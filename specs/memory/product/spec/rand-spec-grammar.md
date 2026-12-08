---
slug: rand-spec-grammar
title: RandSpec grammar
tldr: "A RandSpec maps column names to flat columns, a method beside its parameters, checked against one method catalog with one record per defect."
summary: "METHOD_CATALOG declares each method's parameters (read from its gen_* signature), types, bounds, Arrow output types, engines, Spark overlay and one summary line; the one engine check(spec, engine) walks a spec once and returns records with column, path, code, message, fix and did_you_mean from a closed set of 17 codes. Old names are refused with their new spelling, the nested kwargs form with the whole column written flat; the JSON Schema, the TypedDicts and the docs method blocks are generated from the catalog."
tags: [spec, grammar, validation, catalog, errors]
sources:
  - rand_engine/validators/**
  - rand_engine/randspec.schema.json
  - rand_engine/randspec_types.py
  - scripts/catalog_artifacts.py
---

## Shape

- A RandSpec is a non-empty dict keyed by column name; `DataGenerator` also accepts a zero-argument callable returning one. A column name is a `str` or an `int` (a `bool` is not); any other key is refused `wrong_type`.
- A column is flat: `{"method": "integer", "min": 18, "max": 80}` — the method's parameters sit beside `method`, the only form. The column keys are `method`, `cols`, `apply`, `null_rate`, `anomaly_rate` and `anomaly_values`; no parameter of any method shares one of these names.
- Correlated methods (`choice_map`, `weighted_choice_map`, `choice_levels`) need `cols`, whose length is the number of outputs the method produces for that column; any other column may carry `cols` with one name on NumPy, and `compose` is correlated with one output.
- Every output name is produced once: a name repeated within one `cols`, or a column name repeated in another column's `cols`, is `duplicate_output`. On NumPy identity is the raw key or `cols` value; on Spark it is its text, so the keys `1` and `"1"` collide there.
- `apply` is a list of per-value callables; a `pk` refuses it, an `fk` takes it.
- Relations are ordinary `pk` and `fk` columns ([[pk-fk-constraints]]); a nested spec inside a column — an `fk` `parent`, each `compose` part — is itself flat.
- Modifiers are sibling keys: `null_rate` and `anomaly_rate` are finite numbers in `[0, 1]` (a bool is refused), and a positive `anomaly_rate` needs a non-empty list of declared scalars in `anomaly_values`. Only ordinary methods take them; on a key or correlated column, and inside a `compose` part, they are refused ([[generation-methods]]).

## The catalog

- `rand_engine/validators/catalog.py` `METHOD_CATALOG` holds the 21 methods: `integer`, `float`, `normal`, `boolean`, `digit_string`, `epoch_seconds`, `exponential`, `lognormal`, `poisson`, `zipf`, `constant`, `uuid4`, `choice`, `weighted_choice`, `date_text`, `choice_map`, `weighted_choice_map`, `choice_levels`, `compose`, `pk`, `fk`.
- Each entry names its `gen_*` function, its parameters — required flag and default read from that function's signature, never typed by hand — with type, inclusive bounds, an exclusive lower bound or allowed values, its Arrow output types, a flat example, the engines that run it, its kind (ordinary, correlated or key), the named checks data cannot state, and one summary line.
- A parameter's public name maps to the `gen_*` argument through `arg`; `call_args(column)` hands the core the arguments it reads, with an `fk` `parent` and each `compose` part passed in the nested form the key and pattern cores take.
- The Spark overlay lists only what differs there: `integer` defaults `int_type` to `int64` and refuses `uint64` and a width `max - min + 1` above 2^53; `digit_string` takes `length` up to 15; the pool rule is Spark's own ([[spark-generator]]).
- The NumPy method map, the Spark method map and the benchmark inventory carry the catalog's names; contract tests pin each to it.

## Validation

- `spec_validator.check(spec, engine)`, engine `"numpy"` or `"spark"`, walks the spec once and returns one record per defect, `[]` for a valid spec; it never mutates the spec. `DataGenerator` and `SparkGenerator` each call it once and raise `SpecValidationError(records)` ([[public-api]]).
- A record holds exactly `column`, `path` (for example `age.max`, `c.parts[1].method`), `code`, `message`, `fix` and `did_you_mean`; `column` is `None` only for `not_a_dict` and `empty_spec`. One record is kept per column, path and code, the first; the column is compared with its type.
- The 17 codes, the constant `CODES`: `not_a_dict`, `empty_spec`, `missing_method`, `unknown_method`, `unknown_key`, `unknown_param`, `renamed`, `legacy_kwargs`, `missing_param`, `wrong_type`, `out_of_domain`, `cols_required`, `cols_count`, `duplicate_output`, `key_rule`, `apply_invalid`, `cannot_generate`.
- An old method, parameter or column key is `renamed`, its `fix` the exact new spelling (`integers` -> `integer`, `distincts` -> `values`, `weights` or `map`, `transformers` -> `apply`, `args` -> the parameters by name, a spec-level `constraints` -> `pk` and `fk` columns, and every other row of the table in `docs/compatibility.md`). A column holding `kwargs` is `legacy_kwargs`, its `fix` the whole column written flat with every old name replaced, nested parents and parts included. No alias is accepted.
- An unknown method or parameter carries `did_you_mean`, the match of `difflib.get_close_matches(name, known, n=1)` at its default cutoff, else `None`.
- A wrong type (a bool in a numeric slot included) is `wrong_type`. A value outside a declared bound or enum, an `inf` or `nan` value of a number parameter, or one beyond float64 on a parameter whose value becomes a float, is `out_of_domain`; the four `born_before` fields are exact and take any integer.
- Named checks: integer bounds inside `int_type`; the float grid of `min`, `max` and `decimals`; date bounds parsed by the one decider both engines generate with — under `date_format`, else as `%Y-%m-%d` — with no timezone and `start` before `end`; the supported date directives; one-type `choice` pools; integer `weights`, none negative and not all zero, in `weighted_choice` and in every `weighted_choice_map` pool; non-empty map pools and levels, `choice_map` categories of one type, the same level count per `choice_levels` category; a one-character `compose` `slot`, one part per slot, each part an ordinary NumPy method.
- `key_rule`: a modifier or `anomaly_values` on a key or correlated column, `apply` on a `pk`, a `pk` or `fk` value rule (style parameters, a permuted domain in `[1, 2^62]` inside int64, a non-zero `step`, a `format` with one integer field, an `fk` parent that is a `pk` and a `parent_size` within its domain), and, on NumPy, two column names whose stream keys share a crc32 ([[data-generator]]).
- On Spark a NumPy-only method is `unknown_method` and a column key other than `method` is `unknown_param`, each `fix` naming `DataGenerator`.
- A spec that passes is still generated one row per column at `DataGenerator` construction, which records `cannot_generate` naming the column ([[data-generator]]); `SparkGenerator` has no such check.

## Generated artifacts

- `scripts/catalog_artifacts.py` writes, from the catalog alone: `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, and four marker blocks — the method tables of `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md` and `skills/rand-engine/SKILL.md`, and the grammar card of `rand_engine/llms.txt`; `--check` writes nothing and lists drifted paths, and drift tests tie each file to its output ([[documentation]]).
- The JSON Schema (draft 2020-12, shipped in the wheel) states the column grammar the catalog holds as data: types, required parameters, declared bounds and enums, unknown names, `apply: []` where the library takes `apply`. Named checks, rules on a nested column, rules between two keys and the float64 limit of an unbounded number stay the library's.
- `RandSpec` is `Mapping[Any, <the union of one TypedDict per method>]`, each TypedDict's keys the method's parameters plus the column keys, the method a `Literal`; a dict parameter is a bare `dict`. The module imports only the standard library.
