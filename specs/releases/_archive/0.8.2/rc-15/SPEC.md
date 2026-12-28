# SPEC — Release: 0.8.2, candidate 15 (every rubric dimension to 9, before the freeze)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-27
**Origin:** backlog:quality-rubric-nine; bugs:call-arguments-raise-raw-errors,transformers-iterator-applies-once,stream-dict-size-zero-never-returns,stream-dict-without-columns-never-returns,stream-dict-list-with-null-yields-arrays,csv-dict-pool-raises-raw-arrow-error,refusal-texts-mislead,schema-accepts-refused-values

- **Rule of the operator** (2026-10-31, "Rubrica medida + 2 juízes (Recomendado)"): 1.0 freezes only with each of the 15 dimensions at 9 or more. Round 1 on `65b88fc` gave 6 to 8.5, none at 9.
- **Function approved by name** (constitution, invariant 12): `NPCore.gen_booleans` (ruling 66). No other protected body changes: not `NPCore.gen_distincts`, not `StreamHandler`, no `gen_*` of `_py_core.py` or `_spark_core.py`.
- **The eight bugs** were found by the two judges and the as-is, and registered before this SPEC (`234bac5` to `80dee62`), under the operator's standing confirmation.
- **Sources**, in `.dadaia/reports/rand-engine/`: as-is `2026-12-27-rc15-asis.md` ("item n"), grill `2026-12-27-main-thread-grill-rc15.md` (rulings 64-73, E1-E36), rubric `2026-12-27-rubric-nine.md`, round 1 `2026-12-27-rubric-round1.md`, intake 305, 339, 505, 507, 519, 520, 525, 528-531.
- Nothing is published before 1.0.0. The version stays `0.8.2`; the CHANGELOG lines go under `## [Unreleased]`.

## Bug window review

rc-14's ten fixes. All are resolved in the ledger.

| bugs | fix | pattern hit | verdict |
|---|---|---|---|
| `stream-dict-numpy-float-rate-raises-typeerror`, `plan-format-list-raises-raw-typeerror`, `wrong-type-format-compression-table-raises-raw-typeerror` | `a5b6083`, `c5977b7`, `01eb40d` | the same shape, each fixed at the one argument reported | REBUILD: no owner judges call arguments. FR107 is that rebuild, under `call-arguments-raise-raw-errors` |
| `parquet-compression-outside-the-page-raises-raw-error` | `53705d3` | none; one table replaced several checks | KEEP; FR107 extends that table to every option |
| `dataset-get-df-refusal-advises-size`, `write-stream-timeout-follows-wall-clock`, `stream-parquet-bz2-deletes-parts-then-raises`, `eval-recorder-crashes-on-pypi-release`, `agent-context-nav-link-404` | `d44796f`, `301bd30`, `4253d01`, `d422346`, `db7d697` | none | KEEP |
| `stream-tests-count-one-pass-from-a-zero-timeout` | `814d3cd` | a test the fix changed: inputs only (D15) | KEEP |

Still open: `setuptools-ghsa-xmj3-open-on-master`, until the 1.0.0 promote.

## 1. Problem

- A wrong call argument reaches NumPy, Python or Arrow, and the user reads their error. The ledger holds this shape five times, each fixed for one argument.
- Some mistakes pass in silence, and two streams never return.
- A few refusals name the wrong thing to change.
- A memory budget near 150 MB or below writes 1,000 rows at a time: 7.60 s for 3M Parquet rows, against 1.41 s at 200 MB (as-is §4).
- No page says what 1.0 promises to keep.

## 2. Goals and order

- Each item the two judges named is closed, ruled out by name, or listed in section 7 as what may still cost a point.
- No new gate, no new line in `verify:`, no new dependency, no new seeded value.
- Order of value: FR107 and FR108, FR109, FR110, FR112 and FR113, then the rest. If time is short, FR111 and D108.4 leave first, by the operator's word.
- Four jobs that write at the same time; Job 4 merges last, since its pages state what the others do. The PLAN gives `docs/reference.md` to Job 1, or that job's merge is red.

## 3. Out of scope

