# Job 11 — `date`, `timestamp`, `decimal` on Spark

Wave 6; waits on Job 10 (the corpus files). Tasks run in series: REDs first. B9: the three methods run on Spark; ordinary Spark columns stay unseeded and Spark takes no modifier (`null_rate` on the new methods is `unknown_param` on Spark, as for every Spark column). The catalog rows flip from NumPy to BOTH in the last source task, so a validated spec always generates. `date`: Spark `DateType`; `timestamp`: `TimestampType`, whole seconds; `decimal`: `DecimalType(p, s)` with `p, s` from the one `decimal_type` helper of `_np_core.py`; the lattice width above 2**53 is refused on Spark by a Spark check mapped over the NumPy `decimal_lattice` check. Waits on Job 10 also for the Job-10 corpus counts. Precondition of J11.T2's table rows: the operator's approval of the SPEC carrying it.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J11.T1 | sr | AC79.6, AC80.5 | `tests/test_3_spark_generator.py` | RED `test_spark_date_and_timestamp_types_and_ranges_hold_under_two_session_time_zones` (session zones `UTC` and `America/Sao_Paulo`: every timestamp's epoch second in `[start, end)`, every date in `[start, end)` by UTC day) and `test_spark_decimal_type_and_values_lie_on_the_lattice` (`DecimalType(p, s)`, values on the lattice within the bounds). | — |
| J11.T2 | sr | AC79.1, AC79.7, AC80.1, AC80.6 | `tests/test_1_catalog.py`, `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py` | RED. Table rows: `test_1_spec_validator.py:66-71` counts re-pinned to the rows this task adds; the Spark method-set literal of `test_engines_name_spark_exactly_for_the_spark_methods` gains `date`, `timestamp`, `decimal`; the catalog rows' engines are NumPy and Spark; corpus: `null_rate` on the three is `unknown_param` on Spark and accepted on NumPy; on Spark only, a decimal lattice width above 2**53 is `out_of_domain` at `<c>.max`. | J11.T1 |
| J11.T3 | sr | AC79.6, AC80.5 | `rand_engine/core/_spark_core.py` | ADD `SparkCore.gen_date`, `gen_timestamp`, `gen_decimal`: the `epoch_seconds` Spark draw cast to `date` and `timestamp`; decimal from the integer lattice drawn as a long and cast to `DecimalType(p, s)`. Owner T1. | J11.T2 |
| J11.T4 | sr | AC79.6, AC80.5 | `rand_engine/main/spark_generator.py` | `get_df` maps the three methods to those gens and the schema types. Owner T1. | J11.T3 |
| J11.T5 | sr | AC79.1, AC80.1 | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py` | The three catalog rows flip to BOTH; the Spark width check (`decimal_lattice_spark`, lattice width above 2**53) is mapped over `decimal_lattice` through the catalog's Spark `checks` overlay. Owner T2. | J11.T4 |
| J11.T6 | jr | AC88.6 | `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` | Run `python scripts/catalog_artifacts.py`; commit the regenerated artifacts (the Spark column now says yes for the three); drift tests green. | J11.T5 |

Net-line estimate (source): about +60.

Delivered where it differs from a row (the reconcile, 2026-12-15; reasons: the grill record of the PLAN's Sources, under each ruling id, and SPEC §7; the approved rows above stay as written):

- J11.T2 (B52): `SPARK_OVERLAY` gains `"decimal": {"checks": {"decimal_lattice_spark": "decimal_lattice"}}`; `..._run_on_numpy_only` is renamed `..._run_on_numpy_and_spark`; the width example uses `max` 10**14, so the wrong-corpus counts did not move.
