# Job 5 — the CLI and scripts records

Wave 2; waits on Job 3 (it wrote `dataset.py`). Tasks run in series in table order. Precondition of J5.T1 and J5.T2: the operator's approval of the SPEC carrying their table rows. The generated artifacts of T8 are the six `scripts/catalog_artifacts.py` writes. Intake 398 (AC87.12) is a no-change ruling (B18): no task; the closure summary records the `rand-engine list` start time.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J5.T1 | jr | AC87.2 | `tests/test_8_consistency.py` | Table row `:206` `test_event_time_fk_is_seeded_and_continuous_through_parts_and_streams`: its stream half (`:220`) streams from a copy of the dataset whose `orders` table has `rows` 2, so its records cross microbatches. Hand-back: the revert check (`offset += size` set to `offset += 0` turns it red). | — |
| J5.T2 | sr | AC87.8, AC87.17 | `tests/test_9_cli.py` | RED. Table row `:422-550`, the 8 sites `not exists() or iterdir() == []` become `not exists()`; new `test_generate_rows_minus_one_exits_1_with_one_error_line_and_no_out_directory`. `git grep -n "iterdir()) == \[\]" tests/test_9_cli.py` prints nothing. | J5.T1 |
| J5.T3 | sr | AC87.6, AC87.7, AC87.10 | `tests/test_9_cli.py` | RED: a refused file stem (`CON.json`, `orders.v2.json`) prints the record the dataset check gives a table of that name, the device and alphabet cases with different `fix`; `[1, 2]`, `null`, `{}`, `{"tables": []}` without `--rows` exit 1 with one line per record of `check`, a valid column map without `--rows` still exits 2; a file of invalid UTF-8 bytes joins the unreadable-file loop (exit 1, one `error:` line). | J5.T2 |
| J5.T4 | sr | AC87.13 | `tests/test_9_cli.py` | RED: the cp1252 console test (`:120`) gains `generate` with a CJK `--out`: exit 0, every table file written, the paths printed escaped. | J5.T3 |
| J5.T5 | sr | AC87.7, AC87.8, AC87.10, AC87.17 | `rand_engine/cli.py` | `generate` refuses before it creates the `--out` directory (rows below 1, bad documents, unreadable and non-UTF-8 files), non-dict documents go through `check`. Owner `tests/test_9_cli.py` (T2, T3). | J5.T4 |
| J5.T6 | sr | AC87.6, AC87.11, AC87.13 | `rand_engine/cli.py` | `cli.py:60-61`: the illegal-stem message is the dataset check's record for that name; the stdout handler is set under `if hasattr(sys.stdout, "reconfigure"):` (:73); the CJK path prints escaped. Owner `tests/test_9_cli.py` (T3, T4). | J5.T5 |
| J5.T7 | sr | AC87.5, AC87.9, AC87.16 | `tests/test_docs.py` | RED: the table-name pattern is one constant of `rand_engine/validators/dataset.py` imported by `scripts/catalog_artifacts.py` (the generated schema byte-identical); a derivation partition with `columns` made optional in `TABLE` flips the schema's `required` and `TableSpec`'s `Required` together and `types()` overlays only the value type; with `jsonschema`, the schema refuses an fk in a plain column map (`rows: 2.0` stays a library refusal only: 2.0 is an integer to a JSON Schema, intake 329). | J5.T6 |
| J5.T8 | sr | AC87.5, AC87.9, AC87.16, AC88.6 | `rand_engine/validators/dataset.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` | One constant for the alphabet (`dataset.py:15`, `catalog_artifacts.py:87`); `types()` (:119-122) stops restating the Required flag; the schema refuses an fk in a plain column map; run `python scripts/catalog_artifacts.py` and commit the regenerated artifacts (only these files change). Owner `tests/test_docs.py` (T7). | J5.T7 |

Net-line estimate: -5.

Delivered where it differs from a row (the reconcile, 2026-12-15; reasons: the grill record of the PLAN's Sources, under each ruling id, and SPEC §7; the approved rows above stay as written):

- J5.T3 (B32): `test_generate_column_map_stem_refused_by_the_name_rule` loses its `startswith("error:")` clause (AC87.6 prints the dataset check's record, which has no prefix); `test(J5.T3)` names the ruling.
- J5.T4 (B33): the CJK `--out` test carries no skip (a conditional skip hides a failure).
- J5.T6 (B34): AC87.6's two different fixes are decided by `rand_engine/validators/dataset.py`'s name rule (in the job's write set).
- J5.T7 (B35): `test_schema_accepts_every_valid_json_corpus_spec` is tightened to agree with the library: the schema accepts a right row exactly when it needs no parent table; the count pin stays and the name follows.
