# Job 5 — residue of the reviews

Wave 2, beside the end of Job 2. Rulings D17, E14, E18 and intake 507, 535 to 539. One agent, `wt-main`. RED first, one small commit per item.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J5.T1 | sr | AC107.1 | `tests/integrations/test_public_api.py`, `rand_engine/validators/arguments.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py` | the three odd paths and counts of intake 539 | Job 1 |
| J5.T2 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/file_handler.py` | `append` onto a corrupt, unreadable or wrong-codec file: `RandEngineError` with a fix, the file untouched | J5.T1 |
| J5.T3 | sr | AC107.1 | `tests/test_4_rand_specs_helpers.py`, `rand_engine/examples/common_rand_specs.py` | `RandSpecs.faker_pool`: wrong arguments refused by the judges of `arguments.py` | Job 1 |
| J5.T4 | sr | AC115.1 | `tests/test_endtoend.py`, `benchmarks/endtoend.py`, `docs/benchmark.md` | one rule for a small lead; a `--small` page without charts it does not have | Job 3 |
| J5.T5 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `rand_engine/core/_np_core.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/validators/catalog.py` | a mix of `np.datetime64` and another NumPy scalar is judged before Arrow sees it | — |
| J5.T6 | sr | AC107.1 | `tests/test_2_data_generator.py`, `rand_engine/main/_rand_generator.py` | `apply` runs on the column's output when `cols` renames it | — |
