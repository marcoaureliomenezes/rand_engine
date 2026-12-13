# Job 13 — `integer` is int32 on both engines

Wave 8; waits on Job 12 (catalog, corpus, `test_3_spark_generator.py`). Tasks run in series. B7: the default comes from the `NPCore.gen_ints` signature, filled by `SparkGenerator.get_df`; `SparkCore.gen_ints` is untouched (`git diff` of it is empty); the catalog `defaults` overlay and its merge leave. Precondition of J13.T1: the operator's approval of the SPEC carrying its table rows.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J13.T1 | sr | AC85.1, AC85.2 | `tests/test_3_spark_generator.py`, `tests/test_1_catalog.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/test_1_spec_validator.py` | RED. Table rows: `test_3_spark_generator.py:479,487` the 2**53 width specs gain `"int_type": "int64"`; `test_1_catalog.py:50` `SPARK_OVERLAY["integer"]["defaults"]` leaves; `f1_corpus_wrong.py:94` `au_int32_overflow` gets `out_of_domain` at `a.max` on Spark too and its `fix` names `int_type` on both engines, the spec with `int_type: "int64"` applied gets no record. New: no `int_type` gives `IntegerType`, `int_type: "int64"` gives `LongType`, NumPy stays int32. | — |
| J13.T2 | sr | AC85.3 | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py` | DELETE the `defaults` key of the `integer` row (`catalog.py:142`) and the merge (`spec_validator.py:495`); the int32 bound check reads the gen signature default. Grep: no `defaults` in the catalog or `spec_validator.py`. Owner T1. | J13.T1 |
| J13.T3 | sr | AC85.1, AC85.3 | `rand_engine/main/spark_generator.py` | `get_df` (:205-232, the merge at :219-220) fills `int_type` from the `NPCore.gen_ints` signature default. Owner T1. | J13.T2 |
| J13.T4 | jr | AC88.6 | `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` | Run `python scripts/catalog_artifacts.py`; commit any regenerated artifact; drift tests green. | J13.T3 |

Net-line estimate (source): about -20.
