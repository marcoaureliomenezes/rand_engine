# PLAN — Release: 0.8.2, candidate 15

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-15/SPEC.md`

Sources: as-is `.dadaia/reports/rand-engine/2026-12-27-rc15-asis.md` (read at `65b88fc`), grill `2026-12-27-main-thread-grill-rc15.md` (rulings 64-69, E1-E12). Approved by ruling 68 as four parallel jobs (E12); Jobs 5 to 11 came later and were approved by ruling 72, which froze the scope. Line numbers are those of `65b88fc`; no source or docs file has changed since.

## 1. As-is review

Bug history: the raw-error shape was fixed five times, one argument each (`plan` format, rates, format/compression/table, parquet compression, validator kwargs). Spec content has an owner (`spec_validator.check`); call arguments have none.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| seed, path, transformers, size, interval, rate checks | spread or absent | 5 (the class) | REBUILD into `validators/arguments.py` | a sixth per-argument patch would be a layer |
| `file_handler._documented` and the option checks | judged in five places | 2 | REBUILD, one table | same |
| `data_generator.stream_dict` | hangs on size 0 and no columns; arrays for lists with null | 4 new | UPDATE | three one-place changes; `StreamHandler` untouched |
| `file_handler.py` writer classes | `_open` and release written twice | 0 | UPDATE (shared base) | only if the diff is negative |
| `spec_validator.py`, `catalog_artifacts.py` | wrong texts; schema looser | 2 new | UPDATE | rules exist |
| `NPCore.gen_booleans`, `_memory.MIN_CHUNK` | 3.3 times raw; 1,000-row chunks | 0 | UPDATE | measured; by name (66) |
| `poisson_lam_supported`, `__main__` blocks | no caller | 0 | DELETE | dead |
| `benchmarks/endtoend.py` | gaps with a false reason; no small mode | 0 | UPDATE | E9 |
| pages, `llms.txt`, `evals/_check.py` | no stability page; blocks fail alone; 13 old names unseen | — | UPDATE; `docs/stability.md` ADD | no page can carry the promise |

### 1.1 Authorities

| question | authority | consults | deleted |
|---|---|---|---|
| is a call argument legal | `validators/arguments.py` | both generators, `from_dataset`, both writers, `cli.py` | `resolve_size` in `data_generator.py`, the inline rate check |
| is an option value legal | `file_handler._documented` | the writer classes, SQLite | `_positive_integer`, the `sep`/`index`/`orient`/`table` checks |
| is a spec legal | `validators/spec_validator.py` | the schema generator | — |
| old method names | `catalog.RENAMED_METHODS` | `evals/_check.py` | — |

## DAG

| job | content | FR | waits on | wave | who | W: |
|---|---|---|---|---|---|---|
| Job 1 | call arguments, silent cases, streams | FR107, FR108, D111.2 | — | 1 | sr | `tests/integrations/test_public_api.py`, `tests/test_2_data_generator.py`, `tests/test_5_files_write_batch.py`, `tests/test_1_dataset.py`, `tests/test_6_stream_objects.py`, `rand_engine/validators/arguments.py`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/validators/dataset.py`, `rand_engine/cli.py`, `rand_engine/__init__.py`, `docs/reference.md`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py` |
| Job 2 | refusal texts, schema | FR109 | — | 1 | sr | `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py`, `rand_engine/validators/spec_validator.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `docs/methods.md` |
| Job 3 | booleans, chunk floor, dead code, harness | FR110, D111.1, FR115 | — | 1 | sr | `tests/test_0_np_core.py`, `tests/test_5_memory_budget.py`, `rand_engine/core/_np_core.py`, `rand_engine/core/_py_core.py`, `rand_engine/file_handlers/_memory.py`, `tests/test_endtoend.py`, `benchmarks/endtoend.py`, `docs/benchmark.md` |
| Job 4 | stability page, readers, agents; merged last | FR112, FR113, FR114 | Jobs 1, 2, 3, 5 | 3 | sr | `tests/test_docs.py`, `tests/integrations/test_eval_check.py`, `evals/_check.py`, `docs/stability.md`, `docs/compatibility.md`, `docs/errors.md`, `mkdocs.yml`, `rand_engine/llms.txt`, `CHANGELOG.md`, `README.md`, `docs/data-generator.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `docs/keys.md`, `docs/recipes.md`, `docs/why.md`, `pyproject.toml`, `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py` |
| Job 5 | residue of the reviews | FR107, FR115 | Jobs 1, 3 | 2 | sr | `tests/integrations/test_public_api.py`, `rand_engine/validators/arguments.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py`, `tests/test_5_files_write_batch.py`, `tests/test_4_rand_specs_helpers.py`, `rand_engine/examples/common_rand_specs.py`, `tests/test_endtoend.py`, `benchmarks/endtoend.py`, `docs/benchmark.md`, `rand_engine/core/_np_core.py`, `rand_engine/validators/catalog.py`, `tests/test_2_data_generator.py`, `rand_engine/main/_rand_generator.py` |
| Job 6 | finding batch of the pages | FR112, FR113, FR107 | Job 4 | 4 | jr | `docs/stability.md`, `docs/compatibility.md`, `CHANGELOG.md`, `rand_engine/llms.txt`, `README.md`, `docs/data-generator.md`, `docs/errors.md`, `docs/keys.md`, `docs/recipes.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `CONTRIBUTING.md`, `tests/test_docs.py`, `tests/test_9_cli.py`, `rand_engine/cli.py` |
| Job 7 | the red runs on Windows and macOS | FR107, FR108, FR112 | Jobs 2, 5, 6 | 5 | sr | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py`, `tests/integrations/test_public_api.py`, `tests/test_1_spec_validator.py`, `rand_engine/validators/**`, `docs/compatibility.md`, `CHANGELOG.md`, `skills/rand-engine/SKILL.md`, `rand_engine/validators/exceptions.py`, `rand_engine/file_handlers/_writer_batch.py` |
| Job 8 | the finding batch of the file edge | FR107 | Job 7 | 6 | sr | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py` |
| Job 9 | refusals, schema and types | FR109 | Job 8 | 7 | sr | `rand_engine/validators/**`, `rand_engine/core/**`, `tests/test_1_*.py`, `tests/test_2_*.py`, `rand_engine/file_handlers/file_handler.py`, `tests/test_5_files_write_batch.py`, `rand_engine/main/data_generator.py`, `tests/test_5_empty_schema.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/methods.md`, `docs/errors.md` |
| Job 10 | pages, site, texts for agents | FR113, FR114 | Job 8 | 7 | sr | `docs/recipes.md`, `docs/keys.md`, `docs/data-generator.md`, `docs/writing-files.md`, `docs/getting-started.md`, `docs/tutorials/**`, `tests/test_docs.py`, `mkdocs.yml`, `scripts/docs_site.py`, `rand_engine/llms.txt`, `CHANGELOG.md` |
| Job 11 | public types, share tags, last changelog lines | FR112, FR113, FR114 | Jobs 9, 10 | 8 | sr | `docs/stability.md`, `docs/data-generator.md`, `tests/test_docs.py`, `scripts/docs_site.py`, `CHANGELOG.md`, `docs/compatibility.md` |

Wave 1 has disjoint write sets; Job 5 was added after the reviews and starts when Jobs 1 and 3 are in. Each job is one agent in one `wt-main`. Job 4 merges last: it runs `WT sync` after Jobs 1 to 3, and its stability test is red until Job 1 is in.

### Files two jobs would want

| file | owner | the other |
|---|---|---|
| `CHANGELOG.md`, `docs/compatibility.md`, `docs/errors.md`, `rand_engine/llms.txt`, `tests/test_docs.py` | Job 4 | Jobs 1 to 3 write no line there |
| `data_generator.py` (the "10,000-row" docstrings too), `_writer_batch.py`, `file_handler.py`, `validators/dataset.py`, `__init__.py`, `docs/reference.md` | Job 1 | — |
| `tests/test_2_data_generator.py` | Job 1 (row 6 included) | Job 2 |
| `tests/test_5_memory_budget.py`, `_memory.py`, `docs/benchmark.md` | Job 3 | Job 1 puts its KB test in `test_2` |
| `docs/methods.md`, `randspec.schema.json` | Job 2 | Job 4 |

## 2. Between the merges (main thread)

1. Merge Jobs 1, 2, 3 as they are ready; then Job 4's `WT sync`, review, merge.
2. Push `wt-rc`, watch CI (the pandas 2.2.0 leg is the only gate for AC108.3).
3. Resolve the eight bugs; build the candidate wheel and run the one discovery round (E7), by hand, gating nothing.
4. Closure: AC116.1 to AC116.3 (memory pass; two blind judges).

## 3. Gates and environment

Settled, nothing new: `verify:` per job merge, one review per job merge, CI on push. An implementer's done: the test files the change reaches, then the self-check of `dd-release-implementation`. Env: `POETRY_VIRTUALENVS_CREATE=false`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring`, `JAVA_HOME=~/.claude/tools/temurin-17-jre`, the shared venv first in `PATH`; extra venvs under the job's scratch.

## 4. Risks

- `reference.md` and `errors.md` both render `RandEngineError`; only Job 4's strict site build sees a clash.
- The 100M records cells run for the first time on the 1.0 candidate: about 9 minutes added (SPEC D115.1, an estimate from the page's figures).
