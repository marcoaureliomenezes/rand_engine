# SPEC — Release: 0.8.2, candidate 14 (the docs site, the public benchmark page, the last names before the freeze)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-26
**Origin:** backlog:docs-restructure,public-benchmark-page; bugs:stream-dict-numpy-float-rate-raises-typeerror,plan-format-list-raises-raw-typeerror,dataset-get-df-refusal-advises-size,write-stream-timeout-follows-wall-clock,eval-recorder-crashes-on-pypi-release,wrong-type-format-compression-table-raises-raw-typeerror,stream-parquet-bz2-deletes-parts-then-raises,parquet-compression-outside-the-page-raises-raw-error,agent-context-nav-link-404,stream-tests-count-one-pass-from-a-zero-timeout

- Sources: as-is review `.dadaia/reports/rand-engine/2026-12-26-rc14-asis.md` ("as-is §n", read at `24cf74e`); grill record `.dadaia/reports/rand-engine/2026-12-26T154500Z-main-thread-grill-rc14.md` (operator rulings 55-63, main-thread rulings D1-D16); `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md` ("intake n"). Line numbers are those of `24cf74e`.
- The four bugs are defects of intake 488, 490 and 498, registered before this SPEC (`ace81ed`, `efca72d`, `8d9f52f`, `2862dbe`), standing-confirmed by the operator. The six others were found by the reviews of Jobs 1, 3 and 5 and by CI, and closed inside the candidate (FR106).
- Vehicle (operator, 2026-12-08): nothing is published before 1.0.0. `pyproject.toml` stays `0.8.2`; CHANGELOG under `## [Unreleased]`. The site deploys from `master` only, so every URL change here goes live with 1.0.
- "Site" is `https://marcoaureliomenezes.github.io/rand_engine/`.

## Bug window review

rc-13's four fixes (`c66ccc4..aa716d2`).

| bug | RED test | fix | pattern hit | verdict | why |
|---|---|---|---|---|---|
| `integer-small-int-values-depend-on-batch-size` (HIGH, caused by `int-type-overflow-silent`) | `4a8b7c0`; literals re-pinned in `f8b2456` | REBUILD `8dc646d`, `NPCore.gen_ints` +3/−1 | a test the fix changed (operator ruling 45) | KEEP | one draw type for the four small types; no child bug |
| `speed-gate-base-rows-all-absent` (MEDIUM, caused by `0.8.2-rc10/J5.T11`) | `a2f77b6` | REBUILD `bed9d7e`, `benchmarks/speed.py` +6/−4 | none | KEEP | the import moved below the timing return; the zero-rows exit is operator ruling 51; no child bug |
| `writer-mode-annotated-callable` (MEDIUM, caused by `none`) | `e58d759` | `e015360`, two writer files +7/−7 | none | KEEP | types only. The same defect class remains outside the writers: FR99 |
| `stream-tests-patch-process-wide-sleep` (HIGH, caused by `0.8.2-rc13/J10.T7`) | the 40-run loop in its record | `9de7a3e`, tests only | none: the asserts are unchanged | KEEP | the fake clock replaces the name inside the module under test; AC98.5 uses the same form |

- Open besides the Origin bugs: `setuptools-ghsa-xmj3-open-on-master` (CRITICAL, default branch). It closes at the 1.0.0 promote; FR101 deletes one of its two files.
- No fix is REBUILD; no bug is proposed by this review.

## 1. Problem

- Five page URLs are numbered and uppercase, and 1.0 would announce them.
- `docs/comparison.md` spends about 60 of its 92 lines on the provenance of one 0.8.0 run; nothing is measured against DuckDB, NumPy or Mimesis, or above 1M rows.
- The recurring docs defect is hand prose repeated across pages that stops matching the code (as-is §0); `docs/errors.md` prints an output the code no longer gives.
- Public signatures are untyped or wrongly typed under `Typing :: Typed`, and four documented contracts are broken in small ways.

## 2. Measurable goals

- All 18 URLs of the live sitemap answer after 1.0 (AC100.1); the ten worst paragraphs are gone or short (AC103.1); the benchmark page holds no hand-typed figure and no silent gap (AC102.1, AC102.2).
- No new runtime dependency, no new line in `verify:`, no new gate; a pull request pays nothing for the new benchmark (D101.5).
- Order of value (as-is §5): FR98 and FR99, FR100, FR101 and FR102, FR103, FR104. If time runs short, the tail leaves first, by the operator's word.
- Waves: 1 Jobs 1, 2 and 3; 2 Job 4, which waits for all three: it measures the code Job 1 changes. Jobs 1 and 3 both edit `tests/test_docs.py` (§5), so the PLAN orders those two edits. Added after approval: Job 5 (D10, D11), Job 6 (intake 508) and Job 7 (D15), FR106.

