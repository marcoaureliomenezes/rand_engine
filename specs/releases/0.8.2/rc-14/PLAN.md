# PLAN — Release: 0.8.2, candidate 14

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-14/SPEC.md`

Sources: as-is review `.dadaia/reports/rand-engine/2026-12-26-rc14-asis.md` (read at `24cf74e`), grill record `.dadaia/reports/rand-engine/2026-12-26T154500Z-main-thread-grill-rc14.md` (rulings 55-63, D1-D16; ruling 63 approves this PLAN; Jobs 5 to 7 were added after it). Line numbers are those of `24cf74e`; every source and docs file is unchanged since.

## 1. As-is review

Bug history: 36 live records, 77 archived. The recurring docs defect is hand prose repeated across pages that stops matching the code; the four speed-gate bugs are all in the gate logic of `benchmarks/speed.py`. So a fact is generated, run by a test or said once, and the new harness gates nothing and does not grow `speed.py`.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `main/data_generator.py` `stream_dict`, `get_df`, `plan`, signatures | NumPy rates crash; advice names a refused call; `plan` crashes on a list | 3 | UPDATE | one line each; types only elsewhere |
| `main/spark_generator.py` signatures | untyped | 0 | UPDATE | types only (ADR 0003) |
| `file_handlers/writer.py`, `_writer_batch.py`, `_writer_stream.py`, `file_handler.py` | four public attributes; wall-clock timeout; refusals without `fix` | 8 (writers) | UPDATE | names before the freeze; no branch added |
| `cli.py` `main` | `benchmark` defects printed as user errors | 4 | UPDATE | the tuple of user errors depends on the command |
| `utils/stream_handler.py` | pauses | 0 | KEEP | invariant 12 |
| numbered pages, `comparison.md` | URLs; provenance prose | 2 | UPDATE, DELETE | rename; `why.md` replaces the comparison |
| `scripts/catalog_artifacts.py` | 6 generated artifacts | 0 | UPDATE | one more block, no second generator |
| `scripts/docs_site.py` `prepare` | copies raw files | 0 | UPDATE | old raw names |
| `benchmarks/comparison.py`, its workflow, requirements, tests | Faker and Spark only | 0 | DELETE | ruling 57 |
| `benchmarks/speed.py` | internal gate | 4 | KEEP | only its `--out` changes |
| `benchmarks/endtoend.py` | — | 0 | ADD | no unit can carry comparators without growing the gate |

### 1.1 Authorities

| question | authority | consults | deleted |
|---|---|---|---|
| method facts | `validators/catalog.py` `METHOD_CATALOG` | `catalog_artifacts.py` | — |
| public measured figures | `docs/benchmark.json` | the harness's renderer | the hand-typed Faker times in `explanation`, `recipes`; `comparison.md` |
| the benchmark contract | `benchmarks/speed.py` `SINK_SPEC` | `endtoend.py` | — |
| user errors of a CLI command | `cli.py` `main` | — | — |

## DAG

| job | content | FR | waits on | wave | who | W: |
|---|---|---|---|---|---|---|
| Job 1 | residue bugs, types, private writer names | FR98, FR99 | — | 1 | sr | `tests/test_6_stream_objects.py`, `tests/test_5_memory_budget.py`, `tests/test_5_files_write_stream.py`, `tests/test_8_consistency.py`, `tests/test_9_cli.py`, `tests/integrations/test_public_api.py`, `rand_engine/main/data_generator.py`, `rand_engine/file_handlers/_writer_stream.py`, `rand_engine/cli.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/main/spark_generator.py`, `evals/_check.py` |
| Job 2 | end-to-end harness, workflow, old comparison out | FR101, D102.1-3 | — | 1 | sr | `tests/test_endtoend.py`, `benchmarks/endtoend.py`, `.github/workflows/benchmarks.yml`, `benchmarks/comparison.py`, `benchmarks/comparison-requirements.txt`, `.github/workflows/comparison.yml`, `tests/test_comparison.py` |
| Job 3 | site: URLs, residue sentences, plain text, new pages | FR100, FR103, FR104 | — | 1 | sr | `tests/test_docs.py`, `docs/data-generator.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `docs/keys.md`, `docs/recipes.md`, `mkdocs.yml`, `scripts/catalog_artifacts.py`, `scripts/docs_site.py`, `rand_engine/llms.txt`, `skills/rand-engine/SKILL.md`, `README.md`, `docs/getting-started.md`, `docs/compatibility.md`, `docs/errors.md`, `docs/explanation.md`, `docs/reference.md`, `docs/tutorials/databricks.md`, `docs/tutorials/faker.md`, `docs/tutorials/kafka.md`, `docs/tutorials/lake.md`, `docs/tutorials/test-data.md`, `evals/tasks/documentation/tests/solution/solve.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/3_WRITING_FILES.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md`, `docs/why.md`, `docs/comparison.md`, `docs/methods.md`, `docs/gallery.md`, `docs/changelog.md`, `docs/roadmap.md`, `CHANGELOG.md` |
| Job 5 | the findings of Job 1's review; the overwrite data loss and the compression table (D10, D11) | FR106 | Job 1 | 2 | sr | `evals/_check.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_stream.py`, `rand_engine/validators/dataset.py`, `tests/integrations/test_eval_check.py`, `tests/test_1_dataset.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`, `specs/bugs/BUGS.jsonl` |
| Job 6 | the docs findings of Job 3's review | FR106 | Jobs 3, 5 | 3 | sr | `mkdocs.yml`, `tests/test_docs.py`, `docs/methods.md`, `scripts/catalog_artifacts.py`, `docs/compatibility.md`, `docs/data-generator.md`, `docs/explanation.md`, `docs/getting-started.md`, `docs/recipes.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `CHANGELOG.md`, `specs/bugs/BUGS.jsonl` |
| Job 7 | the stream tests on a coarse clock (D15) | FR106 | Jobs 2, 5 | 4 | sr | `tests/test_5_files_write_stream.py`, `tests/test_5_memory_budget.py`, `specs/bugs/BUGS.jsonl` |
| Job 4 | publish the measured page, move the record | FR102, D100.2-3 (benchmarks) | Jobs 1, 2, 3, 6 and the dispatch | 4 | jr | `tests/test_endtoend.py`, `tests/test_benchmarks.py`, `tests/test_docs.py`, `docs/benchmark.md`, `docs/benchmark.json`, `docs/bench-rows-per-us.svg`, `docs/bench-peak-memory.svg`, `docs/bench-chunk-curve.svg`, `benchmarks/record/BENCHMARKS.md`, `benchmarks/record/benchmarks.json`, `docs/BENCHMARKS.md`, `docs/benchmarks.json`, `mkdocs.yml`, `rand_engine/llms.txt`, `scripts/docs_site.py`, `docs/why.md`, `docs/explanation.md`, `docs/methods.md`, `CHANGELOG.md` |