| left out | reason |
|---|---|
| gamma, beta, binomial and bounded normal (ruling 64) | nobody asked; adding them after 1.0 breaks nothing |
| ordered event times, numeric correlation, composite keys, unique N:N pairs | ruled after 1.0 (2026-10-31) |
| integers and floats in one `choice` pool; lists or tuples as pool values | accepting them later breaks nothing (E1, E2) |
| a cheaper hash for `fk` | it would change every seeded `fk` |
| any change to `StreamHandler` | protected, and not needed (E5) |
| measuring the public benchmark page | once, on the 1.0 candidate (E9) |
| the `Production/Stable` classifier | goes with the 1.0 version (E10) |
| `stream_dict(np.float32(0.1), 0.1)` refused as min above max | the arithmetic is right (505) |
| the skill inside the wheel | `llms.txt` already ships there |
| items 18, 32, 33, 39 and 40 (tutorials) | checked: fixed already, or not defects |

## 4. Requirements

### FR107 — A wrong call argument always gives the library's own error (Job 1)

Outcome: whatever a user passes to a public call, a wrong value raises `RandEngineError` with a `fix`. Bugs `call-arguments-raise-raw-errors` and `csv-dict-pool-raises-raw-arrow-error`.

- D107.1 (E4), one owner: `rand_engine/validators/arguments.py` judges `seed`, `path`, `transformers`, `size`, the `trigger` interval and the stream rates. The two generators, `from_dataset` and both writers call it. The checks it replaces are deleted. `max_memory` keeps its own judge, `parse_max_memory`.
- D107.2 (E4), one table: `file_handler._documented` holds, for each option of each format, the values it accepts. It covers `timeout`, `force_ascii`, `numFiles`, `maxRowsPerBatch`, `sep`, `index`, `orient`, `compression` and SQLite's `table`. The five places that judge options today leave.
- D107.3: there is no `try/except` around an entry point. It would hide defects of the library.
- D107.4 (ruling 65): `seed` is `None` or a whole number from 0; NumPy integers count. A list, tuple, bool, float, text or negative number is refused.
- D107.5 (ruling 65): `transformers` takes a list or tuple of functions.
- D107.6: a path is a non-empty text or `pathlib.Path` with no NUL character. In 0.8.1 an empty path sent `writeStream.start("")` to the root folder `/`, where it tried to delete the entries; today it fails with a raw error. A folder the system refuses to create gives `RandEngineError` too.
- D107.7: a rate too large for a float is refused like any other wrong rate.
- D107.8 (E2): a column of dicts still works in `get_df`, JSON and Parquet. CSV and SQLite refuse it with a `fix`.
- D107.9 (ruling 65): `from rand_engine import RandEngineError` works. Invariant 1 of the constitution holds the name (ruling 68).
- AC107.1 (unit, new, `tests/integrations/test_public_api.py`): one parametrized test passes wrong values to every public entry point of `DataGenerator`, `SparkGenerator` and both writers: at least `None`, a bool, a negative number, a float, a text, bytes, a list and an object, where each is wrong. Each raises `RandEngineError` with a `fix`, and nothing is written.
- AC107.2 (command): with the new judges removed, the test of AC107.1 is red for each argument D107.1 names.
- AC107.3 (unit): seeds `0`, `np.int64(3)` and `None` build; seed `3` and `np.int64(3)` give equal frames.
- AC107.4 (unit, `tests/test_5_files_write_batch.py`): a pool of dicts saved as CSV and as SQLite raises `RandEngineError` with a `fix`; as Parquet and JSON it reads back equal.
- AC107.5 (command): `git grep -n "_positive_integer" -- rand_engine` prints nothing.

### FR108 — No call is ignored in silence, and no stream hangs (Job 1)

- D108.1 `transformers-iterator-applies-once`: a generator given to `transformers()` runs for the first batch only, then is skipped. D107.5 refuses it.
- D108.2 `stream-dict-size-zero-never-returns` (ruling 68): `stream_dict` refuses a size of 0. Today the first `next()` never returns.
- D108.3 `stream-dict-without-columns-never-returns` (520): on pandas 2.2.0, a transformer that drops every column makes the stream hang. Each record then holds `timestamp_created` alone, as on newer pandas.
- D108.4 `stream-dict-list-with-null-yields-arrays` (519, E5): a list column with a null gives Python lists and `None`, never NumPy arrays. `stream_dict` converts it before it calls `StreamHandler`.
- AC108.1 (unit, `tests/test_2_data_generator.py`): a generator, a set, a single function and `["x"]` are refused; two `get_df` calls with a list apply it twice.
- AC108.2 (unit, `tests/test_6_stream_objects.py`): size 0 raises on the first `next()`; `size(0).get_df()` still gives an empty frame.
- AC108.3 (unit, same file; it is red on the CI leg pinned to pandas 2.2.0 before the fix): three records come back from a stream whose transformer drops every column.
- AC108.4 (unit, same file): D108.4 with 5 and with 500 rows.

