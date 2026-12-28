# Job 2 — refusals that say what to change, and the schema

Wave 1. FR109 (not the KB text, Job 1's). One agent, `wt-main`. RED first. Bugs `refusal-texts-mislead`, `schema-accepts-refused-values`: `test(<id>)`, then `refactor(bugs): <id> — REBUILD <unit>` (E17: each `caused_by` is a task). E19 adds `spec-check-ends-the-process-inside-arrow` and `cols-count-skipped-drops-output-silently`, one REBUILD of `_cols`. D109.1, D109.3, D109.7, D109.8 are `test(J2.Tn)` and `feat(J2.Tn)`.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J2.T1 | sr | AC109.1, AC109.3 | `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py` | RED corpus rows; asserts of rows 3, 4, 5 | — |
| J2.T2 | sr | AC109.2 | `tests/test_1_spec_validator.py` | RED schema refusals (`test_docs.py` is Job 4's) | J2.T1 |
| J2.T3 | sr | AC109.1, AC109.3 | `rand_engine/validators/spec_validator.py` | D109.1 to D109.5 | J2.T1 |
| J2.T4 | sr | AC109.2, AC109.4 | `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `docs/methods.md` | D109.6, D109.7, D109.8 | J2.T2, J2.T3 |
| J2.T5 | sr | AC109.2 | `tests/test_1_spec_validator.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/validators/spec_validator.py` | the schema is never stricter than the library (E15); a mixed pool says to write one type | J2.T4 |
| J2.T6 | sr | AC109.1 | `tests/test_1_spec_validator.py`, `rand_engine/validators/spec_validator.py` | `check()` answers any value with records, never with another exception | J2.T3 |

## Tests

- E16: the pools of the three map methods take lists and tuples; D109.3 refuses them only in `choice`, `weighted_choice` and those inside `compose`.

- Row 3: `anomaly_values_alone` leaves `f1_corpus_right.py`; a wrong row gives `missing_param` at `anomaly_rate`. Keep a right row with `anomaly_rate: 0`.
- Row 4: `give min an int`. Row 5: NumPy `check` now yields `("out_of_domain", "c", "c.values")` and `DataGenerator` raises that code; the Spark assert stays. Row 6 is Job 1's.
- `test_1_spec_validator.py` maps corpus ids to counts near line 84: a new wrong row may need its entry.
- AC109.2: the SPEC names `tests/test_docs.py`, which is Job 4's. Its corpus tests already read your rows (`_expressible` may skip some `out_of_domain` ones), so assert each D109.6 value explicitly with `jsonschema` in `test_1_spec_validator.py`. Run `test_docs.py`; do not edit it.
- AC109.3: `date` from `2024-01-01` to `2024-01-02`, 1,000 draws, one distinct day.

## Source

- D109.3, one helper for every NumPy pool: `choice.values`, the keys of `weighted_choice.weights` (a tuple can be a key), the pools of `choice_map`, the values of `weighted_choice_map` pairs, the items of `choice_levels` levels, and the parts of `compose`. Only `list` and `tuple` values are refused; dicts stay (E2), sets and arrays stay as today. Path is `values`, `weights` or `map`. `_spark_pool_problem` keeps its text; one record per path, not two.
- D109.1 (`_modifiers`, `spec_validator.py:165`): `anomaly_values` present and `anomaly_rate` absent, top-level columns whose method takes anomalies. `anomaly_rate: 0` stays legal.
- D109.2 (`_pool_one_type`, line 263): only when the types are exactly `int` and `float`; any other mix keeps "change values".
- D109.4: line 224. D109.5: line 108 ("an int"; keep "a float", "a str"); line 561 `empty_spec: no columns` (line 559, `not_a_dict`, unchanged).
- D109.6, in `_node` and the column schema of the generator: `minItems: 1` on `values` and `parts`; `minProperties: 1` on `weights` and `map`; `step` not `0`; `constant.value` not array or object; `dependentRequired: {"anomaly_values": ["anomaly_rate"]}`. No blanket rule on arrays: `cols` and `anomaly_values` with rate 0 have their own.
- D109.7 and D109.8 only in `reference()` (the writer of `methods.md`), never in a catalog summary: then `llms.txt`, `SKILL.md`, `data-generator.md` and `spark-generator.md` do not move (the first three are Job 4's). If `--check` shows one of them drifted, stop and report. D109.8: `repr` for `None` and `bool`, `json.dumps` as today for the rest (a `repr` of dates and timestamps is unreadable).

## Checks

`pytest tests/test_1_*.py tests/test_2_*.py tests/test_3_spark_generator.py tests/test_docs.py`; `python scripts/catalog_artifacts.py --check` (AC109.4). Grep `docs/`, `README.md`, `skills/` for each old text before changing it (2026-12-27: none found).
