# PLAN — Release: 0.8.2, candidate 13

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-13/SPEC.md`

Sources: the as-is review `.dadaia/reports/rand-engine/2026-12-24-rc13-asis.md` (read at `c66ccc4`), the grill record `.dadaia/reports/rand-engine/2026-12-24T131000Z-main-thread-grill-rc13-memory.md` (rulings 43-53, C1-C15), the chunk study `.dadaia/reports/rand-engine/2026-12-15-chunk-study/STUDY.md`, the proposed ADR 0009 (memory budget). Line numbers were read at `c66ccc4`.

## 1. As-is review

Bug history: ledger and archive rows of the touched units (`_np_core.py` 11, `speed.py` 3, writers 8, `data_generator.py` 3, `cli.py` 4, `spec_validator.py` 1). Two new records, both fixed here: `integer-small-int-values-depend-on-batch-size` (Job 2), `speed-gate-base-rows-all-absent` (Job 1).

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `file_handlers/_writer_batch.py` `save`, `_stage_files`, `_save_sqlite` | chunks only on `maxRowsPerBatch` (:362); SQLite one frame | 4 | UPDATE | the limit comes from the one decider; SQLite loops |
| `file_handlers/_writer_stream.py` `start`, `trigger` | one frame per pass; `frequency` is a period | 4 | UPDATE | same batch loop; rename (47) |
| `main/data_generator.py` ctor, `get_df`, `stream_dict`, `_file_seam`, `wrapped_df_generator` | no budget; a plumbing method is public | 3 | UPDATE | owns `max_memory`, the sample and `plan`; rename (47) |
| `file_handlers/_memory.py` | — | 0 | ADD | no unit can carry one chunk decision for `get_df`, writers and stream |
| `utils/stream_handler.py` `sleep_to_contro_throughput` | sleeps per record | 0 | UPDATE | per microbatch; operator code, named by the backlog entry (invariant 12) |
| `core/_np_core.py` `gen_ints` (:205) | draws in the column's dtype; small types lose buffered bits | 11 (file) | UPDATE | ruling 45 approves the function by name |
| `examples/common_rand_specs.py` `_schema_recipe` | dates become text; zoned timestamp and decimal refused | 0 | UPDATE | ruling 38 |
| `cli.py` | `list`, `get-started`, `generate` | 4 | ADD `benchmark` | the backlog entry asks for it |
| `benchmarks/speed.py` `serve`, `run` | a module-level import the base lacks; green with 0 rows compared | 3 | UPDATE | the record; the implementer's lineage decides fix or REBUILD |
| `validators/spec_validator.py` `_map_weights` (:300) | a bad pair hides the cross-pool sum record | 1 (file) | UPDATE | intake 461 |
| `main/spark_generator.py` ctor and attribute | `metadata` (read by `evals/_check.py:112`, `tests/test_3_spark_generator.py:29`) | 0 | UPDATE | rename (47, 52) |
| `validators/exceptions.py` `FileWriterError` | never raised | 0 | DELETE | ruling 47 |
| `docs/benchmarks.json` | the rc-5 record | 3 (`speed.py`) | UPDATE | intake 421 |

### 1.1 Authorities

| question | authority | consults | deleted |
|---|---|---|---|
| how many rows per frame | `file_handlers/_memory.chunk_rows` | batch, stream and SQLite writers, `get_df`, `stream_dict`, `plan` | none (`maxRowsPerBatch` overrides it) |
| bytes per row | the `row_bytes` of `DataGenerator._file_seam` | the above | — |
| stream pacing | `StreamHandler.sleep_to_contro_throughput` | `stream_dict` | the per-record sleep |
| Arrow type to method | `_schema_recipe` | `from_schema` | the `date_text` recipes |

## DAG

| job | content | FR | waits on | wave | W: |
|---|---|---|---|---|---|
| Job 1 | records and residue, speed bug | FR89 | — | 1 | `docs/benchmarks.json`, `docs/BENCHMARKS.md`, `benchmarks/speed.py`, `.github/workflows/benchmarks.yml`, `rand_engine/validators/spec_validator.py`, `tests/test_benchmarks.py`, `tests/test_9_cli.py`, `tests/test_1_spec_validator.py` |
| Job 2 | small-int bug | FR90 | — | 1 | `rand_engine/core/_np_core.py`, `tests/test_0_np_core.py` |
| Job 3 | `from_schema` | FR91 | — | 1 | `rand_engine/examples/common_rand_specs.py`, `tests/test_4_rand_specs_helpers.py`, `docs/5_RECIPES.md` (C6) |
| Job 4 | budget, chunking, refusal, `plan`, `_batch_def` | FR92, FR95 (one rename) | — | 1 | `rand_engine/file_handlers/_memory.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py`, `rand_engine/main/data_generator.py`, `tests/test_5_memory_budget.py`, `tests/test_2_data_generator.py`, `tests/test_8_consistency.py`, `tests/integrations/test_public_api.py` |
| Job 5 | stream rate | FR93 | Job 4 | 2 | `rand_engine/utils/stream_handler.py`, `rand_engine/main/data_generator.py`, `tests/test_6_stream_objects.py`, `docs/1_DATA_GENERATOR.md`, `docs/5_RECIPES.md` |
| Job 6 | `benchmark` verb | FR94 | Jobs 1, 4 | 2 | `rand_engine/cli.py`, `tests/test_9_cli.py` |
| Job 7 | three renames and the deletion | FR95 | Job 4 | 2 | `rand_engine/main/spark_generator.py`, `rand_engine/file_handlers/_writer_stream.py`, `rand_engine/validators/exceptions.py`, `evals/_check.py`, `tests/test_3_spark_generator.py`, `tests/test_5_files_write_stream.py`, `tests/test_docs.py`, `tests/integrations/test_public_api.py`, `tests/integrations/test_eval_check.py`, `evals/tasks/writers-and-streaming/tests/solution/solve.py`, `docs/errors.md`, `docs/3_WRITING_FILES.md`, `skills/rand-engine/SKILL.md` |
| Job 9 | the wave-1 findings: budget chunks typed by their own values, near-equal chunks, residue | FR89, FR91, FR92 | Jobs 1, 3, 4, 5 | 3 | `benchmarks/speed.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_memory.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/main/data_generator.py`, `rand_engine/validators/spec_validator.py`, `tests/test_1_spec_validator.py`, `tests/test_4_rand_specs_helpers.py`, `tests/test_5_memory_budget.py`, `tests/test_6_stream_objects.py`, `tests/test_benchmarks.py` |
| Job 10 | the closing residue: six private names, `writer-mode-annotated-callable`, rate and budget refusals, docstrings | FR92-FR95 | Jobs 5, 9 | 4 | `rand_engine/cli.py`, `rand_engine/file_handlers/_memory.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_stream.py`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/utils/stream_handler.py`, `tests/integrations/test_public_api.py`, `tests/test_1_catalog.py`, `tests/test_3_spark_generator.py`, `tests/test_5_memory_budget.py`, `tests/test_6_stream_objects.py`, `tests/test_9_cli.py`, `tests/test_docs.py` |
| Job 8 | docs, skill, llms, CHANGELOG | FR96 | Jobs 5, 6, 7, 10 | 5 | `docs/1_DATA_GENERATOR.md`, `docs/errors.md`, `docs/3_WRITING_FILES.md`, `docs/compatibility.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt`, `README.md`, `CHANGELOG.md` |

