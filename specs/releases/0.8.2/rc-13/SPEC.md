# SPEC — Release: 0.8.2, candidate 13 (the last code candidate before 1.0: memory budget, stream rate, the API freeze)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-25
**Origin:** backlog:hardware-chunk-study,memory-budget-chunked-output,stream-rate-per-microbatch; bugs:integer-small-int-values-depend-on-batch-size,speed-gate-base-rows-all-absent

- Sources: grill record `.dadaia/reports/rand-engine/2026-12-24T131000Z-main-thread-grill-rc13-memory.md` (operator rulings 43-48, main-thread rulings C1-C3); as-is review `.dadaia/reports/rand-engine/2026-12-24-rc13-asis.md` ("as-is §n", at `c66ccc4`; C1 adopts its design); study `.dadaia/reports/rand-engine/2026-12-15-chunk-study/STUDY.md` ("study §n"); `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md` ("intake n").
- `hardware-chunk-study` is delivered: the study was presented to the operator on 2026-12-24 and fed rulings 43 and 44.
- Operator demands outside the backlog: rulings 38 (intake 423) and 42 (intake 433), §6.
- Main-thread picks (C2): intake 421, 461, 469, and the docs items of 465 and 469.
- Invariant 12, approval by name: `NPCore.gen_ints` by ruling 45; `StreamHandler` by ruling 50, the operator's approval by name (its backlog entry: "StreamHandler is operator code (invariant 12): the SPEC Origin names it"). No other v0.6.4 body changes.
- Vehicle (operator, 2026-12-08): nothing is published before 1.0.0; `pyproject.toml` stays `0.8.2`; CHANGELOG under `## [Unreleased]`; each break is named a 1.0 change. Deadline (operator, 2026-12-24): "Vamos que não podemos fechar o ano sem essa versão final 1.0.0".

## Bug window review

Prior candidate rc-12 judged four fixes KEEP (`9c3b93a`, `1389167`, `8196c6e`, `f098b61`). `git log -E --grep '^(fix|refactor)\(bugs\): ' 5b28190..HEAD` prints six, all rc-12's: `b58ace5` (reverted by `e56ea3f`), `3f11816`, `828db55`, `f491a92`, `08299bc`, `35a0679`.

| bug | RED test | fix | pattern hit | verdict | why |
|---|---|---|---|---|---|
| `date-format-directive-rule-misses-repeat-and-empty` (MEDIUM, caused by `0.7.0-rc2/J4.T2`) | `c45226d`; `ab7817a` turns refusal rows into acceptance rows; `8947cb9` | REBUILD `3f11816`, `_np_core.py` +2/−2: the bound parse also catches `re.error`; a format with no token gives empty text | tests the fix changed (ruled: operator ruling 41 (8)) | KEEP | one clause in the one bound parser of both engines; no rule added; no child bug |
| `spark-column-name-with-backtick-or-dot-raises-in-text-gens` (MEDIUM, caused by `spark-timestamps-depend-on-timezone`) | `e304381`, `5bd9939`, `cfcd030`, `d4f76e8` | REBUILD `828db55` draw seam +19/−16, `f491a92` +9/−11, `08299bc` +6/−6 | a test the fix changed; two REBUILDs of `gen_distincts` in one lane | KEEP | no gen re-reads its column by a parsed name; `08299bc` corrects `f491a92` before merge; no child bug; bodies approved (ruling 39) |
| `spark-distincts-column-named-like-a-frame-column-is-ambiguous` (MEDIUM, caused by `none`) | same-name cells of `d4f76e8` | `35a0679`, a message-only pointer to `08299bc` | none | KEEP | judged with `08299bc` |

- Open: only `setuptools-ghsa-xmj3-open-on-master` (CRITICAL, default branch, closes at the 1.0.0 promote).
- The Origin bugs predate the window (`d3493e95`, `d025a9a6`), children of no window fix; `speed.py`'s fourth bug: its fix adds only the zero-rows exit (C3).