Four waves as run: Jobs 1 to 3; Job 5; Job 6; Jobs 4 and 7. Job 2 merged after Job 6, and it also edited `rand_engine/main/data_generator.py` and `tests/test_6_stream_objects.py` (D14), after Job 1 had merged. One overlap inside wave 1, ruled (D6): Job 1 also edits `tests/test_docs.py` lines 522-528 (ruling 61), left out of its row because the release check asks for disjoint rows. Job 1 merges before Job 3; Job 3 runs `WT sync` before its review.

Each job is one agent in one tree (`wt-main`): for each change its `test(` commit (test paths only), then source (no test path), then docs.

**D7, decided: Job 3 is not split.** Both halves would edit `mkdocs.yml`, `rand_engine/llms.txt`, `tests/test_docs.py` (page counts, `MARKED`) and `recipes.md`, so the second could not start before the first merged: no wall-clock gain, one more review and `verify:`. The new pages are Job 3's last commits, so the tail can still leave by the operator's word.

## 2. Between the waves (main thread)

`T` is `worktrees/rand-engine/0.8.2/rc-14/wt-rc`, `B` is `wt/0.8.2/rc-14/wt-rc`, `O` is `.dadaia/reports/rand-engine/rc14-dispatch` (outlives tmp).

1. Merge Job 1 and Job 2; steps 2 to 5 then start without waiting for Job 3 (D8), which merges when ready and is pushed again (`WT merge`; `verify:` took 211 to 283 s per merge in rc-13, SPEC AC105.2).
2. `git -C T push -u origin B`. It starts "Tests on Push" (12 legs) and "Agent Eval" (`evals/**` changed; trigger `wt/*/rc-*/wt-rc`). Watch both to green.
3. `gh workflow run benchmarks.yml --ref B`
4. `gh run list --workflow benchmarks.yml --branch B --event workflow_dispatch -L 1 --json databaseId,headSha`, then `gh run watch <id>`. Estimated 42 minutes (SPEC D101.5, from a shared laptop); job timeout 120; the harness stops starting cells after 90. The first job (stress and A/B) runs beside it (103 to 122 s on pull requests).
5. `gh run download <id> -n benchmark-page -D O/page` and `gh run download <id> -n benchmarks -D O/record`; `gh run view <id> --json conclusion,headSha,createdAt,updatedAt > O/run.json`.
6. Open Job 4; its brief names `O`.

A red A/B job is a bug (the artifact is still uploaded); a failed harness run is fixed and dispatched again, never patched by hand in Job 4.

## 3. Critical path

Longest wave-1 job (Job 3 by size) + its review and `verify:` + push + dispatch (about 42 min, estimate) + Job 4 + review + reconcile. Agent time is not estimated; for scale, rc-13 (10 jobs, 5 waves) went from defined to implemented in 14 h 30 min (`_RELEASE.json`, 2026-12-25T22:43Z to 2026-12-26T13:13Z).

## 4. Gates

Settled, nothing new: the repo's `verify:` line per job merge, one review per job merge, CI on push. An implementer's done: the test files the change reaches, then the self-check of `dd-release-implementation`.

## 5. Risks

- The harness runs on a 4-vCPU runner nobody has timed; unstarted cells past 90 minutes become named gaps.
- Hand-written NumPy JSON at 10M needs about 10 GB (scaled from 1.1 GB at 1M); a killed child is a named gap.
- CI runs the tests on Windows and macOS: `resource` is absent on Windows (Job 2 handles it), and a text comparison of generated files reads in text mode.
- Two tests fake `_writer_stream.time` without `monotonic` (`test_5_files_write_stream.py:121`, `test_8_consistency.py:374`); Job 1 adds the key, no assert moves.

## 6. Closure (the reconcile, not a job)

AC105.1 (`release.py check`, the two Origin entries exit, four `bugs.py resolve`, memory pass with the site map and D102.6) and AC105.2 (the summary). AC105.3 is written by Job 3 and read here.