### FR109 — A refusal says what to change (Job 2)

Bugs `refusal-texts-mislead` and `schema-accepts-refused-values`.

- D109.1 (ruling 65): `anomaly_values` without `anomaly_rate` is refused with `missing_param` at `anomaly_rate`, the mirror of today's rule. `anomaly_rate: 0` stays legal. Today the values are ignored.
- D109.2 (E1): a `choice` pool of integers and floats keeps its refusal, and the fix becomes "write every value as a float".
- D109.3 (E2): a list or tuple as a pool value is refused on both engines at `values`, with a fix. Today NumPy's own text reaches the user.
- D109.4: a date that does not parse names `date_format` once; the fix is to write the date in that format or set `date_format`.
- D109.5: "give min an int"; a budget under 1 MB prints in KB (Job 1's file); an empty spec prints `empty_spec: no columns`.
- D109.6: the JSON Schema refuses what one value alone can show: an empty `values`, `weights`, `map` or `parts`, a `pk` `step` of 0, a list or dict as `constant.value`, and D109.1. The errors page lists what is left to the library.
- D109.7: the `end` of `date`, `date_text`, `timestamp` and `epoch_seconds` is not included. The generated method pages say so.
- D109.8: `methods.md` shows Python values: `True` and `None`, not `true` and `null`.
- AC109.1 (unit, `tests/test_1_spec_validator.py`, corpus rows): D109.1 to D109.5, each with its code, path and fix.
- AC109.2 (unit, `tests/test_docs.py`, existing corpus tests): each value of D109.6 is refused by the schema, and every accepted spec still passes it.
- AC109.3 (unit): from `2024-01-01` to `2024-01-02`, 1,000 draws of `date` give one day.
- AC109.4 (command): `scripts/catalog_artifacts.py --check` exits 0.

### FR110 — Booleans and small budgets are quick (Job 3)

- D110.1 (ruling 66): `NPCore.gen_booleans` becomes `rng.random(size) < true_prob`. Same values for the same seed; 0.039 s against 0.129 s for 10M rows (as-is §6).
- D110.2 (ruling 66, E6): the smallest chunk goes from 1,000 to 10,000 rows. With a 100 MB budget, 3M Parquet rows take 2.28 s instead of 7.60 s, with a lower peak (as-is §4). Small budgets were never a hard limit, and the pages say so.
- AC110.1 (unit, `tests/test_0_np_core.py`): the present seeded boolean values do not move, at rates 0, 0.3, 0.5 and 1.
- AC110.2 (unit, `tests/test_5_memory_budget.py`): with a 100 MB budget, Parquet read back equals `max_memory=None` in values and types; CSV and JSON are equal byte for byte.
- AC110.3 (command, quoted in the hand-back): the two timings again on the job's head, median of three, with the machine's load.

### FR111 — Less code (Jobs 1 and 3)

- D111.1: `poisson_lam_supported` and the `__main__` timing blocks of `_np_core.py` and `_py_core.py` are deleted. None is a protected body.
- D111.2 (E8): the three file writers share one open and close. It lands only if the diff of `file_handler.py` for this change is negative.
- AC111.1 (command): `git grep -nE "poisson_lam_supported|__main__" -- rand_engine/core` prints nothing.
- AC111.2 (command): net lines per directory, quoted at closure.

### FR112 — One page says what 1.0 keeps (Job 4)

- D112.1 (E3): `docs/stability.md`, about 40 lines. It lists the public names; the spec grammar and its schema; the command line; the error codes and `.errors`; the seed rule and its limits. It says what is not promised: the text of an error message, names that start with an underscore, and equal values between NumPy versions. It says how a name is retired.
- D112.2: it is written in the present tense and joins the Reference menu and `llms.txt`.
- D112.3 (528): the migration page says that setting an old writer attribute, such as `writer.write_format = …`, has no effect; call `format()`. It says a stream overwrite keeps the old files until the first new one is written.
- AC112.1 (unit, `tests/test_docs.py`): the page names exactly the names of `rand_engine.__all__` and every error code of the catalog.
- AC112.2 (a read by the reviewer): each promise is checked against the code.

### FR113 — Pages a new reader can follow (Job 4)

- D113.1: the README and the constitution state one purpose. The README gains a "Not for" sentence: real data, linked numbers and database lookups.
- D113.2: a page whose examples build on each other says so at its top: run them in order. 30 of 78 blocks fail when copied alone (item 28).
- D113.3: the streaming guide says why a high rate needs a larger `size`: each microbatch has a fixed cost. No figure.
- D113.4: the Spark guide says which time belongs to which tool.
- D113.5: `why.md` names only the DuckDB results that are far apart and says Parquet is close.
- D113.6: the home page has a real title, not "Home". The source package (sdist) holds the tests.
- D113.7: the guides say that an error inside the user's own callable spec or size reaches the user as it is.
- AC113.1 (unit, `tests/test_docs.py`): each page with a block that needs an earlier one holds the sentence of D113.2.
- AC113.2 (command, quoted): the strict site build exits 0; the home page's `<title>` does not start with "Home"; the built sdist lists `tests/`, and the wheel does not.
- AC113.3 (a read): D113.1 and D113.3 to D113.5.

### FR114 — Agents find it and use it (Job 4)

- D114.1 (339): `llms.txt` names `RandSpecs.customers()` and `RandSpecs.orders()`.
- D114.2 (305): the eval check treats the 13 old method names and `kwargs` as old. It does so only when the installed release has renamed them (E11); on 0.8.1 those names are correct.
- D114.3 (E7): one discovery round runs by hand on the candidate's wheel. It gates nothing. The summary records passes, tokens and cost.
- AC114.1 (unit, `tests/integrations/test_eval_check.py`): the 14 names are caught with the current package and not with 0.8.1's.
- AC114.2 (unit, `tests/test_docs.py`): `llms.txt` holds both template names.

### FR115 — The benchmark is ready for 1.0 (Job 3; E9)

- D115.1 (525): the grid measures records at 100M rows (E9) for rand-engine, DuckDB and NumPy, one run each. By the page's own figures that adds about 9 minutes to a run that used 11 of its 90.
- D115.2 (525): a lead of about 5 % from a single run is written as close. The page says the internal record compares only the methods the previous release can run.
- D115.3 (E9): a small mode, for a stranger to repeat the run in minutes.
- D115.4: the committed page is rendered again from the same JSON; no figure changes. Its false reason for the three missing cells stays until the 1.0 measurement.
- AC115.1 (unit, `tests/test_endtoend.py`): the grid, the two sentences, and the small mode with rand-engine and NumPy.
- AC115.2 (existing): the committed JSON renders the committed page byte for byte.

### FR116 — Closure

- AC116.1: `release.py check` exits 0; the Origin bugs are resolved; the memory pass covers `release.py drift`.
- AC116.2: fell by ruling 72; the 1.0 no longer waits for the score. Two judges scored the candidate a second time, before Jobs 9 to 11, and not every dimension reached 9; there is no third scoring. `quality-rubric-nine` leaves the backlog as rejected.
- AC116.3 (a read): the CHANGELOG and the migration page hold every line of section 5.

## 5. Breaking changes against 0.8.1

The 0.8.1 behaviour of the first three rows, and of `force_ascii="no"`, was run on the released package. The size 0 row is the as-is's run (item 15).

| change | CHANGELOG line | migration |
|---|---|---|
| seed (ruling 65) | **Breaking:** `seed` takes `None` or a whole number from 0; a list, tuple or bool is refused. | Pass one whole number. Write `1` for `True`. |
| `anomaly_values` alone (ruling 65) | **Breaking:** `anomaly_values` without `anomaly_rate` is refused; it was ignored. | Add `anomaly_rate`, or remove `anomaly_values`. |
| `transformers` (ruling 65) | **Breaking:** `transformers()` takes a list or tuple of functions. | Wrap a generator or set in `list(...)`. |
| option values (ruling 68) | **Breaking:** a writer option of the wrong type, such as `force_ascii="no"`, is refused. | Pass `True` or `False`; `timeout` and `trigger` take a number of seconds, 0 or more. |
| error class | **Breaking:** a wrong call argument raises `RandEngineError`, not `TypeError`, `ValueError`, or an `OSError` such as `FileNotFoundError` or `PermissionError`. | Catch `rand_engine.RandEngineError`. |
| `stream_dict` with size 0 (ruling 68) | **Breaking:** `stream_dict` refuses a size of 0, which never returned. | Use a size of at least 1. |
| `timeout` | **Breaking:** a `Decimal` or negative `timeout` is refused. | Pass an `int` or a `float`, 0 or more. |
| `sep=None` | **Breaking:** `sep=None` is refused. | Leave `sep` out to write commas. |
| long `trigger` | **Breaking:** `trigger` refuses a pause longer than the platform can sleep. | Pass a shorter pause. |
| counts | **Breaking:** `numFiles` and `maxRowsPerBatch` must be below 2**63. | Pass a smaller number. |
| `faker_pool` | **Breaking:** `RandSpecs.faker_pool` refuses a `seed` that is not `None` or a whole number from 0, and a `locale` that is not `None`, a locale name, or a list, tuple or dict of names. | Pass a whole number, and a locale such as `"en_US"`. |
| empty path | **Breaking:** an empty path is refused; `save("")` wrote the file `./.csv`, and `start("")` resolved to the filesystem root. | Pass the file or folder name. |
| path without a file name | **Breaking:** a `save` of one file needs a file name; `save(".")` and `save("out/")` wrote hidden files. | End the path with a file name. |
| names alike as text | **Breaking:** every file writer refuses two columns whose names read the same as text, such as `1` and `"1"`. | Rename one of them. `get_df` still keeps both. |

Not breaking, one line each: `RandEngineError` in the package (Added); quicker booleans (Changed); lists in stream records and the stream with no columns (Fixed). `max_memory` and the JSON Schema are not in 0.8.1. Also under Fixed: a `save` of 0 rows to CSV, JSON or Parquet takes a column named by an integer; a path through a link and `..` works; a Parquet `append` under `~` reads the file it replaces; `append` onto a damaged file, and a value a writer cannot write, raise `RandEngineError`.

## 6. Existing asserts that move

Found by running the suite on a scratch copy with the changes of FR107 to FR110 in it. D107.6's folder errors, D108.4, FR111 and the page work were not in that copy.

| # | test | change | reason | job |
|---|---|---|---|---|
| 1 | `tests/integrations/test_public_api.py`: `test_datagenerator_in_all`, `test_public_export_surface_is_exactly_five_names`, `test_ordinary_import_neither_requires_nor_imports_faker`, `test_from_dataset_is_a_classmethod_on_both_generators_and_adds_no_export` | five public names become six | D107.9 (ruling 65) | 1 |
| 2 | `tests/test_2_data_generator.py::test_create_df_simple_with_seed` (3 cases) | the input `seed=True` becomes `seed=1`; asserts unchanged | D107.4 (ruling 65) | 1 |
| 3 | `tests/fixtures/f1_corpus_right.py`, row `anomaly_values_alone`, read by three tests | moves to the wrong specs: `missing_param` at `anomaly_rate` | D109.1 (ruling 65) | 2 |
| 4 | `tests/fixtures/f1_corpus_wrong.py`, row `fx_wrong_param_type` | "give min a int" becomes "give min an int" | D109.5 | 2 |
| 5 | `tests/test_1_spec_validator.py::test_a_tuple_pool_is_refused_on_spark_by_the_engine_and_on_numpy_by_the_net` | NumPy refuses at validation too, with the same code and path as Spark | D109.3 | 2 |
| 6 | `tests/test_2_data_generator.py::test_cannot_generate_from_a_first_level_draw_nobody_named_has_no_fix` | another input, since a tuple now has a fix; asserts unchanged. If no such input exists, the job stops and asks | D109.3 | 2 |
| 7 | `tests/test_5_memory_budget.py::test_chunk_rows_bounds` (2 rows) | 1,000 becomes 10,000 | D110.2 (ruling 66) | 3 |
| 8 | `…::test_plan_takes_every_format_and_its_own_budget` (json, sqlite) | (8,000, 25) and (8,696, 23) become (10,000, 20) | D110.2 (ruling 66) | 3 |
| 9 | `…::test_save_above_the_budget_generates_in_chunks` (json), `…::test_sqlite_above_the_budget_writes_its_chunks` | 25 chunks of 8,000, and 23 of about 8,696, become 20 of 10,000 | D110.2 (ruling 66) | 3 |
| 10 | `tests/test_endtoend.py`: `PLANNED`, and one row of `test_a_gap_reason_says_what_is_true_of_that_tool_and_output` | three cells join the grid; the row with the false reason leaves | D115.1 | 3 |
| 11 | `tests/test_docs.py::test_every_nav_page_but_home_has_its_own_search_description` | 21 pages become 22, 22 descriptions become 23 | D112.1 | 4 |
| 12 | `tests/test_docs.py::test_reference_navigation_exposes_the_main_writer_and_error_destinations` | the Reference menu gains a fifth entry, `Stability` | D112.2 (ruling 70) | 4 |

Rows 1 to 11 are approved by ruling 69, the row that leaves in 10 included, and row 12 by ruling 70. Any other assert that must move stops its job.

## Replaces

- FR107: the checks of `seed`, `size`, rates and options now spread over seven files. FR108: none, it corrects. FR109: the refusal by NumPy's own text. FR110: the 1,000-row floor. FR111: the dead code. FR112 to FR114: none. FR115: the gap reasons of the records cells.

## 7. What each part lifts, and what may stay under 9

| dimension | round 1 | lifted by | may still cost a point |
|---|---|---|---|
| 1 Purpose | 8, 7 | FR113 | nothing known |
| 2 Coverage | 7, 6.5 | no FR; the four distributions are ruled out by name (ruling 64) | nothing known: they leave the count |
| 3 API stability | 7, 7 | FR107, FR112 | nothing known |
| 4 Core speed | 6, 7.5 | FR110 | **may stay under 9**: `fk` is about 8 times raw NumPy, since each key is computed on its own; `pk` about 2 times |
| 5 Files, streams | 6, 7 | FR108, FR110, FR113 | below about 1,000 rows a microbatch, the rate stops near 90,000 records per second |
| 6 Proof of speed | 6.5, 8 | FR113, FR115 | the record compares 2 of 54 rows until a release with the new grammar is its base |
| 7 Ergonomics | 6.5, 6.5 | FR109 | mypy's message for a wrong spec is unclear, with no cheap fix |
| 8 Validation | 7, 8.5 | FR107, FR108, FR109 | nothing known |
| 9 Messages | 7, 6.5 | FR107, FR109 | nothing known |
| 10 Docs | 8, 7 | FR109, FR112, FR113 | nothing known |
| 11 Discovery | 8, 7.5 | FR113 | the Beta label until 1.0 |
| 12 Agents | 7, 7.5 | FR114 | the result of the discovery round |
| 13 Distribution | 7, 8 | FR108, FR113 | nothing known |
| 14 Architecture | 6.5, 7 | FR107, FR111 | the protected files keep their shape |
| 15 Quality | 6.5, 6.5 | FR107 (the class ends by one test) | **may stay under 9**: the score reads the ledger's past, and this candidate adds eight records |

- **The benchmark page.** The published page is measured again and replaced on the 1.0 candidate (E9). Until then it shows one false reason for three missing cells. So round 2 judges the harness of FR115, not the old page (ruling 67).
- **Discounts** (ruling 67). A point with a written cause outside the reach of the work does not count: the PyPI page before publication, or an `fk` slower than raw NumPy because its keys do not depend on the batch size. The operator sees the whole list before the freeze.
- This candidate removes the causes we can remove. It does not guarantee a 9: the judges give the score.

## 7a. What did not hold as written

- **The jobs.** Four were planned and eleven ran. Jobs 5 to 8 took the findings of the reviews and of CI, Jobs 9 and 10 those of the second scoring, and Job 11 the public types (ruling 71) and the last page lines. Ruling 72 approved them and closed the list. They serve FR107, FR109, FR112, FR113 and FR114, so no FR was added.
- **The rule of the 9**, at the top of this SPEC: it ended with ruling 72.
- **D107.6:** any `os.PathLike` of text is a path, not only `pathlib.Path` (E18).
- **D109.3:** the refusal of a list or tuple covers `choice`, `weighted_choice` and those inside `compose`; the three map methods still take them, as in 0.8.1 (E16).
- **D109.6:** the schema accepts an empty `parts`, as the library does (E15). It also refuses a `choice` pool of mixed types and a permuted `pk` without `domain`.
- **D110.2:** the smallest chunk is 10,000 rows only while such a chunk is estimated at 20 MB or less; wider rows get fewer, never under 1,000 (E13).
- **D112.1:** the page also promises the names of `rand_engine.randspec_types` (ruling 71).
- **D114.3:** no discovery round ran on the candidate, since that round meets only what is published (E24).
- **E19:** a wrong count of `cols` is refused for every pool, as decided, but the CHANGELOG line that E19 asked for falls (E36). 0.8.1 already refused every wrong count and lost no level; the gap was born in rc-10 and never published, so a "Fixed" line would be false.

## 8. Operator rulings (verbatim)

Operator, 2026-12-27:

- **64**: "Os dois avaliadores deram notas de 6 a 8,5 ao rand-engine, e a sua regra pede 9 em tudo para congelar a 1.0. Um dos pontos é a cobertura: faltam as distribuições gama, beta e binomial, e a normal com mínimo e máximo. Entram antes da 1.0?" → "Depois da 1.0 (Recomendado)".
- **65**: "Antes de congelar a API, quero deixá-la mais rígida: seed só aceita None ou inteiro não negativo; transformers só aceita lista ou tupla de funções; anomaly_values sem anomaly_rate passa a dar erro em vez de ser ignorado; e RandEngineError pode ser importado direto de rand_engine. Aprova?" → "Aprovo tudo (Recomendado)".
- **66**: "Preciso da sua aprovação pelo nome para duas mudanças: (1) na sua função gen_booleans, usar rng.random(size) < true_prob, que deu os mesmos valores em 311 probabilidades testadas e é 3,3 vezes mais rápido; (2) em test_5_memory_budget.py, trocar dois valores esperados de 1.000 para 10.000 linhas, porque o menor pedaço gravado passa a ter esse tamanho. Aprova?" → "Aprovo as duas (Recomendado)".
- **67**: "Alguns pontos não dá para ganhar antes da 1.0, por mais que se trabalhe. Exemplos: a página do PyPI só muda ao publicar, e fk é mais lenta que NumPy puro porque garante as mesmas chaves em qualquer tamanho de lote. Como aplico a regra do 9 nesses casos?" → "Descontar com causa escrita (Recomendado)".
- **68** (this SPEC): "O escopo da rc-15 está escrito com as suas quatro respostas. Ela faz todo valor errado (seed, caminho, opção, taxa) dar um erro claro da rand-engine; tira as falhas silenciosas e dois streams que travam para sempre; acelera booleanos e gravação com pouca memória; cria uma página com o que a 1.0 promete manter; e melhora README, site e textos para agentes. Além do que você já aprovou, opção de gravação com tipo errado e stream de tamanho zero também passam a dar erro. RandEngineError entra na lista de nomes públicos da constituição. Aprova?" → "Aprovo o escopo (Recomendado)".
- **69** (section 6): "A rc-15 muda 11 grupos de testes existentes. Oito trocam o valor esperado ou a entrada: 5 nomes públicos viram 6; seed=True vira seed=1; anomaly_values sozinho e listas em choice viram recusa; um 'a int' vira 'an int'; o site ganha uma página. Isso inclui mais quatro casos do pedaço mínimo de 10.000 linhas: você aprovou dois, mas o ensaio mostrou que são seis. No benchmark, três medições entram e sai um caso que conferia um motivo falso na página. Aprova a lista?" → "Aprovo a lista (Recomendado)".
- **70** (section 6, row 12), on the fifth entry of the Reference menu → "Aprovo o quinto item (Recomendado)".
- **71**, on publishing one type per method (`IntegerSpec` and the others) → "Publicar na 1.0 (Recomendado)".
- **72**: "Posso retirar a exigência de nota 9 e terminar a 1.0.0 só com essa lista fechada, deixando para a 1.0.1 todo achado que não perca dados, trave ou gere resultado errado?" → "então, congele o escopo e siga até o final".
- **73**, on replacing the made-up addresses of a page's example in the commits not yet pushed → "Autorizo a troca (Recomendado)".

Main thread, delegated: E1 (D109.2), E2 (D107.8, D109.3), E3 (D112.1), E4 (D107.1 to D107.3), E5 (D108.4), E6 (D110.2), E7 (D114.3), E8 (the four jobs, D111.2), E9 (FR115), E10 (section 3), E11 (D114.2), E12 (the PLAN stands approved while it is these four parallel jobs).