Five waves, at most four agents (wave 1: Jobs 1-4; wave 2: Jobs 5-7; wave 3: Job 9; wave 4: Job 10; wave 5: Job 8; C8, C11, C13). Two writes outside the planned sets, each ruled: C5 (Job 2 re-pins literals in `tests/test_0_py_core.py` and `tests/test_1_spec_validator.py`, beside Job 1's other lines of the latter) and C10 (Job 7 edits the `writeStream` docstring of `rand_engine/main/data_generator.py`, beside Job 5's other lines); the second to merge synced. The `wrapped_df_generator` rename sits in Job 4, which rewrites every caller of the method; in Job 7 it would force a fourth wave on `data_generator.py`.

The ledger is written by no job: the two `bugs.py resolve` commits land on the `wt-rc` after Job 1 and Job 2 merge (two jobs of one wave may not share `BUGS.jsonl`).

## 3. Gates

Settled, nothing new: the repo's `verify:` line per job merge, the task gate (a task merge refuses a commit mixing tests and source), one review per job merge, CI on push. Each job runs a test tree first (all its RED tasks, one commit each), then a source tree (all its source tasks, one commit each). An implementer's done: the job's test files, then `pytest tests/` as `verify:` runs it, then the self-check of `dd-release-implementation`.

## 4. Risks

- The speed gate compares only the rows the 0.8.1 base runs (today: `uuid4`). Job 4's sample costs about 2 ms per `get_df` above 100000 rows; the Job 4 implementer times one `int32` `get_df` of 1000000 rows before and after and states both.
- The estimate factors are one machine's (ruling 44, C1); they live in `_memory.py` with that comment.
- Seeded values: `int8`, `uint8`, `int16`, `uint16` change once (45). Above the budget: `zipf`, multi-part `compose`, per-chunk `transformers`, mixed-type drift (46).