## 3. Non-goals

- New sinks, a type-check gate, versioned docs before 1.0 (backlog).
- Any change to `benchmarks/speed.py` or its limits. Parallel writing (ruling 43).
- Splitting each guide into a how-to and a reference page (ruling 59; §7).

## 4. Requirements

Labels: operator ruling, D<n> (main thread), agent default.

### FR98 — The residue (Job 1; the four bugs are Arm B)

- D98.1 `stream-dict-numpy-float-rate-raises-typeerror` (intake 490, MEDIUM): both rates become `float` once, after they are judged usable, in `DataGenerator.stream_dict`. `StreamHandler` does not change (constitution, invariant 12).
- D98.2 (intake 490; D3: no page promises an exit status for `benchmark`, so this is a requirement, not a bug): a library defect inside `benchmark` is not printed as a user error. `ValueError` and `RecursionError` are user errors of `generate` only, where they mean a bad JSON file.
- D98.3 `plan-format-list-raises-raw-typeerror` (intake 498, LOW): a `format` that is not one of the six names raises the documented `RandEngineError`, whatever its type.
- D98.4 `dataset-get-df-refusal-advises-size` (intake 498, LOW): the `get_df` refusal advises `size()`, which a `from_dataset` generator refuses. One text serves both: `generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks`. No branch is added.
- D98.5 `write-stream-timeout-follows-wall-clock` (intake 488, LOW): the `timeout` of `writeStream` is timed by `time.monotonic()`.
- D98.6 (intake 490, 491; no defect): the unused `Callable` import and the never-read `_microbatch_def` leave `writer.py`; the `plan` format, chunk and SQLite refusals carry in `fix` the advice their message already gives.
- AC98.1 (unit, `tests/test_6_stream_objects.py`): `size(2).stream_dict(np.float32(10))` and `np.float16(10)` yield 3 records with one pause and no warning; today the first raises `TypeError`.
- AC98.2 (unit, `tests/test_9_cli.py`): a `ValueError` raised inside a `benchmark` write leaves `main` as a `ValueError`; `--max-memory abc` still exits 1 with one `error:` line; the existing `generate` tests for bad JSON pass unchanged.
- AC98.3 (unit, `tests/test_5_memory_budget.py`): `plan(["csv"])` raises `RandEngineError` naming the six formats, and its `fix` is not `None`.
- AC98.4 (unit, same file): the refusal ends with D98.4's text on a plain and on a `from_dataset` generator.
- AC98.5 (unit, `tests/test_5_files_write_stream.py`): with the `time` name of `_writer_stream` faked, a wall clock that jumps one hour ends no stream, and the monotonic clock passing `timeout` ends it.
- AC98.6 (unit, `tests/test_5_memory_budget.py`): a chunk refusal and a SQLite batch refusal carry a `fix` naming `max_memory=None`.

### FR99 — Types and names the freeze fixes (Job 1)

- D99.1 (backlog): every public parameter whose default is `None` admits `None` in its type: `seed`, `min_throughput`, `max_throughput`.
- D99.2 (backlog; intake 488): every public method of `DataGenerator`, `SparkGenerator` and both writers declares its return type. Spark objects are `Any`: PySpark is not imported. Types only; `SparkGenerator` gains no behaviour (ADR 0003).
- D99.3 (ruling 61): the writers' `write_format`, `write_mode` and `write_options` become `_write_format`, `_write_mode` and `_write_options`. 0.8.1 has the old names, so the migration page and the CHANGELOG add them to the names now private.
- D99.4 (agent default): the agent eval's recorder (`evals/_check.py:85`) runs on the PyPI release and on the wheel, so it reads the format under either name.
- D99.5 (D2): the writers' `max_memory` attribute becomes `_max_memory`. No released version has it, so there is no migration line.
- AC99.1 (unit, `tests/integrations/test_public_api.py`): one test walks the public methods and properties of those four classes: each has a return annotation, and each `None` default is admitted by its annotation.
- AC99.2 (unit, same file): a writer from `write` and one from `writeStream` have no public instance attribute.
- AC99.3 (existing): `test_wheel_advertises_typed_...` and `test_eval_check.py` pass unchanged.
- AC99.4 (command, quoted in the hand-back): the recorder's save wrapper records a CSV save on a 0.8.1 install and on the built wheel.

### FR100 — Clean URLs, and no page that repeats a wrong output (Job 3; Job 4 for the benchmark page)

