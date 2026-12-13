# PLAN — Release: 0.8.2, candidate 12

**Status:** Draft
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-12/SPEC.md`

Sources: the as-is review `.dadaia/reports/rand-engine/2026-12-13-dd-sw-engineer-sr-rc12-asis.md` (read at `3474c84`), the grill record `.dadaia/reports/rand-engine/2026-12-13T202226Z-main-thread-grill-rc12-gaps.md` (rulings 28-35 and B1-B20 override the as-is wherever they differ), the proposed ADRs 0006 (alias sampler, intended amends 0004), 0007 (nullable fk, intended amends 0005), 0008 (native columns, intended amends 0003). Every line number below was read at `3474c84`. Job files are the next task; none exists yet.

## 1. As-is review

Bug history read: `bugs.py status` and the ledger rows of the touched units (core 19, validators 20, writers 6, main 5, cli 2 as in rc-11). Repetition found: the weights domain (`distincts-prop-negative-weight-drops-value`, `spark-mixed-type-pool-refused`) was patched at the validator while the expansion in the engine stayed; the structural cause is the list of sum(weights) items, removed by Job 6. The writers' mode and overwrite rules grew four special cases (`_remove`, `_commit_directory`, the `numFiles` file check, the SQLite-only mode check); Job 2 collapses them into one matcher and one refusal helper.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `core/_np_core.py` `_alias_draw` (:54-68) | two array draws per call (:66, :68); poisson and zipf call it (:193, :203) | 0 | REBUILD | rulings 34, B2: one uniform per row, `x = rng.random(size) * n; i = x.astype(int64); coin = x - i`; the table build keeps the Vose loop with `weights / weights.sum() * n` |
| `_np_core.py` `gen_distincts_prop` (:226-228) | expands a list of sum(weights) items | 1 (`distincts-prop-negative-weight-drops-value`) | REBUILD | ruling 30: values list plus `_alias_draw`; no list built |
| `_np_core.py` `gen_dates` (:240-249), `_format_dates` (:107-121) | date-only takes the day-index path; a time directive formats every row (about 14x slower, researcher as-is s1) | 0 | REBUILD | ruling 30 approves by name (invariant 12); FR82; Job 7 |
| `_np_core.py` new `gen_date`, `gen_timestamp`, `gen_decimal`, `decimal_type`, `native_text` | absent | n/a | ADD | rulings 28, 29, B4, B19; the ADD sits after the REBUILDs of the same file |
| `core/_spark_core.py` `gen_distincts_prop` (:80-82) | list expansion | 0 | REBUILD | cumulative thresholds against one `F.rand()` aux column; `gen_distincts` untouched (§2a) |
| `_spark_core.py` `gen_ints` (:37) | default `long` | 0 | KEEP | B7: the default moves to `NPCore.gen_ints`' signature read by `SparkGenerator.get_df`; `SparkCore.gen_ints` unchanged |
| `core/_py_core.py` `gen_distincts_map_prop` | pairs expanded per category; `_level_columns` | 0 | REBUILD | ruling 35, B3: `_level_columns(rows, size, rng, weights=None)`, one ternary `rng.integers` or `_alias_draw`; the two other `gen_*` bodies unchanged |
| `_py_core._as_text` | compose parts of ordinary methods only | 0 | UPDATE | one line: native parts become text through `native_text` (SPEC gap 3, §5) |
| `validators/catalog.py` integer row (:140-142) | `defaults` overlay for Spark | 0 | UPDATE | B7: the overlay and its merge leave (`spec_validator._spark` :495, `spark_generator.get_df` :219-220) |
| `catalog.py` `Method`, `METHOD_CATALOG` | no per-method refusal data | 0 | UPDATE | `Method.refuses: tuple[str, ...]`; rows for date, timestamp, decimal (NumPy first, BOTH in Job 10) |
| `spec_validator.py` `_excluded` (:408-412) | by-name rule: pk/fk/correlated | 3 (rc-10 rulings) | REBUILD | B11: a loop over `method.refuses`; `_modifiers` conditional on `"anomaly_rate" not in method.refuses` |
| `spec_validator.py` `_weight_problem` (:224-230) | int-only | 2 | REBUILD | D78.1: finite int or float, not bool, not negative, at least one positive, finite sum |
| `spec_validator.py` `_spark` (:484-497), `_legacy` (:88-93), `_label` (:52) | fix texts that propose refused forms | 0 | UPDATE | FR86: fix text derived from `Method.refuses` |
| `main/data_generator.py` `__refuse_ungeneratable` (:170-184), `stream_dict` (:388-397) | `cannot_generate` fix None; datetimes through `StreamHandler.convert_dt_to_str` | 0 | UPDATE | FR86; B6: `native_text` called before `convert_dt_to_str`, whose body stays |
| `main/_rand_generator.py` `_column` | already wraps Arrow arrays | 0 | KEEP | native dtypes need no change |
| `file_handlers/file_handler.py` `_tz_aware_as_text` (:89-92) | pandas `DatetimeTZDtype` only | 0 | KEEP | an `ArrowDtype` timestamp is not a `DatetimeTZDtype`; Job 9 pins it with a test |
| `file_handlers/writer.py` `_remove`, `mode()` | default "overwrite", value unvalidated; junction sent to `rmtree` | 6 | REBUILD | seam e |
| `file_handlers/_writer_batch.py` `_part_path` (:74-79), `_add_parts` (:82-94), `_commit_directory` (:97-111), SQLite mode check (:220-221) | whole-folder swap; SQLite-only mode check | 6 | REBUILD | one matcher, one refusal helper; the four units shrink or go |
| `file_handlers/_writer_stream.py` (:58-60, :109-112) | `overwrite` clears every entry | 6 | UPDATE | removes owned parts before the first microbatch |
| `main/spark_generator.py` `get_df` (:205-232) | merges catalog `defaults` | 0 | UPDATE | fills the int default from the `NPCore.gen_ints` signature |
| `cli.py` (:8, :48-67, :73) | top-level library import; one message for every illegal stem | 2 | UPDATE | records 363, 371, 372, 375, 376, 379, 382, 391, 400, 403, 404 (Job 4) |
| `scripts/catalog_artifacts.py` (:87, :119-122) | alphabet typed twice; restates the Required flag | 0 | UPDATE | one source for each; artifacts regenerate in the same job as any catalog change |
| `benchmarks/speed.py` | `SAMPLE_KWARGS`, `MODIFIERS`, no exempt set, no variants | 0 | UPDATE | B1: `EXEMPT`; a named `VARIANTS` mechanism; the fk modifier row |
| `tests/test_1_dataset.py` `drop` helper, sibling gate | gone with `8196c6e` (ruling 32) | n/a | DELETE (done) | the as-is's J4 does not exist; nullable-fk adds partitions, never a `dropna()` on an existing assert |

### 1.1 Authorities

| question | authority after the change | consults | deleted |
|---|---|---|---|
| the index of a weighted draw | `_alias_draw` (NumPy, one uniform per row) | `gen_distincts_prop`, `gen_distincts_map_prop`, `gen_poisson`, `gen_zipf`; Spark: cumulative thresholds in `SparkCore.gen_distincts_prop` | the sum(weights) list in three places; the two-number draw |
| the weight domain | `_weight_problem` (D78.1), one function for weights and map pairs | `check` on both engines | the int-only rule |
| which column keys a method refuses | `Method.refuses` in the catalog | `_excluded`, `_modifiers`, the Spark fix text | the by-name rule in `_excluded` |
| the type of a `decimal` column | `decimal_type(min, max, scale)` in `_np_core` | gen, catalog `out`, validator check, Spark `DecimalType` | (none, new) |
| the text of a native value | `native_text(array)` in `_np_core` | CSV, JSON, SQLite writers, `stream_dict`, `_py_core._as_text` | per-writer formatting of datetimes |
| which files the writer owns | one matcher `^part[_-][0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}(-[0-9a-f]{4}-[0-9a-f]{12})?\.<ext>$`, regular files only, `<ext>` from `handle_path` | `numFiles` overwrite, stream overwrite | `_remove`, `_commit_directory`, the `_part_path` loop, `shutil.rmtree` of user folders |
| the Spark `integer` default | the `NPCore.gen_ints` signature | `SparkGenerator.get_df` | catalog `defaults`, the merge in `_spark` |
| which rows the benchmark does not compare to base | `EXEMPT` in `benchmarks/speed.py`, printed in the page | `compare`, `render` | (none) |

## 2. Design seams

### 2a. The sampler

`x = rng.random(size) * n; i = x.astype(np.int64); coin = x - i; idx = np.where(coin < prob[i], i, alias[i])`. `x - i` is exact in float64; for n not a power of two `x < n` strictly, so no clamp. The coin keeps 53 - ceil(log2 n) bits: error at most n * 2^-53 per draw (about 1e-9 at n = 2^23); nothing is refused above (a table that large is unreachable; a `ponytail:` comment names it). Build: `scaled = weights / weights.sum() * n` (this order does not overflow on subnormal weights). Zero weights get `prob = 0` and are never drawn (verified on 300 random vectors, 30% zeros: 0 hits). Chunk invariance of `weighted_choice` and `poisson` holds because one number is drawn per row. Measured at 1M rows, best of 5, in scratch: `weighted_choice` 7.6 to 20.3 ms (2.7x), `poisson` 13.1 to 15.7 (1.20x), `weighted_choice_map` generator 22.0 to 34.2 (1.55x; 10M rows 326 to 382 ms, 1.17x), `zipf` 15.9 to 17.7 (1.11x). In-place, `take`, `copyto` and `intp` variants gave no gain (14.4-15.4 ms). The independent oracle of the RED task uses `rng.random`, `cumsum` and a Vose loop written in the test. Spark: normalise `cum / cum[-1]`, `aux = F.rand()` as a column, `idx = F.size(F.filter(F.array(*thresholds), lambda t: t <= aux))`, K = 1 is `F.lit(0)`, then the five-line broadcast-pool join duplicated from `gen_distincts`, which stays untouched. Probed on pyspark 3.5.8: `rand` appears once per row in the plan (0 mismatches of `u` against `u*1`); weights `{1e9, 1, 0.5, 0}` over 200k rows build no list.

Risk to the operator: the real `weighted_choice_map` row (through `get_df`) may exceed 1.3x its base at 1M rows (the generator alone is 1.55x). B1 says the implementer stops and the main thread asks the operator; the main thread may ask before Job 6.

### 2b. Native columns

`date` and `timestamp` share the `epoch_seconds` draw of the same key and seed. `date` = `secs // 86400` cast int32 to `pa.date32()`; `timestamp` = `secs * 10**6` cast to `pa.timestamp("us", tz="UTC")` (B4). `decimal`: the int64 lattice of `float_lattice_bounds`, 128-bit sign extension (`buf[:, 0] = k; buf[:, 1] = k >> 63`, `pa.Array.from_buffers(pa.decimal128(p, s), n, [None, pa.py_buffer(buf)])`), no float, no Python object per row (0.008 s per 1M, exact against `Decimal` at scales 0, 2, 18). Precision `max(digits of the larger |lattice bound|, scale, 1)`, refused above 18; Spark refuses a lattice wider than 2**53 through a Spark check mapped over the NumPy `decimal_lattice` check. `native_text` (B19): date32 `cast(pa.string())` (0.030 s per 1M); timestamp cast to naive `timestamp("s")`, string, `pc.replace_substring(" ", "T")`, `binary_join_element_wise(..., "Z", "")` (0.104 s; `pc.strftime` is 0.754 s, rejected; no time-zone database needed); decimal by integer path `abs` int64, string, `utf8_lpad(scale+1, "0")`, slice-and-join with ".", sign by `if_else` (0.15 s at scale 2, 0.20 s at scale 18; Arrow's `decimal128` cast writes `0E-18` and `1.2345E-14` at scale >= 7, rejected). Other types pass through. Two callers: the CSV, JSON and SQLite writers (SQLite stores TEXT, `pd.NA` is NULL, B5) and `stream_dict`. `_tz_aware_as_text` stays. The catalog row of each new method is NumPy-only in Job 8 and BOTH in Job 10, so a validated spec always generates. The new methods take `null_rate` and refuse the anomaly keys (B16).

