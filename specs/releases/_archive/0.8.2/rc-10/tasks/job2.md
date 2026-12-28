# Job 2 — catalog and engine, unwired (wave 2)

Waits on: Job 1.

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J2.T1 | sr | AC59.1-59.3, AC62.4 | `tests/test_1_catalog.py` | RED: params equal the `gen_*` signature through `arg`; no parameter is a column key; defaults equal the signature; the Spark overlay holds only the listed differences; every entry has `out`; every flat `example` validates; `call_args` of an `fk` with a flat `parent` and of a `compose` whose parts use renamed parameters (`true_rate`, `slot`, a nested part) equals the nested `{'method', 'kwargs'}` form `core/_keys.py:128,148` and `gen_complex_distincts` read, the arg map applied to each part recursively (this is where AC62.4's nesting is tested; J2.T4 makes it pass) (the name-equals-`METHODS` clause waits for the rename, J5.T2) |
| J2.T2 | sr | AC59.1 | `rand_engine/validators/catalog.py` | `Method`/`Param`/domain types, `COLUMN_KEYS`, `is_declared_scalar`; entries `integer, float, normal, boolean, digit_string, epoch_seconds, exponential, lognormal` |
| J2.T3 | sr | AC59.1 | `rand_engine/validators/catalog.py` | entries `poisson, zipf, constant, uuid4, choice, weighted_choice, date_text`; named checks date bounds, float lattice |
| J2.T4 | sr | AC59.1, AC62.4 | `rand_engine/validators/catalog.py` | entries `choice_map, weighted_choice_map, choice_levels, compose, pk, fk`; `renamed` data; `call_args` (nests `parent` and each of `parts`, applying the arg map and the method key to each part recursively); Spark overlay |
| J2.T5 | sr | AC60.1, AC60.2 (accept and refuse), AC61.3, AC64.4 | `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f1_corpus_right.py`, `tests/test_1_spec_validator.py` | RED: 36 probe specs (the audit's plus the 14 of `tests/fixtures/f1_data_generator_specs_wrong.py`) and the 21 validator-family ledger repros, each `(spec, code, column, path)`; valid specs accepted; NumPy and Spark verdicts agree except named overlay cases; `CODES` has the 17 members; two crc32-equal names give `key_rule` |
| J2.T6 | sr | AC60.1 | `rand_engine/validators/spec_validator.py` | structure, unknown, renamed, `legacy_kwargs`, missing, wrong type, did-you-mean (`difflib.get_close_matches(name, known, n=1)`, default cutoff), records |
| J2.T7 | sr | AC60.1, AC61.4 | `rand_engine/validators/spec_validator.py` | domain data, named checks, `cols`, duplicate outputs, crc32 collision, nested `parts` |
| J2.T8 | sr | AC60.1, AC60.2 | `rand_engine/validators/spec_validator.py` | pk/fk key rules, Spark overlay, `engine="spark"` |

Order: T1 and T5 together; T2, T3, T4 in turn (one file); T6, T7, T8 in turn after T4 and T5. Each ~100 lines (est; the engine bound above).

Done when, per task: `verify:`; `python -m pytest -q -p no:cacheprovider tests/test_1_catalog.py tests/test_1_spec_validator.py`; nothing under `rand_engine/` imports `catalog.py` or `spec_validator.py` yet; `wc -l` of both files is reported against the PLAN's ~380 and ~330 estimates.