- D100.1 (backlog): `1_DATA_GENERATOR` becomes `data-generator`, `2_SPARK_GENERATOR` `spark-generator`, `3_WRITING_FILES` `writing-files`, `4_CONSTRAINTS` `keys`, `5_RECIPES` `recipes`. Other pages keep their URL.
- D100.2: the site's built-in `redirects` plugin carries seven entries: those five, `comparison.md` to `why.md`, and `BENCHMARKS.md` to `benchmark.md` (Job 4). The pinned `zensical==0.0.70` has the plugin (as-is §1.3); no dependency changes.
- D100.3 (agent default): the site also serves raw files that no redirect page covers: `/docs/<page>.md`, `/benchmarks.json` and `/docs/benchmarks.json` (each answered 200 on 2026-12-26). `scripts/docs_site.py` copies the new file under each old raw name.
- D100.4: `llms.txt`, the skill, the README, the tutorials, the cross-links and the reference solution of the documentation eval name the new URLs. `llms.txt` links each page once (intake 495).
- D100.5: the 29 `derived-from` marks leave (intake 497): no tool writes or checks them.
- D100.6: a page's printed output is the code's. The README's output test also covers `errors.md`, `compatibility.md` and `gallery.md`, for each block that prints.
- D100.7, the sentences owed (intake 494, 496, 498):
  - `writing-files`: a library `timestamp` column takes its chunk's text form when a transformer adds a fraction of a second; the sentence links the writer contract. The mixed `None` and `pd.NA` sentence stays (D4) and says exactly when: a column whose nulls are `None` in one chunk and that holds only `pd.NA` in a later one. Integers then gain `.0` in JSON, SQLite and `stream_dict`; zoned datetimes change form in CSV and turn to text in `stream_dict`. It reproduces at `aa716d2`; Job 3 probes it again before it writes.
  - `compatibility`: the silent list gains the `timestamp` case and the mixed-null case, and the private names gain D99.3's three; the `transformers()` line reads "the whole output, or one part or batch with `numFiles` or `maxRowsPerBatch`"; the refusals gain "an `apply` that reads a finite iterator can run out above 100,000 rows and raise `TransformerError`".
  - `llms.txt` describes the Compatibility page as the 0.8-to-1.0 migration.