### 2c. The benchmark

`SAMPLE_KWARGS` must cover every `map_methods` key or `plan_keys` exits, and `test_benchmark_inventory_covers_every_numpy_catalog_method` forces it; a method absent in base is recorded "absent, recorded" through `plan_keys`/`shared`. `EXEMPT = ("weighted_choice",)` is checked in `compare` through `key(r)[0]`, and `render` prints "exempt from the base gate until the 1.0.0 tag". `MODIFIERS` rows are judged by `compare_modifiers` against the unmodified column (limit `MODIFIER_LIMIT`); the nullable fk adds `"fk_null_rate": {"method": "fk", "null_rate": 0.1}` with a limit of 1.75, and `fk_row`/`serve` apply the modifier fields to the `c` column of the compiled document. The `date_text` time-format row is a named `VARIANTS` entry (`serve` resolves it to method plus kwarg overrides, `plan_keys` accepts it when its method is a head key, `compare` compares it to base when the method is in base). `LIMIT` is 1.3; a row above it stops the implementer (B1). Estimated local run of `speed.py`: about 75 s head plus about as much base (estimate from the sum of best samples of `docs/benchmarks.json`, 12.5 s; not measured).

### 2d. The lock

`poetry update pandas --lock --no-interaction` in a scratch copy took 33 s (Poetry 2.5.1): pandas 2.2.3 to 3.1.2; numpy gains a second marker block (2.1.1 for `python_version < "3.14"`, 2.5.5 for `>= "3.14"`); the pytz block leaves; tzdata gains the marker `sys_platform == "win32" or "emscripten"`; `content-hash` unchanged; pyspark 3.5.8 and pyarrow 23.0.1 unchanged; `pyproject.toml` unchanged (`pandas >=2.2,<4`). CI run 49166713177 on `feature/0.8.2`: all legs on pandas 3.1.2 passed (macOS 3.11 with pyspark 3.5.10: 2982 passed, 7 skipped; Windows 3.11: 2948 passed, 41 skipped); the ubuntu 3.11 floor leg pins pandas 2.2.0. No test edit is expected. The job's hand-back records the `verify:` duration on pandas 3 beside the baseline 181.60 s on pandas 2.2.3 (`.dadaia/tmp/main-thread/20261213/hotfix-sibling-codeql-merge.log`), with the log paths (B13). The lock does not move in the other jobs.

