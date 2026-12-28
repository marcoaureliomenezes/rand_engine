# Job 10 — the closing residue

Wave 4; waits on Jobs 5 and 9. FR92-FR95 (ruling 53; C11, C15; intake 478-480; bug `writer-mode-annotated-callable`). Reviewed APPROVED at `3d6a404` (verdict 2026-12-26T023144Z). The tasks below are the commits that landed.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J10.T1 | sr | AC95.5 | `tests/integrations/test_public_api.py`, `tests/test_1_catalog.py`, `tests/test_3_spark_generator.py`, `tests/test_docs.py`, `rand_engine/main/spark_generator.py`, `rand_engine/main/data_generator.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py` | The six internal names of ruling 53 are private (`9e1f71a`, `19d3ebf`). | — |
| J10.T2 | sr | AC95.6 | `tests/integrations/test_public_api.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_stream.py` | Bug `writer-mode-annotated-callable`: every chainable writer method is annotated as returning the writer (report `c68defb`, `e58d759`, fix `e015360`, resolve `db754eb`). | J10.T1 |
| J10.T3 | sr | AC93.4 | `tests/test_6_stream_objects.py`, `rand_engine/main/data_generator.py`, `rand_engine/utils/stream_handler.py` | `stream_dict` refuses a rate that is not a usable number and times by `time.monotonic` (`5dc9b0c`, `cb6f1a8`). | J10.T2 |
| J10.T4 | sr | AC92.2 | `tests/test_5_memory_budget.py`, `rand_engine/file_handlers/_memory.py` | A budget text of thousands of digits gives the `max_memory` error (`93a8e4e`, `e6ed16d`). | — |
| J10.T5 | sr | AC94.4 | `tests/test_9_cli.py`, `rand_engine/cli.py` | `--max-memory`'s help states the units; `generate` and `benchmark` share one error tail (`69b23f9`, `f824510`). | — |
| J10.T6 | sr | AC96.5 | `rand_engine/main/data_generator.py`, `rand_engine/file_handlers/_writer_stream.py` | Docstrings state the budget's chunk typing, the C15 residues and when `apply` sees 100 extra rows (`79e6fed`). | J10.T3 |
| J10.T7 | sr | AC92.5, AC92.13, AC94.4 | `tests/test_9_cli.py`, `tests/test_5_memory_budget.py` | The benchmark writes its three files at the planned peak; one sample per refused `get_df`; a chunked microbatch sleeps once for its size (`3d6a404`). | J10.T5 |

Left for rc-14's first job (intake 488, 490): `writeStream`'s timeout by `time.time()`; `DataGenerator.size` and `.transformers` declare no return type; a NumPy `float32` rate; the shared CLI tail hiding a library defect; a 19-digit padded budget text; the unused `Callable` import and the unread `_microbatch_def` in `writer.py`.