- AC100.1 (unit, `tests/test_docs.py`): each of the 18 URLs of the sitemap of 2026-12-26, a literal list, is a file of `docs/`, the generated Home, or a source of `redirect_maps`; every redirect target is a file of `docs/`.
- AC100.2 (command, quoted in the Job 3 and Job 4 hand-backs): the strict site build of `docs.yml` exits 0, and `site/<old>/index.html` exists for every redirect of that job.
- AC100.3 (unit, `tests/test_docs.py`, on `docs_site.py`'s output): each old raw name of D100.3 exists and equals the new file.
- AC100.4 (command): `git grep -nE '[1-5]_(DATA_GENERATOR|SPARK_GENERATOR|WRITING_FILES|CONSTRAINTS|RECIPES)' -- docs rand_engine skills README.md evals` prints nothing, and `git grep -n derived-from -- docs rand_engine skills` prints nothing.
- AC100.5 (existing): `test_links_resolve`, `test_landing_contract` and `tests/integrations/test_eval_tasks.py` pass.
- AC100.6 (unit, `tests/test_docs.py`): D100.6; red today on `errors.md`, whose output lacks `date, timestamp, decimal`.
- AC100.7 (a read): D100.7, each sentence with its probe quoted in the hand-back; the mixed-null probe is 200,000 rows at `"151MB"`, values with `None` up to a chunk boundary, then only `pd.NA`, against `max_memory=None`.

**Accepted effect (ruling 62).** Version 0.7.0's README, still on PyPI, links six files as `github.com/.../blob/master/docs/<old name>.md`. A site redirect cannot serve them, so they answer 404 once 1.0 reaches `master`. The README and package of 0.8.0 and 0.8.1 link only `/`, `/compatibility/`, `/getting-started/`, `/llms.txt` and the skill file: none moves.

### FR101 — The end-to-end harness; the old comparison leaves (Job 2)

- D101.1: `benchmarks/endtoend.py` runs each cell (tool, output, rows) in its own child process and records seconds and peak memory. The clock starts after imports and stops when the file is closed or the last record is consumed; peak memory is the child's `ru_maxrss`, imports included.
- D101.2 (ruling 58), the grid. Every tool builds the same six-column contract, that of `speed.SINK_SPEC`:

| tool | 1M | 10M | 100M |
|---|---|---|---|
| rand-engine | Parquet, CSV, JSON, records | the same four | Parquet, CSV |
| DuckDB SQL | the same four | the same four | Parquet, CSV |
| hand-written NumPy + pyarrow | the same four | the same four | — |
| Faker, Mimesis | the same four | — | — |

- "Records" is N dicts consumed in microbatches of 10,000. 1M and 10M are the mean of three runs; 100M is one run, and says so. Files are deleted after each cell: 100M CSV is about 8.2 GB on a 14 GB disk (as-is §3.2, §3.3).
- D101.3 (ruling 58): the chunk curve is `maxRowsPerBatch` at 10,000, 100,000, 1,000,000 and one frame, 10M rows to Parquet, measured in the same run.
- D101.4: the JSON holds every sample, the commit, CPU model, cores, memory, OS, runner, each version, each tool's threads and memory limit, and a reason for each cell not run. A child that fails or is killed gives a cell with its reason; the others go on.
- D101.5 (agent default): the harness is its own job in `benchmarks.yml`, run by `workflow_dispatch` only, with its own timeout. It gates nothing. The pull-request job takes about two minutes (103 to 122 s in its last four runs, `gh run view`) and does not change.
- Cost: summing the as-is §3.2 cells, with Faker and Mimesis scaled from 100,000 rows and the unmeasured cells scaled from 1M, gives about 35 minutes for three runs of 1M, 10M and the curve, plus 6 for 100M: about 42 minutes per dispatch, free on a public repository. This is an estimate from a shared laptop (as-is §3.3 says 27). The first run's time replaces it in the closure summary.
- D101.6: Mimesis and DuckDB are pinned in one place that only this job installs; neither enters `pyproject.toml` nor the lock.
- D101.7 (ruling 57): `benchmarks/comparison.py`, `benchmarks/comparison-requirements.txt`, `.github/workflows/comparison.yml` and `tests/test_comparison.py` are deleted.
- AC101.1 (unit, new `tests/test_endtoend.py`, 1,000 rows): the rand-engine and the NumPy cells of the four outputs each give a time and a peak above 0 and N rows read back. DuckDB, Mimesis and Faker need no install in the test environment.
- AC101.2 (unit, same file): a child that exits non-zero gives a cell with a reason, and the run still writes its JSON.
- AC101.3 (unit, same file): the planned grid equals D101.2's as a literal; each absent cell has a reason.
- AC101.4 (command): `git diff --stat <rc-14 base>..HEAD -- benchmarks/speed.py` prints nothing; `git grep -nE 'comparison(\.py|\.yml|-requirements)' -- . ':!specs' ':!CHANGELOG.md'` prints nothing.
- AC101.5 (a read): `benchmarks.yml`'s existing job changes only its `--out` paths (D102.4), and the new job has no pull-request trigger.

### FR102 — The public benchmark page (Job 4; waits for Jobs 1, 2 and 3)

- D102.1 (backlog; ruling 58): `docs/benchmark.md` is rendered by the harness from `docs/benchmark.json`, prose included, with SVG charts of rows/µs, peak memory and the chunk curve, written with the standard library. Each chart has alternative text, and its figures are also in a table.
- D102.2: the page says, in this order: what was run and how to repeat it (`rand-engine benchmark` for one's own machine); the hardware and versions; the settings that favour a tool: DuckDB uses every thread of the runner under a stated memory limit, rand-engine uses one thread; one table per output with every measured tool; under each table, each tool that beat rand-engine and by how much; the missing cells with their reasons; links to the raw JSON and to the internal record.
- D102.3 (operator, 2026-10-31): "fastest" appears nowhere. Raw NumPy is called "hand-written NumPy + pyarrow", not a ceiling: the library matches or beats it in cells of the as-is probe.
- D102.4 (D1): the internal record moves from `docs/` to `benchmarks/record/` (`BENCHMARKS.md`, `benchmarks.json`); `speed.py` does not change, only the `--out` it is given.
- D102.5: rc-13 changed measured code after its record (`c66ccc4`), and Job 1 changes more, so a new internal record is owed (the record rule of the benchmarks atom). The same dispatch gives it; there is no second run.
- D102.6: at each release one person dispatches the job and commits the JSON, page and charts. No bot commits. The rule lands in the benchmarks atom at closure.
- AC102.1 (unit, `tests/test_endtoend.py`): rendering the committed JSON gives the committed page and charts byte for byte.
- AC102.2 (unit, same file): from a literal JSON in which DuckDB is three times quicker on one output, the page prints DuckDB's row and the ratio 3.0; it prints each absent cell with its reason, the threads and memory limit of each tool, and the CPU, memory and versions.
- AC102.3 (unit, `tests/test_docs.py`): `SPEED_SCAN` includes `docs/benchmark.md` and `docs/why.md`.
- D102.7 (D5, settled): the branch contract lets `wt/0.8.2/rc-14/wt-rc` be pushed, and `benchmarks.yml` on `master` already has `workflow_dispatch`. After Jobs 1 to 3 merge into `wt-rc`, the main thread pushes `wt-rc` and dispatches the harness there (`gh workflow run benchmarks.yml --ref`); Job 4 starts from that run's artifact. The other workflows the push starts (tests, eval) are watched to green.
- AC102.4 (command, quoted in the hand-back): the run's id, conclusion and wall time (`gh run view`), and `git diff --stat <measured commit>..HEAD -- 'rand_engine/**/*.py' benchmarks/endtoend.py` printing nothing.
- AC102.5 (unit, `tests/test_benchmarks.py`): the record tests read `benchmarks/record/` and pin the dispatched run's head.

### FR103 — Plain text: the Why page, ten paragraphs, one home per fact (Job 3)

- D103.1 (backlog; ruling 57): `docs/why.md`, about 30 lines, replaces `comparison.md`: what rand-engine is for, and when Faker, Mimesis, DuckDB or dbldatagen is the better choice. It links the README's which-tool table instead of repeating it, links the benchmark page, and types no figure.
- D103.2 (ruling 57; operator, 2026-10-31): the Spark page keeps "On Spark, dbldatagen is faster: 0.516 s against 1.341 s at 1M rows" and links the old measurement at the 0.8.1 tag, `blob/0.8.1/docs/comparison.md` (answers 200).
- D103.3, the ten named paragraphs (as-is §2):

| # | today | becomes |
|---|---|---|
| 1 | `compatibility.md:147`, the seed contract | four bullets: what changes, what stays, the new sampler, what to do |
| 2 | `2_SPARK_GENERATOR.md:84`, pool types and refusals | a table: pool, Spark type or refused |
| 3 | `1_DATA_GENERATOR.md:92`, weights | three bullets; the codes stay on the errors page |
| 4 | `1_DATA_GENERATOR.md:197`, null and anomaly rates | a table by method family |
| 5 | `2_SPARK_GENERATOR.md:100`, dates and decimals on Spark | one example and two bullets |
| 6 | `5_RECIPES.md:44`, `from_schema` | a table: Arrow type, RandSpec method |
| 7 | `1_DATA_GENERATOR.md:345`, `5_RECIPES.md:110`, "normalization" | deleted |
| 8 | `3_WRITING_FILES.md:48`, text forms | a table: type, text in CSV, JSON and SQLite |
| 9 | `2_SPARK_GENERATOR.md:11`, "stateless key authority" | one sentence: keys equal the pandas ones |
| 10 | `comparison.md:35`, artifact provenance | leaves with the page |

- D103.4, one home per repeated fact; elsewhere one sentence and a link: the budget in `data-generator`, its effects in `writing-files`; Spark refusals in `spark-generator`; keys in `keys`; the starters in `getting-started` (the README keeps its tested list; `compatibility.md:63` goes); Faker's time on the benchmark page (it leaves `explanation` and `recipes`).
- AC103.1 (command, quoted in the hand-back): a one-off word count shows each of the ten gone or no paragraph or cell of its replacement above 60 words. Not a test.
- AC103.2 (command): `git grep -nE '0\.769|0\.159' -- docs README.md rand_engine skills` prints nothing.
- AC103.3 (unit, `tests/test_docs.py`): the comparison page's test moves to `why.md` (asserts table).
- AC103.4 (existing): every documentation block still runs, and the tests that read a guide pass on its new name.
- AC103.5 (command): `git grep -nEi '\b(FR|AC)[0-9]+|\bJ[0-9]+\.T|\bADR\b|\brc-?[0-9]+\b|\bruling\b|\boperator\b|\bbacklog\b' -- docs README.md rand_engine/llms.txt skills CHANGELOG.md` prints nothing (true today).

### FR104 — Methods, gallery, recipes, changelog, roadmap (Job 3)

- D104.1 (ruling 55): `docs/methods.md` has one section per catalog method, written by `scripts/catalog_artifacts.py`: summary, parameters, Spark yes or refused, the catalog example, three sample values from a fixed seed. If the samples differ between CI legs, they leave the page; no condition is added.
- D104.2 (backlog): `docs/gallery.md` shows four realistic specs written out in full, each run and followed by its printed first rows.
- D104.3 (backlog): `recipes` gains S3 (a Parquet file in memory passed to the caller's `put_object`; the tested block uses a small recording object) and a database (standard library `sqlite3`, from `get_df` and from `stream_dict`). No dependency, no new sink.
- D104.4 (backlog): `docs/changelog.md` includes `CHANGELOG.md`; no copy.
- D104.5 (ruling 56): `docs/roadmap.md` is a short page written by hand, with only what comes after 1.0, no date and no promise: parallel writing as an option; ordered event times; correlated numbers; composite keys; one text form for datetimes in streams; research on a native core. It is reread at each closure with the memory pass.
- D104.6: the navigation gains Why, Gallery, Changelog and Roadmap, and Methods under Reference; Comparison leaves.
- AC104.1 (unit, `tests/test_docs.py`, existing drift test through `MARKED`): `methods.md` equals the generator's output; its sections are the 24 catalog methods.
- AC104.2 (unit, existing runners): the gallery and both recipes run; the gallery's printed output is compared (D100.6); the database blocks read their rows back.
- AC104.3 (command): the strict build of AC100.2 renders `/changelog/` with the `[Unreleased]` heading.

### FR106 — The finding batches (Jobs 5, 6 and 7, and two commits of Job 2; added after approval)

- D106.1 (D10) `eval-recorder-crashes-on-pypi-release` (HIGH): the eval recorder reads the spec through a wrapped schema factory, so trials on the PyPI release are recorded and the rule "wheel not below PyPI" can fire.
- D106.2 (D10) `wrong-type-format-compression-table-raises-raw-typeerror` (LOW): a format, a compression or a `from_dataset` table that is not text raises `RandEngineError`.
- D106.3 (D11) `stream-parquet-bz2-deletes-parts-then-raises` (CRITICAL, data loss): an overwrite stream removes the earlier parts only after its first pass has written its part. Effects: that pass needs disk room for both, and a reader can briefly see both. An earlier part already gone does not stop the stream.
- D106.4 (D11) `parquet-compression-outside-the-page-raises-raw-error` (MEDIUM): one table of accepted compression names per format, judged before any destination is touched; a Parquet name in any case.
- D106.5 (intake 508) the docs batch: `agent-context-nav-link-404` (MEDIUM) and the ten findings of Job 3's review; each method example is runnable and gives the values its section lists.
- D106.6 (D15) `stream-tests-count-one-pass-from-a-zero-timeout` (HIGH): the stream tests that count passes pause longer than a coarse clock's step. Inputs move; no assert does.
- D106.7 (D14, as amended): `stream_dict` casts its text columns to `object` in microbatches of 300 rows or more before it makes the records: 1M records in 4.11 to 4.22 s against 6.69 to 7.12 s (review of round 5), same values and types, no size slower beyond noise.
- AC106.1 (unit, `tests/integrations/test_eval_check.py`): a schema factory wrapped in a cache is recorded.
- AC106.2 (unit, `tests/test_5_files_write_batch.py`, `tests/test_1_dataset.py`): a list as format, compression or table raises `RandEngineError`, and nothing is written.
- AC106.3 (unit, `tests/test_5_files_write_stream.py`): after a first pass that fails (a transformer, mixed types, a budget chunk's type, a write error), the folder is byte for byte what it was; an earlier part removed during the pass does not stop the stream.
- AC106.4 (unit, `tests/test_5_files_write_batch.py`): `bz2`, `lz4_raw` and `lz4_frame` are refused for Parquet naming the accepted ones; `GZIP` and a NumPy text write.
- AC106.5 (unit, `tests/test_docs.py`): a navigation entry is a page or an https address; the method examples run.
- AC106.6 (CI): the Windows legs of the push are green.
- AC106.7 (unit, `tests/test_6_stream_objects.py`): in a microbatch of 500 rows, Arrow text gives `str` or `None` and Arrow lists give Python lists.

### FR105 — Closure

- AC105.1 (the reconcile): `release.py check` exits 0; the two Origin entries exit delivered to 0.8.2; the ten Origin bugs are resolved; the memory pass covers `release.py drift`'s worklist, with the site map in the documentation atom and D102.6 in the benchmarks atom.
- AC105.2 (the summary): the dispatched run's id and wall time beside the estimate of D101.5, the merges' `verify:` times beside rc-13's (211 to 283 s), and net lines per directory.
- AC105.3 (a read): `## [Unreleased]` names the new pages, the redirects and the corrected types.
- No ADR: only names are hard to reverse here, and the 1.0 freeze ADR covers them.

## 5. Asserts this candidate changes (approved: ruling 60; the three reads: ruling 61)

| test | change | ruling | job |
|---|---|---|---|
| `tests/test_comparison.py` (10 tests) | deleted | 57 | 2 |
| `tests/test_docs.py`, every page path or `llms.txt` URL with an old name (`:81`, `:289`-`:319`, `:357`-`:436`, `:498`-`:565`, `:591`, `:606`, `:633`, `:778`, `:808`, `:906`-`:910`, `:1004`-`:1014`, `:1073`, `:1149`) | the new name; asserts unchanged | 60 | 3 |
| `…::test_comparison_route_is_sourced_and_marks_benchmarks_as_internal_only` (`:613`) | reads `why.md`: the same three external sources, a link to the benchmark page, its entry in the navigation and `llms.txt`. The link to `speed.py` is asserted in the benchmark page's test. | 60 | 3, 4 |
| `…::test_reference_navigation_exposes_…` (`:805`) | the Reference group gains Methods | 55 | 3 |
| `…::test_every_nav_page_but_home_has_its_own_search_description` | 17 pages become 21, 18 descriptions become 22 | 55, 56 | 3 |
| `…` `SPEED_SCAN` (`:1031`) | `comparison.md` becomes `why.md`; `recipes.md`; `benchmark.md` added | 57 | 3, 4 |
| `…` `MARKED` (`:1072`) | gains `docs/methods.md` | 55 | 3 |
| `…::test_readme_python_blocks_execute_in_order` (`:189`) | its comparison also serves three pages; the README's assert unchanged | 60 | 3 |
| `tests/test_5_memory_budget.py` `advice` (`:75`) | D98.4's text | 60 | 1 |
| `tests/test_docs.py` `record_save`, `record_start` (`:522`, `:526`, `:528`) | read the three private names; asserts unchanged | 61 | 1 |
| `tests/test_benchmarks.py` `committed_report` (`:414`) | reads `benchmarks/record/` | 60, D1 | 4 |
| `tests/test_5_files_write_stream.py`, `tests/test_5_memory_budget.py`, `tests/test_8_consistency.py` | inputs only: fakes gain `monotonic`, elapsed time is read from it, a one-pass stream pauses 0.05 s; asserts unchanged | D15 | 1, 7 |
| `tests/test_benchmarks.py` `TERMINAL_HEAD` (`:408`) | the dispatched run's head | 60 | 4 |

Any other assert that must move stops its job.

## Replaces

- FR98: the `get_df` refusal's advice; the shared error tail of `generate` and `benchmark`. FR99: the untyped public methods; the writers' four public attributes. FR100: five numbered pages; the `derived-from` marks. FR101: the Faker and dbldatagen harness, its workflow and its tests. FR102: `/BENCHMARKS/` as the internal record. FR103: the comparison page; nine paragraphs. FR104: none, it adds pages.

## 6. Constraints and risks

- The RandSpec grammar, every seeded value and the public API stay as rc-13 left them, but the writers' attributes (FR99).
- The rule against hand prose holds: a new page is generated, run by a test, or short (Why, Roadmap).
- No function body of constitution invariant 12 changes; a need to change one stops the job.
- Job 3 edits a file under `evals/`, so the push of the work branch runs the agent eval workflow, as its trigger already says; so does Job 1's (D99.4).
- If the run passes its timeout, the 100M cells become named gaps; the grid does not move to a paid runner.
- The runner's figures can differ from the laptop's, the winner included; the page prints what the run measured.

## 7. Backlog outcomes not delivered as written

Every outcome not listed here is delivered by its FR.

| outcome | state |
|---|---|
| one page per method | ruled otherwise: one page, a section per method (55) |
| public Roadmap rendering the backlog | ruled otherwise: a short page by hand (56) |
| 1M/10M/100M for every tool | ruled otherwise: named gaps (58) |
| the chunk-study curves | ruled otherwise: measured in CI (58) |
| NumPy and DuckDB as "ceilings" | delivered under another word (D102.3) |
| Kafka recipe; migration in the site; tutorials; errors page | already true: `docs/5_RECIPES.md` "Kafka or any queue"; `docs/compatibility.md` "Move from 0.8 to 1.0"; `docs/tutorials/`; `docs/errors.md` |
| `py.typed`, `Typing :: Typed` | already true and tested (AC99.3) |
| the Spark page on one spec and dbldatagen | already true (`docs/2_SPARK_GENERATOR.md:6-8`); its link moves (D103.2) |
| Diátaxis | the navigation has its four groups. Left out (ruling 59): the four How-to guides still mix how-to and reference; splitting them moves tested pages a second time for no new fact |

Residue left out, with its reason (as-is §4): the 19-digit budget text and the integer budget of hundreds of digits (488, 490: nobody writes them); the message for a too-small rate (490: the guide explains it); the memory of `int8` and `int16` above the estimate (491: documented).

## 7a. What did not hold as written

No AC was loosened. These lines were not met, or were met only in part:

- **D103.1, "types no figure":** the Why page types no time or ratio, but it states by hand eight results of rand-engine against DuckDB. They are true of the page; no test ties them to it, and the two on large Parquet files are close (5 % on one run; 15 % the other way).
- **D101.4 and D102.2, reasons:** AC101.3 holds, since each absent cell has a reason, but the reason of the three records cells at 100M ("it would take most of the run's time") is false: by the page's own figures they need about 69, 224 and 243 s, and the run used 674 s of its 90 minutes.
- **D102.2, "by how much":** a lead under 5 % is said as "less than 5%", with no ratio.
- **AC101.1, "a peak above 0":** not on Windows, which has no `resource` module: the peak is `None` there. The published run is on Linux.
- **D101.5, the estimate of 42 minutes:** the harness job took 11 min 48 s and the whole run 11 min 56 s.
- **D101.6, two pins:** three. Faker moved to its newest release in the same line (D12).
- **D102.5, the new record:** it compares 2 of its 54 rows with 0.8.1, whose grammar differs; the page calls it "against its own previous release, method by method".

The first two, the close Parquet lead stated from one run and the page's sentence on the record are corrected when the page is measured again on the 1.0 candidate (backlog `release-1-0`).

## 8. Operator rulings (verbatim)

Operator, 2026-12-26, four questions in one call:

- **55**: "Na fila está escrito que a documentação da rand-engine teria uma página por método de geração, gerada do catálogo. São 24 métodos, e o catálogo não tem texto explicativo: cada página ficaria com umas 10 linhas. Posso fazer uma página única de referência, com uma seção por método?" → "Página única (Recomendado)".
- **56**: "O roadmap público da rand-engine seria gerado a partir da nossa fila interna, mas ela contém frases suas e nomes de registros internos. Posso escrever uma página curta à mão, só com o que vem depois da 1.0 (como gravação paralela)?" → "Página curta à mão (Recomendado)".
- **57**: "A nova página de benchmark substitui a comparação antiga com Faker e dbldatagen. Posso apagar a antiga inteira? Isso inclui o arquivo tests/test_comparison.py, com 10 testes que só verificam aquele código, além do código, do workflow no GitHub e da página atual. A página de Spark continua dizendo que o dbldatagen é mais rápido no Spark, com link para a medição antiga." → "Apagar tudo (Recomendado)".
- **58**: "A página pública de benchmark pediria 1, 10 e 100 milhões de linhas para todas as ferramentas, mas isso não cabe na máquina gratuita do GitHub. Só o JSON de 100 milhões ocuparia cerca de 16 GB, e o Faker levaria perto de 100 minutos (as duas são estimativas). Posso publicar com lacunas, cada uma com o motivo? • rand-engine, DuckDB e NumPy: 1 e 10 milhões. • 100 milhões: só rand-engine e DuckDB, em Parquet e CSV. • Faker e Mimesis: só 1 milhão. • Curva por tamanho de pedaço: medida no GitHub, no lugar da feita no seu notebook. A página mostraria também onde perdemos. Em um teste único aqui, o DuckDB foi 3 vezes mais rápido em JSON com 10 milhões (9,1 s contra 27,3 s) e em dicionários com 1 milhão (2,0 s contra 6,6 s). A rand-engine ganhou em Parquet e CSV com 10 milhões." → "Publicar com lacunas (Recomendado)".

Earlier, 2026-10-31: "Norte interno, público só o medido (Recomendado)" (public text); "Manter como o ADR 0003 (Recomendado)" (the Spark sentence).

Operator, 2026-12-26, second call (59 and 60 as the grill record quotes them):

- **59**: "Você aprova a especificação da rc-14 da rand-engine, a última candidata de trabalho antes da avaliação e da 1.0?" (its five deliveries in order of priority; left out: splitting each guide; the tail leaves first only by the operator's word) → "Aprovar (Recomendado)".
- **60**: "Para a rc-14, alguns testes existentes da rand-engine precisam mudar. Você aprova?" (page names; the comparison page's test moves to the Why page, the `speed.py` link to the benchmark page's test; page counts 17 to 21 and 18 to 22; the `get_df` refusal text; the internal record's folder and head; the speed-claim list; the only removal is ruling 57's) → "Aprovar (Recomendado)".
- **61**: "Os writers da rand-engine têm mais três atributos públicos que nenhuma página ensina: write_format, write_mode e write_options. É o mesmo caso dos seis que você já mandou esconder, e a 1.0 os congelaria. Torno privados também? Três leituras em testes passam a usar o nome novo." → "Tornar privados (Recomendado)".
- **62**: "O README da versão 0.7.0, que continua no PyPI, tem seis links para arquivos de documentação no GitHub com os nomes antigos. Quando a 1.0 chegar à branch master, esses seis links vão dar "página não encontrada". Os links das versões 0.8.0 e 0.8.1 continuam funcionando. Você aceita essa quebra?" → "Aceitar (Recomendado)".

- **63** (the PLAN): "Você aprova o plano técnico da rc-14 da rand-engine?" (four jobs; 1, 2 and 3 together; the measurement on GitHub starts once 1 and 2 are merged, without waiting for the site; past 90 minutes a cell becomes an explained gap) → "Aprovar (Recomendado)".

Main thread, delegated (grill record), each landed where it belongs: D1 (D102.4), D2 (D99.5), D3 (D98.2), D4 (D100.7), D5 (D102.7), D6 to D8 (PLAN), D9, D12 and D13 (each comparator at its newest release and in its quickest competent form, one column recipe for Faker and Mimesis: `job2.md`), D10 and D11 (D106.1 to D106.4), D14 (D106.7), D15 (D106.6), D16 (`job4.md`).
