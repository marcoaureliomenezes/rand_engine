# Job 9 — the wave-1 findings: budget chunks typed by their own values

Wave 3; waits on Jobs 1, 3, 4 and 5 (Job 5's `data_generator.py` and `tests/test_6_stream_objects.py`, C13). FR89, FR91, FR92 (C8, C12, C13, C14; intake 475-477, 482, 485). Reviewed APPROVED at `74c0fee` (verdict 2026-12-26T021014Z). The tasks below are the commits that landed.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J9.T1 | sr | AC92.12 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/_writer_batch.py` | A chunked JSON save of a mixed-type column has the bytes of no budget; only `maxRowsPerBatch` refuses a JSON column with no schema (`306db13`, `a22cd2e`). | — |
| J9.T2 | sr | AC92.9 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/_writer_batch.py` | A drift only a budget chunk raises names `max_memory=None` (`6c820cb`, `5d299c4`). | J9.T1 |
| J9.T3 | sr | AC92.13 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/_writer_batch.py` | A failed SQLite save or append to a new path leaves no file (`93c3857`, `1a9b576`). | J9.T2 |
| J9.T4 | sr | AC89.6 | `tests/test_benchmarks.py`, `benchmarks/speed.py` | A row the base refuses keeps one line of its error (`384d687`, `bc3f3e4`). | — |
| J9.T5 | sr | AC89.4 | `tests/test_1_spec_validator.py`, `rand_engine/validators/spec_validator.py` | The pooled weight check leaves all-zero to each pool and tests a pair once (`07a73d2`, `febc66f`). | — |
| J9.T6 | sr | AC91.3, AC92.3 | `tests/test_4_rand_specs_helpers.py`, `tests/test_5_memory_budget.py` | Pins `decimal32`, `decimal64` and the refused scale 19; the every-method case chunks 100,001 rows (`3f655ab`). | — |
| J9.T7 | sr | AC92.12 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py` | A budget chunk that would change a value is refused and the destination keeps what it held (`0850197`, `1d74e8a`). | J9.T3 |
| J9.T8 | sr | AC92.12 | `tests/test_5_memory_budget.py`, `tests/test_6_stream_objects.py`, `rand_engine/main/data_generator.py`, `rand_engine/file_handlers/_writer_batch.py` | `stream_dict` takes the same refusal; a SQLite table filled in budget chunks declares the types `max_memory=None` declares (`4da2b29`, `5b52ab9`). | J9.T7 |
| J9.T9 | sr | AC92.1, AC92.6, AC92.12 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/_memory.py`, `rand_engine/file_handlers/file_handler.py` | `chunk_rows` returns near-equal chunks; text is one kind whatever dtype carries it; plain pools save above the budget what no budget saves (`4d4895a`, `74c0fee`). | J9.T8 |

Outcome (intake 486, 487): 3,834 plain-spec pairs, 0 refused by the budget alone; `plan()` agrees with the writers in 200 of 200; the residues of C15 are D92.14.