No fix is REBUILD; no bug is proposed.

## 1. Problem

- Writers generate a whole file or part as one frame unless `maxRowsPerBatch` is set; `get_df` has no guard; 10^7 mixed rows to Parquet peak at 1.36 GB (study §0).
- `stream_dict` sleeps after each record, about 5 records/s by default; a bound of 0 raises `ZeroDivisionError`.
- `from_schema` maps Arrow dates to text and refuses decimals and zoned timestamps (ruling 38).
- `int8`, `uint8`, `int16`, `uint16` integers change seeded values with the batch size (as-is §0.1; ADR 0004).
- The Benchmarks run of `c66ccc4` compared 0 of 54 base rows and passed (as-is §0.2).

## 2. Measurable goals

- `mixed10` (study §1), 10^7 rows, Parquet, default budget: peak at most 1.1 GB, against 1.36 GB (AC92.10).
- Output under the budget byte-identical to today's; above it, every chunk-invariant method keeps its values (AC92.3, AC92.4).
- The code set stays the 18 codes; `rand_engine.__all__` its five names; no new runtime dependency.

- Waves (C2; the PLAN's DAG): 1 FR89-FR92; 2 FR93-FR95; 3 FR96; then FR97.

## 3. Non-goals

- Parallel writing in any form: threads, processes, a writer pipeline, interleaved parts (ruling 43).
- Throughput in `plan()` (ruling 48); chunk-invariant `zipf` and `compose` (ruling 46).
- A JSON writer rewrite and Arrow-direct writing (named by the backlog outcome).
- `max_memory` on `SparkGenerator` or a writer; reading RSS in the library.
- The study curves on a public page (backlog `public-benchmark-page`); the Spark `choice` pool as an array literal (intake 456).

## 4. Requirements

Labels: operator ruling, C<n> (main thread), agent default, unruled.

### FR89 — Records and residue (Job 1)

- D89.1 (intake 421): `docs/benchmarks.json` and `docs/BENCHMARKS.md` are the artifact of Benchmarks run 51593871830 of `c66ccc4`.
- D89.2 (C3; operator ruling 51): the base runs every row whose method it has; a run that compares zero base rows exits non-zero after writing its report.
- D89.3 (ruling 42): the duplicate CLI test leaves.
- D89.4 (intake 461): `_map_weights` judges the cross-pool sum over well-formed pairs only and drops its repeat of `_map_rule`'s dict test.
- AC89.1 (unit, `tests/test_benchmarks.py`): `TERMINAL_HEAD` is `c66ccc49c48abc8ba2c33b10da5fad07cca518ea`, `TERMINAL_BASE` unchanged, `UNRECORDED` empty.
- AC89.2 (unit, same file): a fake base without `rand_engine.validators.catalog` records a base time for a method it has; a run with no compared row exits non-zero and writes both report files.
- AC89.3 (a grep): `git grep -n test_generate_column_map_stem_refused_by_the_name_rule -- tests` prints nothing.
- AC89.4 (unit, `tests/test_1_spec_validator.py`): a `weighted_choice_map` with one malformed pair and an overflowing float64 sum over the other pools gets exactly two records, the pair's and the sum's at `<c>.map`.
- AC89.5 (a read): the comment at `benchmarks/speed.py:79` names no delivery process.

### FR90 — Small integers do not depend on the batch size (Job 2)

- D90.1 (ruling 45): `NPCore.gen_ints` draws `int8`, `uint8`, `int16`, `uint16` at `int32` and casts; other types draw as today.
- AC90.1 (unit, `tests/test_0_np_core.py`, RED first): per type, seed 1: ten `gen_ints` calls of 100 rows on one generator equal one call of 1000, and 20,000 rows drawn in calls of 1,001 rows equal one call of 20,000 (red today for all four types; C4).
- AC90.2 (unit, same file): the four keep their dtype and `[min, max]`; the seeded literals of wider types pass unchanged.

### FR91 — `from_schema` maps the native types (Job 3; ruling 38)

- D91.1: `date32`, `date64` give `date`, `start` `2000-01-01`, `end` `2030-12-31`.
- D91.2: `timestamp` of any unit and zone gives `timestamp`, same bounds; output `timestamp[us, tz=UTC]`.
- D91.3: `decimal32/64/128(p, s)`, 0 <= s <= 18, give `decimal`, `scale` s, `min` 0, `max` `min(1000, (10**min(p, 15) - 1) / 10**s)`; precision follows the bounds.
- D91.4: `decimal256`, scale outside 0-18, time, duration, binary, nested, dictionary, extension, interval: refused `missing_method`, as today.
- AC91.1 (unit, `tests/test_4_rand_specs_helpers.py`): each mapping gives its recipe and, generated, its dtype; `decimal128(12, 2)` gives `decimal128(6, 2)`.
- AC91.2 (unit, same file): each D91.4 type gets one `missing_method` record naming the field; an override replaces it.

### FR92 — The memory budget (Job 4; rulings 43, 44, 46)

- D92.1 (backlog; ruling 44): `max_memory="1GB"` on `DataGenerator(...)` and `from_dataset(...)`: a positive `int` of bytes, text `<n>KB`, `<n>MB` or `<n>GB` (decimal units), or `None` (no budget); else `RandEngineError`, fix naming `max_memory`.
- D92.2 (C1): one decider, `file_handlers/_memory.py` `chunk_rows(rows, row_bytes, sink, max_memory)`: `fit = (max_memory - BASELINE) // (row_bytes * FACTOR[sink])`; `rows <= fit` is one frame; else chunks of `clamp(fit, 1_000, 1_000_000)`.
- D92.3 (C1): `BASELINE` 150 MB; `FACTOR` `get_df` 2, `parquet` 3, `csv` 5, `json` 15, `sqlite` 14, `stream_dict` 12; in one place, with a comment naming the machine (study §2: i5-1135G7, pandas 3.1.2, pyarrow 23.0.1).
- D92.4 (ruling 44): the budget is an estimate by format, never a limit; below 1,000-row chunks it is exceeded.
- D92.5: bytes per row are `memory_usage(deep=True)` of a 100-row sample of the evaluated spec on private seed-0 streams, `apply` and modifiers in, `.transformers()` out; no seeded value moves; at most 100,000 rows skip it and run today's path.
- D92.6: `maxRowsPerBatch`, when set, wins.
- D92.7: each file and each `numFiles` part is chunked; SQLite writes its chunks in its one transaction; `writeStream` and `stream_dict` split a microbatch above the budget.
- D92.8 (backlog): `get_df` raises `RandEngineError` before allocating when `BASELINE + rows * row_bytes * 2 > max_memory`: the message, `str(error)`, is `get_df of <rows> rows needs about <estimate>, above max_memory <budget>; lower size(), pass a larger max_memory or None, or use write.save(), which generates in chunks`, and the fix is the advice after the semicolon (C4, ruling 49).
- D92.9 (ruling 48; agent default, unruled: the peak): `plan(format="parquet", max_memory=<the generator's>)` takes `csv`, `parquet`, `json`, `sqlite`, `get_df`, `stream_dict` and returns exactly `{rows, row_bytes, chunk_rows, chunks, peak_bytes}`, `peak_bytes = BASELINE + chunk_rows * row_bytes * FACTOR[format]`; it always samples.
- D92.10: `_file_seam` returns `(schema_def, batch, row_bytes)`; the callable spec is evaluated once per file; `evals/_check.py` reads `[0]`.
- D92.11 (ruling 46): above the budget, `zipf` and multi-part `compose` may differ from `get_df`; `.transformers()` sees one chunk; a type that differs between chunks raises schema drift; `max_memory=None` restores today.
- AC92.1 (unit, new `tests/test_5_memory_budget.py`): `chunk_rows` gives `rows` at `rows <= fit`, `fit` inside the clamp, 1,000 below, 1,000,000 above, `rows` for `None`, each a literal.
- AC92.2 (unit, same file): `10**9`, `"1GB"`, `"512MB"`, `None` accepted; `0`, `-1`, `True`, `"1 GiB"`, `"1.5GB"`, `"abc"` raise `RandEngineError` naming `max_memory`, on both constructors.
- AC92.3 (unit, same file): a 200,000-row spec of chunk-invariant methods: under the default budget, CSV, JSON lines and Parquet bytes equal `max_memory=None`'s; chunked at `max_memory="151MB"`, CSV and JSON lines bytes and the Parquet table equal `None`'s, one row group per chunk (C4).
- AC92.4 (unit, same file): every catalog method but `zipf` and `compose`, 200,000 rows, at the default budget and chunked at `"151MB"`, equals `max_memory=None` in values, nulls and anomalies (C4).
- AC92.5 (unit, same file): one `int64` column, `max_memory="200MB"`: `size(10**7).get_df()` raises with D92.8's message, advice included in `str(error)`, and fix, `tracemalloc` peak below 10 MiB; `size(10**6)` returns; `None` returns `10**7` rows.
- AC92.6 (unit, same file): `plan` returns the five keys per format, `chunk_rows` equal to the decider's, `chunks` equal to `ceil(rows / chunk_rows)`; an unknown format raises `RandEngineError`.
- AC92.7 (unit, same file): a chunked SQLite save reads back equal to `None`'s; a failure in a later chunk leaves an existing table as it was.
- AC92.8 (unit, same file): chunked `writeStream` and `stream_dict` microbatches give `None`'s records, in order.
- AC92.9 (unit, same file): above the budget a transformer gets at most `chunk_rows` rows; an `apply` giving `None` in one chunk and text in another raises schema drift and saves with `None`.
- AC92.10 (no test; one named read): the Job 4 hand-back runs a scratch probe on the implementer's Linux machine, one child process per budget, peak from `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss`: `mixed10` (study §1), 10^7 rows, Parquet: at most 1.1 GB at `"1GB"`, at most 282 MB at `"256MB"` (budget + 10 %); quoted in the closure summary; not a test, not in `verify:`.
- AC92.11 (unit, `tests/integrations/test_public_api.py`): `SparkGenerator` and writer `option()` take no `max_memory`; the pin at `:1177` passes unchanged.

### FR93 — Stream rate per microbatch (Job 5)

- D93.1 (backlog): `stream_dict(min_throughput=None, max_throughput=None)`; both `None` is no sleep; one given sets both.
- D93.2: each microbatch draws `rate = uniform(min, max)` records/s, then sleeps `max(0, size / rate - elapsed)`.
- D93.3: a bound <= 0, or `min > max`, raises `RandEngineError`, fix naming both bounds.
- D93.4: `StreamHandler.sleep_to_contro_throughput` keeps its name; `writeStream` gets no rate.
- AC93.1 (unit, `tests/test_6_stream_objects.py`, `time.sleep` patched): `size(2).stream_dict()` yields 5 ordered records, no sleep; `stream_dict(50, 100)` sleeps twice over 5 records, each in `[0, 2/50]`.
- AC93.2 (unit, same file): `(0, 10)`, `(-1, 1)`, `(10, 5)` raise on the first `next`; `stream_dict(min_throughput=5)` draws as `(5, 5)`.
- AC93.3 (unit, same file): with `size(1)`, one sleep follows each record.

### FR94 — `rand-engine benchmark` (Job 6)

- D94.1 (backlog): `rand-engine benchmark [--max-memory 1GB]` writes `RandSpecs.customers()` as Parquet, CSV, JSON lines at a row count the PLAN fixes, in a temporary folder it removes, and prints per format: format, rows, chunk rows, rows/µs, estimated peak; it reads no RSS.
- AC94.1 (unit, `tests/test_9_cli.py`, rows patched small): exit 0; three lines, five fields each; chunk rows equal `plan(format)["chunk_rows"]`; no file left.
- AC94.2 (unit, same file): `--max-memory 256MB` prints `plan`'s chunk rows at that budget; `--max-memory abc` exits 1 with one `error:` line, the decider's.
- AC94.3 (a read): the Job 6 hand-back quotes the default run's wall time, under 60 s.

### FR95 — The four renames (Job 7; ruling 47)

- D95.1: `trigger(frequency=)` becomes `trigger(interval=)`.
- D95.2: `SparkGenerator(spark, F, metadata, seed=None)` becomes `SparkGenerator(spark, F, random_spec, seed=None)`; the instance attribute `metadata` becomes `random_spec` (operator ruling 52).
- D95.3 (agent default, unruled: the name; PLAN Job 4): `wrapped_df_generator` becomes the private `_batch_def`.
- D95.4: `FileWriterError`, never raised, is deleted.
- AC95.1 (unit, `tests/test_5_files_write_stream.py`): `trigger(interval=0.1)` streams; `trigger(frequency=0.1)` raises `TypeError`; `interval` is annotated `float`.
- AC95.2 (unit, `tests/integrations/test_public_api.py`): `SparkGenerator.__init__` parameters are `["self", "spark", "F", "random_spec", "seed"]`; a generator has `random_spec` and no `metadata` attribute.
- AC95.3 (unit, `tests/test_docs.py`): `DataGenerator.wrapped_df_generator` and `exceptions.FileWriterError` are gone.
- AC95.4 (a grep): `git grep -nE "wrapped_df_generator|FileWriterError|frequency=" -- rand_engine docs skills evals tests README.md ':!docs/compatibility.md'` prints nothing but AC95.3's absence pins in `tests/test_docs.py` (C4).

### FR96 — Docs, skill, `llms.txt`, CHANGELOG (a jr job after Job 7; C2)

- AC96.1 (a read): `docs/compatibility.md` "Move from 0.8 to 1.0" states each item below under "Breaking and seeded-value changes", with its migration.
- AC96.2 (a read): `docs/3_WRITING_FILES.md` states the budget as an estimate, `max_memory=None`, `plan()`, where chunking starts and D92.11's effects.
- AC96.3 (a read): `docs/1_DATA_GENERATOR.md:32` and `docs/5_RECIPES.md:105` state the per-microbatch rate and the unlimited default.
- AC96.4 (a read): intake 465 (`docs/compatibility.md:144`, `:221`, `CHANGELOG.md:17`) and 469 ("larger bound", `docs/1_DATA_GENERATOR.md:120`, `CHANGELOG.md:37`) state the code's behaviour.
- AC96.5 (unit, `tests/test_docs.py`, existing): passes; `SKILL.md` and `llms.txt` name `max_memory`, `plan`, `benchmark` and no old name; `## [Unreleased]` lists FR89-FR95.

### FR97 — Closure

- AC97.1 (the reconcile): `release.py check` exits 0; the Origin entries exit delivered to 0.8.2; the memory pass covers `release.py drift`'s worklist.
- AC97.2 (the reconcile): ADR 0009, the budget default (D92.1-D92.4), is proposed by the engineer: the three legs of `specs/ADRs/AGENTS.md` §1 hold (frozen at 1.0; one decider for every sink; rulings 43 and 44 chose among options); it amends none (ADR 0004's guarantee is unchanged); acceptance is the operator's. The stream default and the renames fail the "architecturally significant" leg: no ADR.
- AC97.3 (the summary): quotes AC92.10, AC94.3, the merges' `verify:` runs, net lines per directory.

## Breaking and seeded-value changes (the user's terms)

- Large outputs are chunked by default (1 GB). Chunking starts (as-is §1.6; Parquet, CSV, JSON lines, SQLite, one `stream_dict` microbatch): `mixed10` 2.5M, 1.5M, 501k, 537k, 627k rows; one `zipf` column 35M, 21M, 7.1M, 7.6M, 8.9M; a two-uuid `compose` 3.7M, 2.2M, 736k, 788k, 920k.
- Above it: `zipf` and multi-part `compose` values may differ from `get_df`, and between formats and budgets; `.transformers()` gets one chunk; a type varying between chunks raises; Parquet holds one row group per chunk. `max_memory=None` restores today.
- `get_df` refuses above the budget, from about 3.8M rows (`mixed10`), 5.2M (`RandSpecs.customers()`), 53M (one `int64`); migration: `max_memory=None`, a larger budget, or `write.save()`.
- `integer` with `int_type` `int8`, `uint8`, `int16`, `uint16`: seeded values change once, at every size.
- `stream_dict()` no longer sleeps by default (was about 5 records/s); a rate applies per microbatch, `size` records then one pause; `size(1)` as before; a bound of 0 raises `RandEngineError`; migration: `stream_dict(1, 10)`.
- `from_schema`: an Arrow date gives `date` (was `date_text`); a timestamp, zoned or not, gives `timestamp[us, UTC]` (was `date_text` or refused); a decimal of scale 0-18 gives `decimal` (was refused), precision from the bounds.
- `trigger(frequency=)` is `trigger(interval=)`; `SparkGenerator(metadata=)` is `random_spec=`, and its attribute `.metadata` is `.random_spec`; `wrapped_df_generator` leaves the public API; `FileWriterError` is deleted (catch `RandEngineError`).
- Additive: `max_memory`, `plan()`, `rand-engine benchmark`.

## Asserts this candidate changes (ruling 47; approved with this SPEC)

| test | change | job |
|---|---|---|
| `tests/test_benchmarks.py` `TERMINAL_HEAD` (:389) | re-pinned to `c66ccc4` | 1 |
| `tests/test_benchmarks.py` `UNRECORDED` (:402) | emptied | 1 |
| `tests/test_benchmarks.py::test_no_base_tree_renders_every_row_absent` (:275) | the run exits non-zero (C3); render asserts stay | 1 |
| `tests/test_9_cli.py::test_generate_column_map_stem_refused_by_the_name_rule` (:510) | removed (ruling 42) | 1 |
| `tests/test_4_rand_specs_helpers.py::test_from_schema_maps_every_supported_arrow_type_and_generates_declared_outputs` (:85) | date and timestamp recipes and dtypes | 3 |
| `…::test_from_schema_refuses_unsupported_and_duplicate_fields_with_a_remedy` (:171) | its unsupported field is binary | 3 |
| `…::test_from_schema_requires_complete_overrides_for_every_unsupported_family` (:196) | params `decimal128(12, 2)`, `timestamp("us", tz="UTC")` removed | 3 |
| `tests/test_2_data_generator.py::test_from_dataset_is_a_classmethod_yielding_the_table_rows` (:890) | parameters gain `max_memory` | 4 |
| `tests/test_6_stream_objects.py::test_stream_dict_batches_keep_order_and_cadence` (:264) | 2 sleeps per 5 records, per-batch bounds | 5 |
| `tests/test_5_files_write_stream.py::test_trigger_frequency_is_annotated_float` (:175) | asserts `interval` | 7 |
| `tests/test_5_files_write_stream.py` :65, :107, :203, :217, :230, :315; `tests/integrations/test_eval_check.py` :150, :504; `evals/…/solve.py:11`; doctests `_writer_stream.py:23, :51, :95` | call `trigger(interval=…)`; asserts unchanged | 7 |
| `tests/test_8_consistency.py:242`; doctests `data_generator.py:236`, `:451` (C4) | call `_batch_def`, `trigger(interval=…)`; asserts unchanged | 4 |
| `tests/test_3_spark_generator.py:29` (`generator.metadata`); `evals/_check.py:112` (`gen.metadata`) | read `.random_spec` (ruling 52); assert unchanged | 7 |
| `tests/test_docs.py` `_EXCEPTIONS` (:686), `test_error_reference_resolves_the_caller_facing_family` (:789) | `FileWriterError` leaves | 7 |
| doctest `validators/exceptions.py:114-115` | leaves with the class | 7 |

## Replaces

- FR92: one frame per file or part without `maxRowsPerBatch`; `get_df` of any size. FR93: one sleep per record, 1-10 records/s by default. FR91: `from_schema`'s `date_text` recipes and refusals. FR90: the small-int dtype draw. FR89: a benchmark run green with zero compared rows; the duplicate CLI test; `_map_weights`' repeated dict test. FR95: the four old names.

## 5. Constraints and risks

- Only `NPCore.gen_ints` and `StreamHandler` of the v0.6.4 bodies change; any other change stops the job.
- No new gate or step (C3); no new runtime dependency; the CLI verb runs on Windows.
- A seeded literal of a small-int column outside the table above stops Job 2; the main thread asks.
- The factors come from one machine (C1); an estimate under the real peak is a documented ceiling.

## 6. Operator rulings (verbatim)

- **38** (2026-12-14, intake 423): "`RandSpecs.from_schema` (fora do rc-12): hoje uma coluna Arrow de data ou de timestamp sem fuso vira `date_text` (texto), e decimal128 ou timestamp com fuso são recusados. Com `date`, `timestamp` e `decimal` existindo, mapear para eles muda o tipo que `from_schema` devolve; depois da 1.0 isso seria quebra. Mapeio os tipos Arrow para os métodos nativos antes da 1.0, numa candidata seguinte?" → "Mapear antes da 1.0 (Recommended)".
- **42** (2026-12-24, intake 433): "Posso remover o teste test_generate_column_map_stem_refused_by_the_name_rule? Ele é um subconjunto do teste ao lado: mesmos três nomes e mesmos passos. Remover teste exige sua ordem." → "Remover (Recomendado)" (in the first job of rc-13).
- **43** (2026-12-24): "O estudo de chunks mostra que gerar em sequência com orçamento de 1 GB não perde velocidade (1,65 contra 1,59 linhas/µs) e corta o pico de 1,36 para 0,34 GB. Gravar em paralelo dá cerca de 2 vezes mais em 10 milhões de linhas, mas só 1,2 a 1,3 em 100 milhões (uma execução), e muda quais linhas caem em qual arquivo. O paralelo entra antes ou depois da 1.0?" → "Depois da 1.0 (Recomendado)" ("A 1.0 sai com o orçamento de memória em sequência. O paralelo vem na 1.1 como opção que o usuário liga, sem quebrar nada. É o caminho mais curto para fechar este ano.").
- **44**: "O que o limite de 1 GB deve contar?" → "Memória total do processo (Recomendado)" ("O tamanho do chunk é calculado para o pico medido do processo ficar abaixo do limite. É uma estimativa por formato, não uma trava do sistema.").
- **45**: "Bug encontrado: colunas integer com int_type int8, uint8, int16 ou uint16 geram valores diferentes para a mesma seed conforme o tamanho do lote (em int8, 892 de 1000 linhas mudaram com lotes de 100). A correção altera sua função original NPCore.gen_ints, e os valores com seed desses quatro tipos mudam uma vez. Aprova por nome a mudança em NPCore.gen_ints?" → "Aprovar (Recomendado)".
- **46**: "Com o limite padrão de 1 GB, arquivos grandes passam a ser gerados em pedaços. Três efeitos acima do limite: (a) valores de zipf e de compose com duas ou mais partes aleatórias podem diferir do que get_df daria com a mesma seed (zipf sozinho a partir de 35 milhões de linhas em Parquet; spec mista de 10 colunas, 2,5 milhões); (b) uma função em .transformers() recebe um pedaço por vez, não a tabela inteira; (c) coluna cujo tipo varia entre pedaços dá erro. Aceita?" → "Aceitar e documentar (Recomendado)" ("max_memory=None volta ao comportamento de hoje. Corrigir zipf e compose exige redesenhar os dois e não cabe neste ano.").
- **47**: "A 1.0 congela a API. Quatro acertos de nomes só podem ser feitos agora: trigger(frequency=) vira trigger(interval=); SparkGenerator(metadata=) vira SparkGenerator(random_spec=); wrapped_df_generator deixa de ser público; a classe FileWriterError, sem uso, é apagada. Aprova os quatro, junto com o ajuste ou a remoção dos testes que fixam os nomes antigos e os tipos antigos de from_schema?" → "Os quatro (Recomendado)" ("Quebra quem usa os nomes antigos, uma vez só, com guia de migração. A lista de testes afetados vai na SPEC para sua aprovação.").
- **48**: "O backlog pede que plan() informe linhas por chunk, pico de memória e velocidade estimada. Posso deixar a velocidade fora do plan()?" → "Deixar fora (Recomendado)".
- C1 (the as-is design; measured constants in one place), C2 (FR numbering by job), C3 (both bugs fixed here; no new gate or step): grill record, "Main-thread rulings".

Approval call, 2026-12-25, four answers (verbatim; grill record, "Approval call"), approved at wt-rc HEAD `37c9985`:

- **49** (SPEC, PLAN, asserts table): "Aprova a SPEC e o plano da rc-13? São 8 jobs em 3 ondas: (1) registro do benchmark e bug da comparação de velocidade, (2) bug dos inteiros pequenos, (3) from_schema com tipos nativos, (4) limite de 1 GB com geração em pedaços e plan(), (5) taxa por micro-lote, (6) comando benchmark, (7) nomes, (8) documentação. Com o limite padrão, get_df recusa a partir de cerca de 3,8 milhões de linhas numa spec mista de 10 colunas, com a correção indicada na mensagem. A SPEC lista 14 itens de testes que mudam: um teste é removido (o duplicado que você já autorizou), um exemplo e um caso saem junto com FileWriterError, dois casos de from_schema saem porque decimal e timestamp com fuso deixam de ser recusados, e os demais trocam nomes ou valores esperados." → "Aprovar SPEC, plano e testes (Recomendado)".
- **50** (constitution invariant 12, `StreamHandler` by name): "Aprova por nome a mudança na sua classe original StreamHandler? Ela passa a sortear uma taxa e fazer uma pausa por micro-lote, em vez de uma por registro. stream_dict() sem parâmetros deixa de limitar: hoje entrega cerca de 5 registros por segundo. Quem quer o ritmo antigo usa stream_dict(1, 10)." → "Aprovar (Recomendado)".
- **51** (the speed comparison): "A comparação de velocidade no GitHub passou verde sem comparar nenhuma linha com a 0.8.1. Aprova que ela passe a falhar quando nada for comparado? O limite de 1,3x fica igual e não há etapa nova." → "Aprovar (Recomendado)".
- **52**: "SparkGenerator(metadata=) vira random_spec=. O atributo do objeto (gerador.metadata) também muda para random_spec?" → "Mudar também (Recomendado)".
- C4 (main thread): the engineer's five SPEC corrections stand (AC92.3, AC92.4, AC90.1, AC95.4, the `data_generator.py:451` doctest row), and the `get_df` refusal's advice is part of the message text itself (D92.8, AC92.5).

## 7. Open questions

- None. The instance attribute `SparkGenerator.metadata` is settled by ruling 52 (D95.2).