### 2e. The writers

One matcher (§1.1) used by `numFiles` overwrite, stream overwrite and the append refusal. One refusal helper raises `RandEngineError` before anything is written: `numFiles` onto a regular file, a single-file save onto a folder, a stream `start` onto a file; an OS error stays `OSError`. The mode is closed to `overwrite` and `append`, refused in `FileWriter.mode()`; the SQLite-only check at `_writer_batch.py:220-221` goes. Folder overwrite: stage and generate (a failure leaves the destination untouched); snapshot the owned names (new parts match the matcher too); move the new parts in (`mkdir(exist_ok=True)` when the destination is missing); unlink the snapshot. A crash after the move leaves old beside new (not atomic, the docs say so); a single-file overwrite stays atomic (`os.replace`). A symlinked destination folder is written into. `_remove`, `_commit_directory`, `shutil.rmtree` (but for the writer's own staging folder) and the `_part_path` loop are deleted. Stream `start` with `overwrite` removes owned parts before the first microbatch. Tests that pin the old behaviour (`tests/test_5_files_write_batch.py:764-771`, `:1155`, `:1195`; `tests/test_5_files_write_stream.py:234`) are retargeted by the job as a contract change ruled by SPEC FR83.

### 2f. Per-method modifier data

`Method.refuses` tuple: pk (`null_rate`, `anomaly_rate`, `anomaly_values`, `apply`), fk (the anomaly keys; `null_rate` too until Job 11 removes it), the four correlated methods (the three modifiers), date, timestamp and decimal (the anomaly keys), ordinary methods `()`. `_excluded` loops over it; the Spark fix text derives from the data: `remove X` when refused on both engines, `use DataGenerator for X` otherwise, `DataGenerator.from_dataset` when the method has a `references` param.

## DAG

At most four agents at once, at most eight tasks per job, one behaviour per job (B14). Each behaviour is a RED test task first, then its implementation task; a DELETE or REBUILD task precedes an ADD task. Line counts are estimates, measured at merge by `git diff --numstat`. `who`: `sr` for the sampler, writers, `gen_dates`, the contract RED tests and the text helper; `jr` for docs, mechanical re-pins after a RED exists, tests-only items.

| job | wave | waits on | tasks (est.) | W: |
|---|---|---|---|---|
| Job 1 lock | 0 | none | 1 jr | `poetry.lock` |
| Job 2 writers (FR83) | 1 | Job 1 | 6 (sr) | `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py` |
| Job 3 validator records (FR86, intake 352, 386-388, 393, 396, 365; `Method.refuses`) | 1 | Job 1 | 7 (4 sr, 3 jr) | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `examples/common_rand_specs.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f1_corpus_right.py`, `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py`, `tests/test_1_dataset.py`, `tests/test_1_catalog.py`, `tests/test_2_data_generator.py` |
| Job 4 CLI and scripts records (363, 371, 372, 375, 376, 379, 382, 391, 400, 403, 404) | 1 | Job 1 | 6 (2 sr, 4 jr) | `rand_engine/cli.py`, `rand_engine/validators/dataset.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `tests/test_9_cli.py`, `tests/test_docs.py`, `tests/test_8_consistency.py` |
| Job 5 benchmark contract (B1, AC78.6, and the retarget of the committed-artifact tests, §5 gap 2) | 1 | Job 1 | 4 (2 sr, 2 jr) | `benchmarks/speed.py`, `tests/test_benchmarks.py` |
| Job 6 weights and sampler (FR78, `gen_distincts_map_prop`, ruling 30, 34, 35) | 2 | Jobs 3, 5 | 8 (6 sr, 2 jr) | `rand_engine/core/_np_core.py`, `rand_engine/core/_spark_core.py`, `rand_engine/core/_py_core.py`, `tests/test_0_np_core.py`, `tests/test_0_py_core.py`, `tests/test_0_spark_core.py`, `tests/test_2_data_generator.py`, `tests/fixtures/f2_seed_oracle.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f1_corpus_right.py`, `tests/test_1_spec_validator.py`, `tests/test_3_spark_generator.py` |
| Job 7 `gen_dates` (FR82, ruling 30) | 3 | Job 6 | 4 (3 sr, 1 jr) | `rand_engine/core/_np_core.py`, `tests/test_0_np_core.py`, `benchmarks/speed.py`, `tests/test_benchmarks.py` |
| Job 8 NumPy native types (FR79, FR80: `date`, `timestamp`, `decimal` on NumPy) | 4 | Job 7 | 8 (6 sr, 2 jr) | `rand_engine/core/_np_core.py`, `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `rand_engine/main/_rand_generator.py`, `benchmarks/speed.py`, `tests/test_benchmarks.py`, `tests/test_0_np_core.py`, `tests/test_2_data_generator.py`, `tests/test_1_catalog.py`, `tests/test_1_spec_validator.py`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f2_seed_oracle.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` |
| Job 9 native text (B5, B6, B19) | 5 | Job 8 | 6 (4 sr, 2 jr) | `rand_engine/core/_np_core.py`, `rand_engine/core/_py_core.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/main/data_generator.py`, `tests/test_5_files_write_batch.py`, `tests/test_6_stream_objects.py`, `tests/test_0_py_core.py`, `tests/test_0_np_core.py` |
| Job 10 Spark types (B9) | 5 | Job 8 | 6 (4 sr, 2 jr) | `rand_engine/core/_spark_core.py`, `rand_engine/main/spark_generator.py`, `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt`, `tests/test_3_spark_generator.py`, `tests/test_1_catalog.py`, `tests/test_0_spark_core.py` |
| Job 11 nullable fk (FR81, B11) | 6 | Job 10 | 6 (4 sr, 2 jr) | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `rand_engine/main/data_generator.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f1_corpus_right.py`, `tests/test_8_consistency.py`, `tests/test_3_spark_generator.py`, `tests/test_1_spec_validator.py`, `benchmarks/speed.py`, `tests/test_benchmarks.py`, `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` |
| Job 12 Spark `integer` int32 (FR85, B7) | 7 | Job 11 | 5 (3 sr, 2 jr) | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `rand_engine/main/spark_generator.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/test_1_catalog.py`, `tests/test_3_spark_generator.py`, `tests/test_1_spec_validator.py` |
| Job 13 docs, skill, llms, CHANGELOG (FR87, FR88) | 8 | Jobs 2, 4, 12 | 6 (jr) | `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/3_WRITING_FILES.md`, `docs/errors.md`, `docs/compatibility.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt`, `CHANGELOG.md`, `README.md`, `tests/test_docs.py` |
| Reconciliation | 8 | Job 13 | the rc's | `specs/ADRs/decisions.jsonl`, `specs/constitution.md`, `specs/memory/**`, `specs/backlog/BACKLOG.json`, `specs/releases/0.8.2/_RELEASE.json`, `docs/benchmarks.json` |

The checker forbids overlapping `W:` inside a wave, so waves 2 to 8 are a chain but for Jobs 9 and 10: `_np_core.py` merges in the order Job 6, Job 7, Job 8, Job 9 (B14); Jobs 9 and 10 are disjoint but for `_np_core.py` and `catalog.py`, so Job 9 touches `_np_core.py` only after Job 8 merged and Job 10 does not touch it (its Spark width check lives in `spec_validator.py`); they run together. Job 11 waits on Job 10 (shared catalog, corpus, `test_3_spark_generator.py`). Wave 1: four agents, `W:` disjoint but for `tests/test_1_catalog.py`/`tests/test_2_data_generator.py` (Job 3 only) and `benchmarks/speed.py` (Job 5 only). Line estimates (net, tests excluded): Job 2 -60, Job 3 -10, Job 4 -5, Job 5 +30, Job 6 +20 (the list expansion goes, the sampler is one function), Job 7 -20, Job 8 +110 over three methods and one helper, Job 9 +45, Job 10 +60, Job 11 -15, Job 12 -20, Job 13 +0 net text. Jobs 8, 9 and 10 grow the feature by decree of rulings 28, 29, B9 and B19; the rest hold or shrink it.

Total: 13 jobs, 73 tasks estimated (Job 1 1, Job 2 6, Job 3 7, Job 4 6, Job 5 4, Job 6 8, Job 7 4, Job 8 8, Job 9 6, Job 10 6, Job 11 6, Job 12 5, Job 13 6).

## 4. Gates

- Job gate: the repo's `verify:`; an implementer's done is `verify:` plus the test directories its change reaches. No new gate, step, preflight, matrix, review round or dependency. Every catalog change regenerates the derived artifacts (`scripts/catalog_artifacts.py`; drift tests in `tests/test_docs.py`) inside the same job.
- A job that finds a task above 100 new lines splits it at its `W:` boundary.

### Risks

| risk | control |
|---|---|
| `weighted_choice_map` row above 1.3x its base at 1M rows (generator alone 1.55x) | B1: the implementer stops at the first measured row above 1.3; the main thread asks the operator; only `weighted_choice` is in `EXEMPT` |
| Committed-artifact tests: `tests/test_benchmarks.py:322-340` pin `docs/benchmarks.json` (`TERMINAL_HEAD`/`TERMINAL_BASE` at 312-313, rows equal to `SAMPLE_KWARGS` x sizes + `SINKS` + `MODIFIERS`); `test_benchmark_inventory_covers_every_numpy_catalog_method` (:45-47) | Job 5 retargets them once so every later job stays green (default pending a ruling, §5); the real re-record is in the reconcile |
| A coin resolution loss for a huge table | stated above; not refused |
| `rows: 2.0` is inexpressible in JSON Schema draft 2020-12 | docs name it (intake 329); only the fk-in-a-plain-map half is schema-expressible |
| Decimal text with scientific notation | the integer path of `native_text`, a test per scale 0, 2, 18 |
| Windows has no tz database | `native_text` reads none; `_tz_aware_as_text` unchanged |
| Time-to-green of `verify:` on pandas 3 | recorded by Job 1 beside 181.60 s |

## 5. Where this PLAN and the SPEC differ

1. AC87.16, `rows: 2.0`: inexpressible in JSON Schema (SPEC.md:218); only the fk half is a schema assert. Needs `dd-product-engineer`.
2. The asserts table lists no row for the committed-artifact tests (`tests/test_benchmarks.py:45-47`, `:312-340`). Default: Job 5 retargets them; needs a main-thread ruling.
3. The SPEC is silent on `date`, `timestamp` or `decimal` as a `compose` part (`spec_validator.py` `_compose_rules`, where `sub.kind != "ordinary"`). Default: allowed through one line in `_py_core._as_text`; needs an AC.
4. AC85.4 asks docs to correct an int64 default; `docs/2_SPARK_GENERATOR.md:92` and `skills/rand-engine/SKILL.md:101` state none (only the memory atoms `specs/memory/product/generation/spark-generator.md:28` and `specs/memory/product/spec/rand-spec-grammar.md:37` do), so the docs ADD the sentence.
5. AC87.15 (ADR 0005 `measured_by` repair, `chore(adrs): repair`) and AC88.4 (the Direction line, with the stale sibling rule at `specs/memory/product/quality/benchmarks.md:33` and `specs/memory/QUALITY.md:37`) belong to the reconcile.
6. The three ADRs are proposed with `amends: null` (the ledger check refuses a proposed record naming an accepted one, ADR 0005); the main thread sets `amends` 0004, 0005 and 0003 at acceptance.

## 6. Reconciliation (the rc's last commits)

ADRs 0006, 0007, 0008 accepted by the operator and `amends` set; ADR 0005 `measured_by` repair; the constitution Direction line; the memory pass (product engineer); the `docs/benchmarks.json` re-record; backlog exits; `_RELEASE.json`.
