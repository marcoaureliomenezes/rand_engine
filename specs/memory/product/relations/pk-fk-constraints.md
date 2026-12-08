---
slug: pk-fk-constraints
title: PK/FK key columns
tldr: "Stateless pk and fk column methods create related tables from definitions, seeds and row indexes on pandas and Spark, without a checkpoint store."
summary: "A pk is a sequence or deterministic permutation of row indexes; an fk deterministically selects an eligible parent row and rebuilds its pk value. Batch parts, stream microbatches and Spark partitions use source row indexes, so keys remain consistent without shared state."
tags: [keys, referential-integrity, stateless, pk, fk]
sources:
  - rand_engine/core/_keys.py
  - rand_engine/main/_rand_generator.py
  - rand_engine/validators/spec_validator.py
---

## Primary keys

- `pk` is a column method with `sequence` and `permuted` styles. Sequence computes `start + row_index * step`; permuted applies a keyed bijection over a declared domain and then adds `start`.
- Parameters: `style` (`sequence` or `permuted`), `start`, `step` (sequence only, never 0), `domain` and `key` (permuted only; `domain` in `[1, 2^62]` with `start + domain` inside int64). An optional `format` template with exactly one integer replacement field renders either style as strings. A rule a key value breaks is `key_rule` ([[rand-spec-grammar]]). A `pk` value does not depend on the generator seed and is unique while the validated domain and int64 guards hold.

## Foreign keys

- `fk` receives a flat parent `pk` column spec in `parent`, `parent_size` (at least 1, at most a permuted parent's `domain`) and optional non-negative `skew`; a parent that is not a `pk` is `key_rule`. The column may carry `apply`; a `pk` may not, and neither takes `null_rate` or the anomaly keys.
- The key seed derived from the generator seed, the column name, the full FK definition and the child row index select a parent row. The parent value is rebuilt from its `pk` definition, so parent and child can be generated in separate processes.
- Uniform selection is the default; positive skew applies a Zipf distribution over permuted parent ranks so hot keys are scattered.
- Optional `born_before` is a mapping of exactly `parent_start`, `parent_rate`, `child_start` and `child_rate`; any other key, `method` included, is refused. Each is a Python `int` or `float` (a `float` subclass such as NumPy's float64 included): an integer may be of any size, a float must be finite, and rates are positive; booleans, NumPy integers, Decimal and Fraction values are refused.
- For child row `j`, eligible parents are the inclusive, clamped count whose event time `parent_start + i / parent_rate` is at or before `child_start + j / child_rate`. Exact rational arithmetic keeps accepted large integers and small rates defined.
- The eligible count never decreases with the row index, so child row 0 is the worst row. `DataGenerator` refuses at construction, with `SpecValidationError` naming the column, a spec whose row 0 has no eligible parent ([[data-generator]]); on `SparkGenerator`, which generates no row at construction, a child with no eligible parent raises `RandEngineError` naming the FK column at generation.

## Continuity and boundaries

- `get_df` starts key indexes at zero for every call. `stream_dict` and `writeStream` advance them across microbatches; a multi-file batch advances them across its parts.
- `SparkGenerator` accepts both key methods and applies the shared key authority to the source indexes carried through its partitions. With the same explicit seed and spec, pandas and Spark produce the same key values independent of Spark partition count; the seed affects key columns only ([[spark-generator]], [[rand-spec-grammar]]).
- No database read, lookup SQL, checkpoint table, watermark or retained key state participates in relations. The SQLite writer is an output-only sink and never supplies values to generation ([[writers-and-streaming]]).
