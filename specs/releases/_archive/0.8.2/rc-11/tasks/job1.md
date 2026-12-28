# Job 1 — validator record pass

Wave 1; waits on —. Tasks run in series (one file, `spec_validator.py`, carries four of them). The `test(...)` commits of J1.T5 name main-thread ruling A8 and the operator's approval of SPEC section 6 item 3.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J1.T1 | sr | AC75.5, AC75.6 | `tests/test_1_spec_errors.py` | RED 318 (path once in `str(error)`), 319 (for every record the wrong corpus raises, the same records AC75.5 walks, `fix` is not the message and does not contain it) | — |
| J1.T2 | jr | AC75.5, AC75.6 | `rand_engine/validators/spec_validator.py` | drop the `{path}: ` prefix at the 23 sites; `_bad` takes an action fix; owner `tests/test_1_spec_errors.py` | J1.T1 |
| J1.T3 | sr | AC75.2, AC75.4 | `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_wrong.py` | RED 312 (Spark `digit_string` length 19 and 16, one record each), 314 (`cols` on Spark) | J1.T2 |
| J1.T4 | jr | AC75.2, AC75.4 | `rand_engine/validators/spec_validator.py` | `_spark` overlay, plain-limit branch deleted; `cols` read on NumPy only; owner `tests/test_1_spec_validator.py` | J1.T3 |
| J1.T5 | sr | AC75.3, AC75.14 | `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_wrong.py` | RED 322 and 313: 18 codes, modifier rows to `unknown_param` on both engines, the collision to `stream_collision`; the `test(...)` commit names main-thread ruling A8 | J1.T4 |
| J1.T6 | jr | AC75.3, AC75.14 | `rand_engine/validators/spec_validator.py` | `_excluded` tuple and code, `stream_collision`; owners `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py` | J1.T5 |

Delivered where it differs from a row (reasons: the grill record of the PLAN's Sources, under each ruling id):

- J1.T3 (main thread, 2026-12-08, A20, A21): its first `test(J1.T3)` commit moves three fixes to the action alone; row `cols_of_one_int_twice` takes the Spark `unknown_param` at `c.cols`.
- J1.T4 (main thread, 2026-12-08, A21; intake 351): `_spark` drops the catalog `max` of a Spark-limited parameter (`replace(p, max=None)`) and `_spark_limits` keeps its limit branch, which states the bound ("must be at most 15 on Spark"); `cols` is read on NumPy only.
