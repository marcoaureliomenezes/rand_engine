---
slug: pk-fk-constraints
title: PK/FK key columns
tldr: "Stateless pk columns and fk references in one dataset document give related tables with no non-null orphan on pandas and Spark, with no key store."
summary: "A pk is a sequence or deterministic permutation of row indexes; an fk exists only in a table of a dataset document, names its parent as references 'table.column', and the dataset compiler resolves it to the parent pk column and the parent table's rows before any row exists. Each table is seeded from the dataset seed and its name; batch parts, stream microbatches and Spark partitions use source row indexes, so keys remain consistent without shared state."
tags: [keys, referential-integrity, stateless, pk, fk, dataset]
sources:
  - rand_engine/core/_keys.py
  - rand_engine/main/_rand_generator.py
  - rand_engine/validators/spec_validator.py
  - rand_engine/validators/dataset.py
---

## Primary keys

- `pk` is a column method with `sequence` and `permuted` styles. Sequence computes `start + row_index * step`; permuted applies a keyed bijection over a declared domain and then adds `start`.
- Parameters: `style` (`sequence` or `permuted`), `start`, `step` (sequence only, never 0), `domain` and `key` (permuted only; `domain` in `[1, 2^62]` with `start + domain` inside int64). An optional `format` template with exactly one integer replacement field renders either style as strings. A rule a key value breaks is `key_rule` ([[rand-spec-grammar]]). A `pk` value depends on its parameters and the row index only, never on the seed, and is unique while the validated domain and int64 guards hold.
- In a dataset, a table whose `rows` exceed the `domain` of one of its own permuted `pk` columns is `key_rule` at `tables.<t>.columns.<c>.domain`; `rows` equal to the domain is accepted.

## Foreign keys

- An `fk` column is `{"method": "fk", "references": "<table>.<column>", "skew"?, "born_before"?}` and exists only in a table of a dataset document built by `DataGenerator.from_dataset` or `SparkGenerator.from_dataset` ([[data-generator]], [[spark-generator]]). An fk in a spec given to either constructor is `key_rule` at the column, its `fix` naming `from_dataset`; `parent` is `renamed` to `references`, and `parent_size` is no parameter.
- `references` must name a table of the document and a `pk` column of that table; a reference to nothing or to a non-`pk` column is `key_rule` at `tables.<t>.columns.<c>.references`, a non-text reference `wrong_type` there. The whole document is checked before any row exists.
- The compiler `compile_table` (`rand_engine/validators/dataset.py`) replaces each reference with the parent table's `pk` column and its `rows`, which the key authority reads as the parent definition and the parent size; a child therefore draws only among the parent's generated keys, and no documented path gives an orphan.
- The key seed is `generate_state(1)` of the table's seed sequence; the table's seed comes from the dataset seed and the table's name ([[data-generator]]). An fk value depends on its parameters, the referenced `pk` column and its table's rows, the seed, its own table's name, its column name and the row index; two child tables with the same fk column name and reference hold different fk sequences. The parent value is rebuilt from its `pk` definition, so parent and child can be generated in separate processes.
- Uniform selection is the default; positive `skew` applies a Zipf distribution over permuted parent ranks so hot keys are scattered. An `fk` may carry `apply`; a `pk` may not. A `pk` takes no modifier. An `fk` takes `null_rate` in `DataGenerator.from_dataset`: every non-null value exists in its parent, the non-null rows hold the values the same table gives without `null_rate`, and an integer key column becomes `Int64` with `pd.NA` (a formatted key stays `string[pyarrow]`). `SparkGenerator.from_dataset` refuses it with `unknown_param`, its fix naming `DataGenerator.from_dataset`; both refuse the anomaly keys on an `fk`.
- Optional `born_before` is a mapping of exactly `parent_start`, `parent_rate`, `child_start` and `child_rate`; any other key, `method` included, is refused. Each is a Python `int` or `float` (a `float` subclass such as NumPy's float64 included): an integer may be of any size, a float must be finite, and rates are positive; booleans, NumPy integers, Decimal and Fraction values are refused.
- For child row `j`, eligible parents are the inclusive, clamped count whose event time `parent_start + i / parent_rate` is at or before `child_start + j / child_rate`. Exact rational arithmetic keeps accepted large integers and small rates defined.
- The eligible count never decreases with the row index, so child row 0 is the worst row. `DataGenerator.from_dataset` refuses, with `SpecValidationError` naming the column, a table whose row 0 has no eligible parent when it builds the table, the record's fix naming `born_before` ([[data-generator]]); `SparkGenerator.from_dataset` generates no row when it builds, and its `get_df` raises `RandEngineError` naming the FK column.

## Continuity and boundaries

- `get_df` starts key indexes at zero for every call. `stream_dict` and `writeStream` advance them across microbatches; a multi-file batch advances them across its parts. A stream of a dataset table emits microbatches of the table's `rows`, its `pk` running past `rows`, while a child references only the parent's first `rows` keys.
- `SparkGenerator` applies the shared key authority to the source indexes carried through its partitions. With the same explicit seed and dataset, pandas and Spark produce the same key values independent of Spark partition count; the seed affects key columns only ([[spark-generator]], [[rand-spec-grammar]]).
- An int-named `pk` column cannot be referenced from a JSON document, whose keys are text.
- No database read, lookup SQL, checkpoint table, watermark or retained key state participates in relations. The SQLite writer is an output-only sink and never supplies values to generation ([[writers-and-streaming]]).
