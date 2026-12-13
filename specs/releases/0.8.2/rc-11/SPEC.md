# SPEC — Release: 0.8.2, candidate 11 (dataset spec with fk references, the generate CLI, the record pass)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-08
**Origin:** backlog:dataset-spec-fk-references,randspec-json-schema-generate-cli

- Sources: the grill record `.dadaia/reports/rand-engine/2026-12-08T215708Z-main-thread-grill-rc11-dataset-generate.md` (operator rulings, positions P1-P9, main-thread rulings A1-A11 and A12-A18; where a position and a ruling disagree, the ruling holds); the as-is review `.dadaia/reports/rand-engine/2026-12-08-dd-sw-engineer-sr-rc11-asis.md` (read at `193b515`, this tree's HEAD; "as-is §n" below); the researchers' findings `.dadaia/reports/rand-engine/2026-12-08-dd-researcher-rc11-pre-grill-findings.md`; intake records of `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md` ("intake n").
- `randspec-json-schema-generate-cli` enters for its `generate` CLI half (its schema half shipped in rc-10, FR66); both picked entries exit at this candidate's closure.
- rc-11 owns FR69–FR77.

### Vehicle

- Operator, 2026-12-08: nothing is published or tagged before 1.0.0. This is candidate rc-11 of the live release 0.8.2 on `feature/0.8.2`; `pyproject.toml` stays `0.8.2`; CHANGELOG entries go under `## [Unreleased]`; user-facing text names 1.0 as the version that carries the break.

## Bug window review

Prior candidate: rc-10, whose review judged five fixes KEEP. rc-10's window, `git log d52b6e5..193b515 -- specs/bugs` (rc-10's first SPEC commit to its last commit), prints nothing: no bug was registered, updated or resolved during rc-10, and no `fix(bugs)` or `refactor(bugs)` commit lies in that range. Open: `setuptools-ghsa-xmj3-open-on-master` (CRITICAL, default branch only; it closes at the 1.0.0 promote, rc-10 PLAN R4).

After rc-10's merge the work branch moved to `45f0b09`, this tree's base. The window since rc-10's last commit, `git log --oneline 193b515..HEAD -- specs/bugs`, prints four commits: `41163ac` and `8de9173` (report), `3629bd1` and `45f0b09` (resolve). Two bugs, both HIGH, both caused by rc-10 tasks, each fixed by a REBUILD after its own `test(` commit:

| bug | RED test | fix | pattern hit | verdict | why | rc-11 tasks on the same files |
|---|---|---|---|---|---|---|
| `constant-text-declared-large-string-on-pandas-3` (caused by J5.T6) | `23207e3`, +1 assert in `tests/test_1_catalog.py` `test_out_follows_the_flat_column`: `out({"method": "constant", "value": "x"}) == (pa.string(),)` | `fef34b4` REBUILD `_constant_out`, `rand_engine/validators/catalog.py` +1/−1 | a new branch | KEEP | the branch is `gen_constant`'s own rule (`rand_engine/core/_np_core.py:215`, `isinstance(value, str)`), so the declared type is the emitted one; the single pandas inference it replaces is what declared `large_string` on pandas 3; no assert changed, no test value special-cased | `catalog.py`: J2.T5, J3.T1, J3.T4, J3.T6; the test file: J3.T2. Each keeps the `isinstance(value, str)` branch of `_constant_out` and the added assert |
| `docs-description-colon-breaks-site-build` (caused by J5.T15, J7.T2) | `d2daea6`, `tests/test_docs.py` `test_every_nav_page_but_home_has_its_own_search_description` +3/−1: an unquoted description holding `: ` or ` #` is refused; no assert loosened | `cdd255e` REBUILD the `description:` line of `docs/4_CONSTRAINTS.md`, `docs/errors.md`, `docs/1_DATA_GENERATOR.md`, 3 lines reworded without a colon | none | KEEP | text only, no code path; the test now reads the rule the strict site build enforces | `docs/4_CONSTRAINTS.md`: J3.T16; `docs/errors.md`: J6.T1; `docs/1_DATA_GENERATOR.md`: J3.T14, J6.T2; `tests/test_docs.py`: J2.T1, J2.T2, J2.T3, J3.T13, J5.T1, J6.T2, J6.T3. Each keeps a description with no unquoted `: ` or ` #` and the added assert |

Fixes on units this candidate touches (the ledger slice, read per the standing order), each judged against the overfitting patterns:

| bug | fix | pattern hit | verdict | why |
|---|---|---|---|---|
| `fk-parent-args-validates` (archived) | `7c3566b`, task commit `fix(J9.T9)`, +41 in `common_validator.py` | a new branch | KEEP | its unit was deleted in rc-10; its surface, the nested fk `parent`, leaves with FR70; its regression row `lg_fk_parent_args` leaves under the removal map, its rule kept by `lg_args_key` |
| `validator-non-string-kwarg-raises-typeerror` (archived) | `f6672ff` REBUILD, +2/−2 | none | KEEP | units deleted in rc-10; the rule lives in the engine's `str(name)` rendering; the row `fk_parent_non_string_name` leaves, its rule kept by `lg_non_string_name` |
| `get-started-scaffold-shadows-package`, `get-started-race-overwrites-existing-target` (archived) | `16e8fc1`, `f969425` REBUILD (`cli.py` +6/−4) | none | KEEP | `generate` adds a subcommand beside them; its outputs are regenerable and overwritten (A4), so it shares no create path with `get-started`'s `xb` |
| `speed-gate-fails-on-runner-noise` | `cd775e9` REBUILD (`benchmarks/speed.py` +5/−3) | none | KEEP | the estimator is untouched; only the `fk` row's construction changes (AC76.3) |

No fix is judged REBUILD; no bug is proposed.

## 1. Problem

- An fk repeats its parent's `pk` spec and takes `parent_size` typed by hand; nothing ties `parent_size` to the rows the parent generated. Context, the 0.8 hand form (main-thread ruling A17; the researcher's probe, reproduced at `2928269` of this tree): parent `DataGenerator({"customer_id": {"method": "pk", "start": 1}}, seed=1).size(1000)`, child `DataGenerator({"order_id": {"method": "pk"}, "customer_id": {"method": "fk", "parent": {"method": "pk", "start": 1}, "parent_size": 1200}}, seed=2).size(5000)` gives 853 orphan fks (`isin` against the parent keys); with `parent_size` 800, 202 of 1000 parents have no child. Another setup gives another count (child seed 1: 802), so no test expects these figures. The validator compares `parent_size` only with a permuted `domain` (`rand_engine/validators/spec_validator.py:342-348`).
- No document declares tables and their sizes, so nothing can check a reference before generation.
- No command writes data from a JSON spec: `rand-engine` has `list` and `get-started` only (`rand_engine/cli.py:27-34`).
- rc-10's reviews left records for this candidate (intake 312-314, 318, 319, 321-328, 331); the `generate` command prints the error lines to terminal users, and codes freeze at 1.0.

## 2. Measurable goals

- 0 orphan fks on every documented path: the problem's probe, declared as a dataset, reads back 0 orphans (AC70.5).
- `rand_engine.__all__` keeps its five names (AC72.1); the code set has 18 members (AC75.14).
- `git grep -nE 'parent_size|"parent":' -- README.md docs skills rand_engine/cases rand_engine/llms.txt evals` prints nothing outside the "Move from 0.8 to 1.0" section of `docs/compatibility.md`.
- `python -m pytest -q -p no:cacheprovider tests/` passes; no test or assert is removed or skipped but the 13 corpus rows and the four fk test cases of the removal map (FR70).
- Net hand-written source lines are reported at closure per directory (`git diff --numstat`); the as-is estimates about +180, the compiler, two `from_dataset` and `generate`, offset by `SUMMARIES` (−22), `_fk_rules` (−12) and the nested `parent` surface.

### Wave ranking

| wave | jobs (as-is §6, the PLAN's starting point, A11) | FRs |
|---|---|---|
| 1 — shared foundation | Job 1 validator record pass; Job 2 artifacts and catalog record pass | FR75 but AC75.9 |
| 2 — features | Job 3 the grammar switch: fk grammar, compiler, both generators, every runnable site (A10) | FR69, FR70, FR71, FR72, FR76 (sites), AC75.9 (325; PLAN J3.T1) |
| 3 — features | Job 4 `generate`; Job 5 dataset schema and types | FR73, FR74 |
| 4 — promote-facing | Job 6 docs, migration and error pages; the reconcile | FR75 (323), FR76, FR77 |

## 3. Non-goals

The scope edge as the grill record states it: a scale-factor flag (after 1.0, ruling 17); composite keys, N:N pairs, nullable fk (backlog `nullable-fk`, rc-12); a sixth export; `apply` in JSON; any new runtime dependency; anything new on Spark beyond the same fk through `from_dataset`. Also out: any body change in `rand_engine/core/_keys.py` or a `gen_*` function (constitution invariant 12).

## 4. Requirements

Principle (agent default, unruled): referential integrity holds by construction on every documented path; a path that could give an orphan is refused or does not exist.

Decisions:

- **D1** (P1, agent default, unruled): a dataset is `{"tables": {<name>: {"rows": <int >= 1>, "columns": <column map>}}}`; any other key at the top or in a table is refused. Practice: SDV relationships, Snowfakery `reference:` and `count:`, dbldatagen caller sizes (URLs in the researchers' findings).
- **D2** (main-thread ruling A6; ASCII and the device names: main-thread ruling A12; case: main-thread ruling A13): a table name is ASCII letters, digits, `_` and `-` only, and not a Windows device name (`CON`, `PRN`, `AUX`, `NUL`, `COM1`-`COM9`, `LPT1`-`LPT9`, in any case; Windows is a supported OS, `specs/memory/QUALITY.md:33`), and no two table names of a document are equal ignoring case (on a case-insensitive file system their files are one file; `duplicate_output`, the code of two columns with one output name), judged by the dataset check, so a reference splits at its first `.` and `DIR/<table>.<ext>` is a plain file inside `DIR` on every OS. One decider names every output file: the CLI adds no rule of its own and judges a column map's file stem with the same rule (AC73.4).
- **D3** (P2, agent default, unruled; its last sentence struck by main-thread ruling A1; its permuted-domain refusal moved to the table by main-thread ruling A2): an fk column is `{"method": "fk", "references": "<table>.<column>", "skew"?, "born_before"?}`; the compiler resolves it to the parent's `pk` spec and the parent table's `rows`; only `Keys.gen_fk` for the same key seed, column and parent does not move.
- **D4** (P3, agent default, unruled, under the 2026-10-31 outcome FR70 quotes): `parent` is a rename whose fix names `references` (rc-10's mechanism), `parent_size` is an unknown parameter, and an fk column outside a dataset is `key_rule` with a fix naming `from_dataset`. One grammar, one decider.
- **D5** (operator ruling 18; size: main-thread ruling A3): `DataGenerator.from_dataset` and `SparkGenerator.from_dataset`; a `from_dataset` generator yields its declared `rows` and `size(n)` raises, for parent and child alike.
- **D6** (P5 as corrected by A1; operator ruling, 2026-12-08, §6 item 2): a table's generator is seeded from the dataset seed and the table's name; fk values change once, pk values do not.
- **D7** (P6, agent default, unruled; with operator ruling 17 and main-thread rulings A4, A6, A7): the `generate` command of FR73.
- **D8** (P7 as corrected by main-thread ruling A5): one schema file; `TableSpec` and `DatasetSpec` live in `rand_engine.randspec_types`, outside `__all__`.
- **D9** (P8, agent default, unruled, under the entry's words "ADR 0005, amending ADR 0002's fk grammar, is proposed with its rc"): ADR 0005 as FR77 states; constitution invariant 4 is revised by this SPEC, approved before the code, as the invariant's last sentence requires (FR71); main-thread ruling A15: its wording lands in `specs/constitution.md` at the reconcile (AC77.1), as rc-10's AC68.2 did (`ce5a7d1`).
- **D10** (P9, agent default, unruled; codes: operator ruling, 2026-12-08, §6 item 3): the record pass of FR75.
- **D11** (operator rulings, 2026-12-08, §6 items 1 and 5): the removal map of FR70; the operator's approval of this SPEC is the order to remove its corpus rows, §6 item 5 the order to remove its test cases.
- **D12** (main-thread ruling A10): the job that refuses the hand form migrates every runnable site before it merges, the eval task and the benchmark worker included.
- **D13** (main-thread ruling A14): a dataset record's `path` mirrors the document from its root (`tables.<t>.rows`, `tables.<t>.columns.<c>.references`); `column` is the column's name in a column record and `None` in a document or table record, so rc-10's AC61.2 ("`column` is `None` only for `not_a_dict` and `empty_spec`") holds for a column map and widens for a dataset.
- **D14** (main-thread ruling A14): two table names with one stream key are refused on both engines, since the table seed feeds Spark's key seed (`rand_engine/main/spark_generator.py:55-57`); two column names stay NumPy-only (rc-10 AC64.4 on Spark).

### FR69 — The dataset document

Operator's words (grill 2026-10-31, entry `dataset-spec-fk-references`): Q "Relações na gramática: hoje a fk repete a spec do pk pai e o parent_size é digitado à mão, sem nada que confira. Um parent_size maior que a tabela pai gera fk órfã, sem aviso; um menor deixa pais sem filhos. Como fica no contrato?" A "Spec de dataset (Recomendado)", summary "Confirmo tudo (Recomendado)"; outcome "a dataset spec declares tables and their sizes".

- AC69.1 (unit, `tests/test_1_dataset.py`): a two-table document, a `pk` parent and an `fk` child, gets no record on either engine, and the document equals a deep copy taken before the check, `from_dataset` and generation (invariant 2).
- AC69.2 (unit, same file), each exactly one record with this code and path and `column` `None`: not a dict → `not_a_dict` at `""`; no `tables` → `missing_param` at `tables`; `tables` not a dict → `wrong_type` at `tables`; `tables` empty → `empty_spec` at `tables`; another top-level key `k` → `unknown_param` at `k`; a table not a dict → `wrong_type` at `tables.<t>`; a table key other than `rows`, `columns` → `unknown_param` at `tables.<t>.<key>`; no `rows` or no `columns` → `missing_param` at `tables.<t>.rows` or `tables.<t>.columns`; `rows` not an int (a bool included) → `wrong_type`, below 1 → `out_of_domain`, at `tables.<t>.rows`; `columns` empty → `empty_spec` at `tables.<t>.columns`.
- AC69.3 (unit, same file; A6, D2): table names `orders`, `Order_2`, `order-items`, `console`, `COM10` are accepted; ``, `a.b`, `..`, `a/b`, `a\b`, `a:b`, `a b`, `pedidos_ç`, `CON`, `nul`, `Aux`, `PRN`, `COM1`, `lpt9` are `out_of_domain` at `tables.<name>`; a name that is not text is `wrong_type` there; tables `orders` and `Orders` in one document are `duplicate_output` at `tables.Orders` (A13), and `orders` beside `order-items` is accepted.
- AC69.4 (unit, same file; D13): every rule of `check(spec, engine)` applies to each table's columns; a column record keeps its `column` and `code`, its `path` prefixed by `tables.<t>.columns.` (an integer `max` below `min` in `orders.amount` → `out_of_domain` at `tables.orders.columns.amount.max`).
- AC69.5 (unit, same file; A2): a table whose `rows` exceed the `domain` of one of its own permuted `pk` columns is `key_rule` at `tables.<t>.columns.<c>.domain`, referenced or not; `rows` equal to the domain is accepted and its fk child generates.
- AC69.6 (unit, same file; D14): two table names with one stream key (`stream_key`, the crc32 of the name's UTF-8 bytes; `plumless` and `buckeroo`) are `stream_collision` at `tables.<second>` on both engines.
- AC69.7 (unit, same file; A7): one function decides a dataset: a dict whose `tables` value is a dict and whose `tables.method` is absent or not text. A column map with a column named `tables` is not a dataset; a dataset with a table named `method` is one.

### FR70 — An fk references `table.column`; the hand form leaves

Operator's words: the 2026-10-31 outcome, backlog entry `dataset-spec-fk-references` verbatim: "an fk points to 'table.column'; a compiler fills parent and parent_size and checks the reference and the size; the stateless key authority is unchanged (keys computed from definitions, seed and row index); the old fk form (the parent pk spec repeated, parent_size typed by hand) leaves in 0.9.0". The horizon is now 1.0: the operator ordered on 2026-12-08 that nothing is published before 1.0.0, so the form leaves in this candidate and the break ships with 1.0; ruling 18 (2026-12-08), Q "A forma antiga de fk (repetir o pk do pai e digitar parent_size, que hoje gera fk órfã sem aviso) sai, como você decidiu em 31/10; a fk passa a apontar para 'tabela.coluna'." A "from_dataset (Recommended)".

- AC70.1 (unit, `tests/test_1_catalog.py`): the catalog's `fk` parameters are exactly `references` (text, required), `skew` and `born_before`; `parent` is a rename to `references`; `parent_size` is no parameter.
- AC70.2 (unit, `tests/test_1_dataset.py`): `references` naming no table, or a column its table lacks, or a column that is not a `pk`, is `key_rule` at `tables.<t>.columns.<c>.references`; a `references` that is not text is `wrong_type` at that path.
- AC70.3 (unit, the corpus, `tests/test_1_spec_validator.py`; D4): the hand form `{"method": "fk", "parent": {...}, "parent_size": 9}` in a constructor spec gets exactly `renamed` at `c.parent` (`fix` names `references`), `missing_param` at `c.references`, `unknown_param` at `c.parent_size` and `key_rule` at `c` (`fix` names `from_dataset`), on NumPy and on Spark.
- AC70.4 (unit, the corpus; main-thread ruling A14): an fk with `references` given to `DataGenerator(...)` or `SparkGenerator(...)` is `key_rule` at `c`, `fix` naming `from_dataset`; the 0.8 fk in the `kwargs` form (row `rl_legacy_kwargs_on_a_0_8_fk`, kept in its 0.8 spelling) gets `legacy_kwargs` at `o.kwargs` and that `key_rule` at `o`.
- AC70.5 (integration, `tests/test_8_consistency.py`, read back from Parquet in `tmp_path`): the researcher's probe through a dataset (`customers` 1000 rows, `pk` start 1; `orders` 5000 rows, an fk referencing `customers.customer_id`), seed 1 and seed `None`: every order fk is in the customer pk set (0 orphans) and the customer file holds exactly 1000 rows; on Spark, the collected `SparkGenerator.from_dataset` frames give 0 orphans.
- AC70.6 (unit, `tests/test_8_consistency.py`; A1): the `Keys.gen_fk` heads and seed-mixing pins (`:327-342`) pass with assert lines and literals unchanged; every other fk assert of the file moves through a two-table dataset with its assert line unchanged, the literal of AC71.3 apart.
- AC70.7 (no test; a grep and a diff): `_fk_rules` and the name-keyed nested `parent` branches of `call_args` and `_flat` are gone from `rand_engine/validators/`; `git diff 193b515 -- rand_engine/core/_keys.py` is empty.

#### The removal map (operator, 2026-12-08, §6 items 1 and 5)

The 13 corpus rows that state a rule of the hand form's `parent` and `parent_size` leave with that form. **The operator's approval of this SPEC is the order to remove them.** The other 32 fk rows are re-expressed with `references` and a dataset context, asserts unchanged (`rl_legacy_kwargs_on_a_0_8_fk` stays in its 0.8 spelling, AC70.4).

| row (`tests/fixtures/`) | the rule it stated | where the rule lives after the change, or why it no longer exists |
|---|---|---|
| `au_fk_parent_text` (wrong :83) | `parent` as text → `wrong_type` at `o.parent` | inverted: the reference is text; a non-text `references` is `wrong_type` (AC70.2); `parent` is `renamed` (AC70.3) |
| `lg_fk_parent_args` (wrong :126, bug `fk-parent-args-validates`) | the nested parent's `args` → `renamed` | nothing nests under an fk; the parent `pk` is a table column, where `lg_args_key` (:134) holds the rule |
| `rl_fk_parent_not_pk` (wrong :178) | a parent that is not a `pk` → `key_rule` | a reference to a non-`pk` column → `key_rule` (AC70.2) |
| `rl_fk_parent_size_zero` (wrong :181) | `parent_size` 0 → `out_of_domain` | `rows` below 1 → `out_of_domain` (AC69.2) |
| `fk_parent_without_method` (wrong :330) | `parent: {}` → `key_rule` | a table column without `method` is `missing_method` (`fx_missing_method`, :41); a reference to a non-`pk` → AC70.2 |
| `fk_parent_with_apply` (wrong :331) | `apply` on the nested parent → `unknown_param` | `apply` on a table's `pk` → `rl_apply_on_pk` (:214), `unknown_param` on both engines (AC75.14) |
| `fk_parent_step_zero` (wrong :332) | `step` 0 on the nested parent → `key_rule` | `rl_pk_step_zero` (:176) on the table's `pk` |
| `fk_parent_with_cols` (wrong :333) | `cols` on the nested parent → `unknown_param` | no longer exists: the refusal was for a column nested under an fk; a table's `pk` takes `cols` as every column does (`rl_two_names_on_pk`, :227) |
| `fk_parent_extra_name` (wrong :334) | an unknown name in the nested parent → `unknown_param` | `dm_pk_param` (:546) on the table's `pk` |
| `fk_parent_non_string_name` (wrong :335) | a non-text name in the nested parent → `unknown_param` | `lg_non_string_name` (:153) on any column |
| `fk_parent_size_beyond_the_parent_domain` (wrong :336) | `parent_size` above a permuted parent's `domain` → `out_of_domain` | a table's `rows` above its permuted `pk`'s `domain` → `key_rule` (AC69.5) |
| `fk_parent_size_bool` (wrong :342) | `parent_size` `True` → `wrong_type` | `rows` `True` → `wrong_type` (AC69.2) |
| `fk_parent_as_big_as_its_domain` (right :157) | `parent_size` equal to the domain is accepted | `rows` equal to the domain is accepted (AC69.5) |

Four test cases leave by §6 item 5: each sets an fk's size by hand, which no longer exists, since a dataset table has `rows >= 1` (AC69.2) and a `from_dataset` generator refuses `size()` (AC72.2). With them leaves `or size == 0` in `SparkGenerator._add_key_columns` (`rand_engine/main/spark_generator.py`), a branch only an fk at size 0 reached.

| test case (`tests/`) | the rule it stated | where the rule lives after the change, or why it no longer exists |
|---|---|---|
| `test_8_consistency.py::test_event_time_fk_empty_frame_keeps_the_ordinary_fk_schema` (2 params) | a `born_before` fk at `.size(0)` gives an empty frame with an ordinary fk's schema | no longer exists: no fk meets size 0; an empty frame of a column map keeps its schema in `test_2_data_generator.py::test_zero_size_gives_empty_frame` and `test_3_spark_generator.py::test_spark_key_zero_size_keeps_the_requested_schema` |
| `test_3_spark_generator.py::test_spark_zero_callable_size_yields_an_empty_frame_keeping_the_fk_column` | a Spark fk at `.size(lambda: 0)` gives 0 rows and keeps `parent_id` | no longer exists: no fk meets a function or zero size; the Spark empty frame: `test_spark_key_zero_size_keeps_the_requested_schema` |
| `test_3_spark_generator.py::test_spark_zero_eligible_foreign_key_raises_the_declared_driver_error[callable]` | the zero-eligible refusal at `.size(lambda: 1)` | no longer exists: no fk meets a function size; the refusal itself: the same test's `[int]` param, through a dataset |

### FR71 — A table's seed: the dataset seed and the table's name

Operator's words (2026-12-08, §6 item 2): "Aceitar a mudança única (Recommended)". It sits under the 2026-10-31 outcome "the stateless key authority is unchanged (keys computed from definitions, seed and row index)".

What: a `from_dataset` table is seeded with `table_seed(seed, table) = int.from_bytes(SeedSequence([SeedSequence(seed).entropy, crc32(table UTF-8)]).generate_state(4).tobytes(), "little")` (as-is §3c); inside the table ADR 0004's per-column contract holds unchanged, and the key seed is `SeedSequence(<table seed>).generate_state(1)` as today. What moves, once: every fk value of a dataset table differs from the 0.8 hand form for the same seed (probe, seed 7: `[677, 622, 611, 437, ...]` becomes `[450, 187, 831, 362, ...]`); an ordinary column of a dataset table differs from the same spec given to `DataGenerator(spec, seed)`. What does not move: `pk` values; `Keys.gen_fk` for the same key seed, column and parent; every value of `DataGenerator(spec, seed)` and `SparkGenerator(...)` on a column map; unseeded output.

- AC71.1 (unit, `tests/test_1_dataset.py`): `table_seed` for three (seed, table) pairs equals an oracle built in the test from `numpy.random.SeedSequence` and `zlib.crc32` alone.
- AC71.2 (unit, `tests/test_8_consistency.py`): two tables with the same column names and seed: their ordinary columns differ, their `pk` columns are equal; two child tables with the same fk column name and reference hold different fk sequences.
- AC71.3 (unit, same file; a `test(...)` commit naming main-thread ruling A1 and stating why): `test_fk_without_event_time_keeps_its_pinned_values` (`:280-281`, today `[694, 724, 271, 36, 653, 152]`, hand form, seed 5, column `c`) is re-pinned through table `orders` from the oracle `Keys.gen_fk(6, parent={"method": "pk", "kwargs": {"start": 0}}, parent_size=1000, key_seed=<SeedSequence(<table seed>).generate_state(1)[0]>, column="c")`; the as-is probe gave `[588, 980, 923, 156, 82, 874]`.
- AC71.4 (unit, `tests/test_2_data_generator.py`): `GOLDEN_SHA256` and every seeded literal of a column map pass unchanged.
- AC71.5 (unit, `tests/test_3_spark_generator.py`): for one dataset and seed, the key columns of `SparkGenerator.from_dataset` equal `DataGenerator.from_dataset`'s, for 1 and 4 partitions.

Constitution invariant 4, revised by this SPEC, approved before the code (D9; main-thread ruling A15: the wording lands in `specs/constitution.md` at the reconcile, AC77.1): "Seeded generation is reproducible. In `DataGenerator`, each column draws from its own streams, derived from the seed and the column's key, so adding, removing or reordering other columns leaves its values unchanged, and for the methods ADR 0004 names its values, nulls and anomalies do not depend on how rows are split into batches. A table of a dataset is seeded from the dataset seed and the table's name, so two tables share no stream. A `pk` value depends on its parameters and the row index only, never on the seed; an `fk` value on its parameters, the referenced `pk` column and its table's rows, the seed, its own table's name, its column name and the row index. Any change to seed behaviour revises this contract in an approved SPEC first."

### FR72 — `from_dataset` on both generators

Operator's words (ruling 18, 2026-12-08): Q "Como o Python deve usar um spec de dataset na 1.0? ..." A "from_dataset (Recommended)": `DataGenerator.from_dataset(doc, "orders", seed=1)` and the same on SparkGenerator; no new export, the public surface stays five names.

- AC72.1 (integration, `tests/integrations/test_public_api.py`): `DataGenerator.from_dataset(dataset, table, seed=None)` and `SparkGenerator.from_dataset(spark, F, dataset, table, seed=None)` are classmethods; `rand_engine.__all__ == ["DataGenerator", "SparkGenerator", "RandSpecs", "SpecValidationError", "RandSpec"]`; the constructors' signatures are unchanged.
- AC72.2 (unit, `tests/test_2_data_generator.py`, `tests/test_3_spark_generator.py`; A3): a `from_dataset` generator yields exactly its table's `rows` from `get_df` and from `write...save` read back; `size(n)` raises `RandEngineError` on a referenced parent and on a child, on both generators.
- AC72.3 (unit, same files): a refused document raises `SpecValidationError` carrying FR69/FR70's records before any row is generated; a table the document lacks raises `RandEngineError`.

### FR73 — `rand-engine generate`

Operator's words (grill 2026-10-24): "JSON Schema + `generate` (Recomendado)"; outcome "`rand-engine generate spec.json --rows N --format parquet --out DIR --seed S` writes data from a JSON spec, stdlib only"; 2026-10-31: "the generate CLI writes the whole dataset"; ruling 17 (2026-12-08): Q "No rc-11 o comando `rand-engine generate` passa a aceitar um spec de dataset, que declara as linhas de cada tabela. O que `--rows N` deve fazer quando o arquivo é um dataset?" A "Recusar com erro (Recommended)": `--rows` is for a single-table spec only.

Command: `rand-engine generate FILE --out DIR [--format parquet|csv|json] [--seed S] [--rows N]`. The operator's quote covers `--format parquet` only; agent default (position 6), unruled: the `csv` and `json` formats (`json` is JSON lines), `parquet` the default, and the exit codes 0 written; 1 a refused spec, an unreadable or non-JSON file, a write error; 2 usage. All ACs: integration, `tests/test_9_cli.py`, in-process `main` in `tmp_path`.

- AC73.1: a dataset writes `DIR/<table>.<ext>` per table and nothing else, each read back with the table's `rows`; stdout lists each written path, one per line; exit 0; for `parquet`, `csv` and `json`.
- AC73.2: each file reads back equal to `from_dataset(doc, table, seed).get_df()`; two runs with one seed give byte-identical `csv` and `json` files and equal Parquet read-backs.
- AC73.3 (ruling 17): a dataset with `--rows` exits 2 and writes nothing.
- AC73.4: a column map with `--rows N` writes `DIR/<file stem>.<ext>` of N rows, equal to `DataGenerator(doc, seed).size(N).get_df()` (no table name in its seed); without `--rows` it exits 2; a file stem that D2's name rule refuses (`CON.json`, `con.json`, `orders.v2.json`) exits 1, stderr one line starting `error:` that names the stem, and no file is written.
- AC73.5: a refused document exits 1 and writes no file (the whole document is checked before the first byte); stderr holds one line per record of `str(SpecValidationError)` and no `Traceback`; an fk in a column map is refused so.
- AC73.6: an unreadable file or one that is not JSON exits 1, stderr one line starting `error:`, no `Traceback`; a `--format` outside the three, or a missing `--out`, exits 2.
- AC73.7 (A6): a dataset whose table name holds `..`, `/` or `\` exits 1 on the `out_of_domain` record and creates no file inside or outside `DIR`.
- AC73.8 (A4, A16): existing `DIR/<table>.<ext>` files are replaced; a re-run's files equal the first run's; `generate` deletes nothing: a file in `DIR` the run does not write (another name, or another format an earlier run left) is unchanged byte for byte. `generate --help` and the docs of AC76.4 say it replaces a same-named file and deletes nothing (a read).
- AC73.9 (A7): a dataset with a table named `method` is written as a dataset; a column map with a column named `tables` takes the column-map path.
- AC73.10: `generate` reads no stdin, imports only the stdlib and `rand_engine` (`test_cli_imports_only_stdlib_and_rand_engine` holds), and `pyproject.toml`'s runtime dependencies are unchanged; the `list` and `get-started` pins hold unchanged.

### FR74 — The dataset in the schema and the types, one file

Operator's words: "JSON Schema + `generate` (Recomendado)". D8 (A5).

- AC74.1 (unit, the drift test in `tests/test_docs.py`): `rand_engine/randspec.schema.json` and `rand_engine/randspec_types.py` equal `scripts/catalog_artifacts.py`'s output; the schema root is `if` the dataset test, `then` the dataset root, `else` the column-map root, in one file.
- AC74.2 (unit, `jsonschema`): over the documents of AC69.2-AC69.3 and AC70.2 whose defect data can express, the schema's verdict equals the dataset check's, and the schema's `if` agrees with the dataset test (AC69.7) on every document of the list.
- AC74.3 (unit, same test): the schema's `fk` has `references` (string), `skew` and `born_before`, and neither `parent` nor `parent_size`.
- AC74.4 (integration, `tests/integrations/test_public_api.py`): `from rand_engine.randspec_types import DatasetSpec, TableSpec` works; `TableSpec`'s keys are `rows` and `columns`; neither name is in `rand_engine.__all__`.

### FR75 — The record pass (codes freeze at 1.0)

Operator's words: none but AC75.14's code set (§6 item 3); the items are the intake records the main thread marked for this candidate. D10.

- AC75.1 (331, the first task; unit, `tests/test_docs.py:1105`): `test_generated_tables_and_card_list_every_method_once_with_the_catalog_parameters` asserts the `Column fields` cell (`cols` exactly when the method's `cols_required`) and the `llms.txt` card's parameter names against the catalog; a generator printing `—` in that cell turns it red.
- AC75.2 (312; unit, the corpus): Spark `digit_string` `length` 19 and 16 each give exactly one record, `out_of_domain` at `<c>.length`; `length` 15 gives none on Spark, 16 none on NumPy.
- AC75.3 (313; unit and a grep): every `cols` corpus row keeps its records; `spec_validator.py` holds no `name != "cols"`.
- AC75.4 (314; unit): a Spark spec of two columns whose `cols` name one output gets the `unknown_param` record at each `<c>.cols` and no `duplicate_output`.
- AC75.5 (318; unit, `tests/test_1_spec_errors.py`): for every record the corpus raises, its line of `str(error)` holds the record's `path` exactly once.
- AC75.6 (319; unit, same file): for every record the wrong corpus raises (the records AC75.5 walks), the record's `fix` is not its `message` and does not contain it, so no fix repeats its reason (`_bad` today: `change max: must satisfy min <= max`).
- AC75.7 (321; unit, a `tmp_path` copy of `rand_engine/` and `scripts/`): with `randspec_types.py` absent, or not compiling, the script regenerates it and `--check` then exits 0.
- AC75.8 (324; unit, `jsonschema`): `{"c": {"min": 1}}` gives exactly one schema error.
- AC75.9 (325; unit and a grep): one `Param` field marks a parameter that holds columns, read by `call_args`, the schema script and `_flat`; none of the three matches `parent`, `parts` or `templates` by name; the schema's `compose` `parts` items stay the column.
- AC75.10 (326; no test, a grep): `_expressible` in `tests/test_docs.py` calls the validator's `_type_ok`.
- AC75.11 (327; unit): a target file without its marker block makes write mode and `--check` exit 1, printing the path.
- AC75.12 (328; a grep and the drift test): `SUMMARIES` is gone from `rand_engine/validators/catalog.py`; each method's summary is an argument of its `_m(...)`; the generated artifacts do not change.
- AC75.13 (323; no test, a probe in the commit body): `docs/compatibility.md` and `CHANGELOG.md` say "a constant's value" is the same as in 0.8 (seed 42 with `null_rate`: `archive/feature/0.8.1` gives `[7, None, 7, 7, 7]`, this tree `[7, None, 7, None, 7]`, intake 323).
- AC75.14 (322, operator ruling, 2026-12-08, §6 item 3; unit, `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py`): the one codes constant holds exactly `not_a_dict, empty_spec, missing_method, unknown_method, unknown_key, unknown_param, renamed, legacy_kwargs, missing_param, wrong_type, out_of_domain, cols_required, cols_count, duplicate_output, key_rule, apply_invalid, cannot_generate, stream_collision`. Three changes from rc-10's 17: (a) `stream_collision` is new: two column names with one stream key on NumPy (row `rl_crc32_equal_names`, was `key_rule`) and two table names (AC69.6); (b) a modifier a column cannot carry is `unknown_param` on both engines: `null_rate`, `anomaly_rate`, `anomaly_values` on `pk`, `fk` or a correlated column, `apply` on `pk` (rows `au_null_rate_on_fk`, `rl_apply_on_pk`, `rl_anomaly_values_on_fk`, the modifier rows at :411; NumPy was `key_rule`); (c) `key_rule` keeps only the `pk` and `fk` value rules and the reference rules (AC69.5, AC70.2-AC70.4). `docs/errors.md` lists the 18 with their triggers; `CHANGELOG.md` says 18.

### FR76 — Docs, starters, skill, eval and benchmark on the dataset form

Operator's words: the 2026-10-31 outcome FR70 quotes; every docs sentence about 0.8 or 1.0 is written after a probe on that tree (rc-10 main-thread ruling M32).

- AC76.1 (unit, `test_doc_python_blocks_execute_in_order` and `tests/test_9_cli.py:183-198`): every runnable fk block of `README.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md` and the `lake` starter declares a dataset and uses `from_dataset`; the `lake` check (`tests/test_9_cli.py:134-145`) still reads back Parquet in which every order finds its customer.
- AC76.2 (A10; integration, `tests/integrations/test_eval_tasks.py`): `evals/tasks/pk-fk-constraints` (instruction, checker, reference solve) asks for and grades the dataset form.
- AC76.3 (A10; unit, `tests/test_benchmarks.py`): the `fk` benchmark row builds its child through `from_dataset` on the head tree; the PLAN states how a base tree without `from_dataset` is measured; the two `fk` result rows of `docs/benchmarks.json` stay.
- AC76.4 (no test; a read): `README.md` and `docs/getting-started.md` document `generate`; `docs/compatibility.md` "Move from 0.8 to 1.0" gains the fk rewrite, the `--rows` rule and FR75's code changes; `CHANGELOG.md` `[Unreleased]` names each FR of this candidate in one bullet.
- AC76.5 (no test; each commit body carries its probe command and output: a sentence about 0.8 probed on `archive/feature/0.8.1`, one about 1.0 on this tree), the rc-10 sentences this candidate makes false, each rewritten:
  - `docs/compatibility.md:140-142` and `CHANGELOG.md:16` ("`pk` and `fk` values and `constant` ... the same as in 0.8"): `pk` values and a constant's value are the same; fk values differ (both trees).
  - `docs/4_CONSTRAINTS.md:7` ("an `fk` value is a function of its parent's `pk` definition, the generator seed and the row index"): restated as invariant 4 revised (this tree).
  - `docs/4_CONSTRAINTS.md:63-68` (the `parent` and `parent_size` rows, "The child must use the parent's exact `pk` parameters"): gone; the page teaches `references` (this tree).
  - `docs/errors.md:93-95,105` and `docs/compatibility.md:130` (the `key_rule` triggers): narrowed per AC75.14 (this tree).
  - `docs/errors.md:63-64` (two output lines): re-recorded after AC75.5 (this tree).
  - `CHANGELOG.md:36` ("A non-string kwarg name or fk parent key is refused"): the `parent` key no longer exists (this tree).
  - `CHANGELOG.md:25` ("one of 17"): 18 (this tree).
  - `CHANGELOG.md:57` ("`anomaly_values` on `pk` (`key_rule`)"): `unknown_param` per AC75.14(b) (this tree).
  - Still true, no edit: `docs/compatibility.md:62`, `docs/explanation.md:36`.

### FR77 — Closure

- AC77.1 (no test; a diff read): `specs/constitution.md` invariant 4 reads FR71's revised wording.
- AC77.2 (no test; a read of `specs/ADRs/decisions.jsonl`): ADR 0005, proposed by `dd-sw-engineer-sr` in the PLAN stage (`docs(adr): propose`), records the dataset document, the fk reference and the per-table seed, `amends` 0002, and corrects two sentences of accepted records: ADR 0002's consequence "Spark has no keys until a parity release" (intake 330; the catalog gives `pk` and `fk` both engines) and ADR 0004's context "an fk value on its parameters, the seed, its column name and the row index ...; both do not move" (as-is §4). Its `measured_by` names the tests of AC69.5, AC70.2-AC70.5 and AC71.1-AC71.3; the operator rules it at this closure.
- AC77.3 (336; a read): ADR 0004's `measured_by` is repaired in place (`chore(adrs): repair`) to name `tests/test_2_data_generator.py::test_non_str_spec_key_streams_differ_from_its_text_key` and the bool column-name refusal (`spec_validator.py:521`).
- AC77.4 (337; a read): the memory pass states what the inventory test checks after AC75.1 (`documentation.md:50`).
- AC77.5 (closure memory pass, `pe`): `release.py memory` records the pass; atoms `pk-fk-constraints`, `data-generator`, `spark-generator`, `rand-spec-grammar`, `public-api`, `get-started-cli`, `templates-and-examples`, `documentation`, `benchmarks`, `agent-eval` and `ARCHITECTURE.md` (`validators/dataset.py`) are reconciled from the diff; backlog exits `dataset-spec-fk-references` and `randspec-json-schema-generate-cli` as delivered to 0.8.2.

## Replaces

- The `fk` parameters `parent` (a repeated nested `pk` spec) and `parent_size` (typed by hand) → `references: "table.column"` resolved by the compiler (catalog `fk` entry, `call_args`, `_nested`; REBUILD). Consumers: every fk site of as-is §4, `FkSpec`, the schema's fk branch.
- An fk in a spec given to `DataGenerator(...)` or `SparkGenerator(...)` → refused; an fk exists only in a dataset table built by `from_dataset` (REBUILD).
- `_fk_rules`, its `CHECKS` entry and the `_flat` parent branch, judging `parent_size` only against a permuted domain → the reference rule and the table's rows against its own permuted domain (REBUILD).
- The per-method `SUMMARIES` dict beside the catalog → `summary=` in each catalog entry (DELETE).
- The `lake` starter's hand fk and two generators → a dataset and two `from_dataset` calls (REBUILD).
- `docs/4_CONSTRAINTS.md` teaching the hand form → the page rebuilt around a dataset (REBUILD).
- The `pk-fk-constraints` eval task asking for the hand form → task, checker and reference solve on the dataset form (REBUILD).
- The 13 corpus rows and the four fk test cases of the removal map → the rules' homes the map names, or none where the rule no longer exists (REBUILD of the corpus; DELETE of the cases and the Spark branch only they reached).

## 5. Constraints and risks

| risk | control |
|---|---|
| The grammar switch cannot be staged: `verify:` runs every runnable doc block | one switch job migrates every runnable site before its merge (A10, as rc-10's Job 5) |
| fk literals re-pinned from the code under test | AC71.3's oracle composes the pinned `Keys.gen_fk` with NumPy primitives |
| `catalog_artifacts.py` calls `check` on each method's example, so an fk example refused outside a dataset prints `refused` in the Spark table (as-is §0 item 5) | the fk example carries its dataset context; the drift tests catch the rest |
| The benchmark worker builds the `fk` row in a base tree without `from_dataset` (`benchmarks/speed.py:111-114`) | the PLAN states the per-tree construction (AC76.3) |
| A table or file stem named `CON`, `NUL` or `AUX` passes A6's alphabet and names a device on Windows | refused by D2's one name rule (AC69.3, AC73.4) |
| An int-named `pk` column cannot be referenced from JSON (JSON keys are text) | stated in the docs; a Python dataset may use text names only for referenced columns |
| A huge `rows` in a JSON file is the caller's memory, as `size(10**12)` is today (CWE-400, INFO) | none; documented |
| A stream of a dataset table emits microbatches of `rows` rows, its `pk` running past `rows` | no orphan arises: a child references only the parent's first `rows` keys |
| `setuptools-ghsa-xmj3-open-on-master` (CRITICAL) stays open on the default branch | closes at the 1.0.0 promote; owner: the main thread |

## 6. Operator rulings

2026-12-08, one call, four answers (verbatim):

1. SPEC and PLAN (6 jobs, 41 tasks), carrying the removal map of FR70: "Aprovar SPEC e PLAN (Recommended)" — the approval is the order to remove the map's 13 corpus rows.
2. D6 (FR71), a table's own seed: every fk value of a dataset changes once against the 0.8 hand form for the same seed, an ordinary column of a dataset table differs from the same column given to a constructor, and `pk` values do not move: "Aceitar a mudança única (Recommended)".
3. D10 (AC75.14), the code set: 18 codes, `stream_collision` added, a modifier a column cannot carry is `unknown_param` on both engines, `key_rule` keeps the `pk` and `fk` value and reference rules: "Aprovar os 18 códigos (Recommended)".
4. rc-10's AC65.3 as delivered, `RandSpec` beside `dict` in `DataGenerator`'s annotation (intake 333): "Manter RandSpec ao lado de dict (Recommended)".

2026-12-08, during implementation, one answer (verbatim):

5. The four test cases that build an fk with a hand-set size, and the Spark branch only they reach: "Remover com o mapa (Recommended)" — they leave, and the removal map says what each pinned; no approved contract changes. Refused: `rows: 0` in a dataset (it would change AC69.2) and `size()` on a `from_dataset` generator (it would revert AC72.2).

## 7. Rulings during implementation

The requirements above stay as approved (`specs/releases/AGENTS.md` §2: a candidate is never amended); each line states what was delivered where a ruling made during implementation moved it. Reasons: the grill record `.dadaia/reports/rand-engine/2026-12-08T215708Z-main-thread-grill-rc11-dataset-generate.md`, section "Main-thread rulings during implementation", under each id; intake numbers are `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md`. Dates are the record's (UTC).

Operator:

- Ruling 23 of the record (2026-12-09T01:34Z; 2026-12-08 local) is §6 item 5: the four fk test cases and `or size == 0` left with the removal map.

Main thread, agent rulings:

- A20 (2026-12-08; AC75.6): three wrong-corpus rows expect the action alone as their fix (`change cols`, `change slot`, `change weights`).
- A21 (2026-12-08; AC75.2, AC75.4; intake 351): `_spark` drops the catalog `max` of a Spark-limited parameter and `_spark_limits` keeps its limit branch ("must be at most 15 on Spark"); `cols` is read on NumPy only, so `cols_of_one_int_twice` gets the Spark `unknown_param` at `c.cols`.
- A22 (2026-12-08; FR70 removal map): the corpus count literals follow the corpus: `AUDIT_CASES` re-pinned exactly, the two `tests/test_docs.py` floors re-pinned as floors.
- A23 (2026-12-08; AC70.4): `fk-parent-args-validates` leaves `LEDGER_BUGS` with its removed row; the 0.8 fk row's code set gains `key_rule`; two constructor tests of `tests/test_1_spec_validator.py` move through a dataset, `p` and `x` re-pinned from the oracle (§6 item 2).
- A24 (2026-12-08; AC70.1, AC70.3, AC75.5): `RENAMED_ARGS` gains `("fk", "references"): "parent"`; `RECORD_COUNTS` gains the 0.8 kwargs fk row at 2; AC75.5 counts the path as a whole path; J3.T3's `W:` gains `tests/test_1_spec_errors.py`.
- A25 (2026-12-09; AC70.6): the Spark key-validation parity test reads `check_dataset` and the dataset paths, same three rules.
- A26 (2026-12-09; AC70.6, AC71.3): the eleven remaining hand-form fk tests of `tests/test_8_consistency.py` move through a dataset with their assert lines; a moved literal is re-pinned from an oracle independent of `from_dataset`.
- A27 (2026-12-09; AC72.1, AC76.1; intake 358): both `from_dataset` docstrings carry Examples; the `born_before` zero-eligible refusal is raised on NumPy by `from_dataset` when it builds the table (`SpecValidationError`), on Spark at generation (`RandEngineError`).
- A28 (2026-12-09; AC70.6): "every other fk assert" is read with the removal map as its one exception; no AC wording changes.
- A29 (2026-12-10; AC76.5): J6.T3's `W:` gains `docs/4_CONSTRAINTS.md`; the zero-eligible sentence names each engine's exception; the fk examples pass one seed per dataset.
- A30 (2026-12-13; AC74.2; intake 370): the schema's `if` starts with `"type": "object"`; the table-name device pattern is built from `rand_engine.validators.dataset.DEVICES`.
- A31 (2026-12-13; AC73.5): `generate` judges the whole dataset once, before any table is built, so `{"tables": {}}` exits 1.
- A32 (2026-12-13; AC74.1, AC74.4): the schema's and the types' table and dataset nodes are derived from the catalog's `TABLE` and `DATASET`.
- A33 (2026-12-13; AC73.6): `generate` reads the document as bytes, so its decoding does not depend on the locale; the decoder's depth failure is one `error:` line, exit 1.
- A34 (2026-12-13; AC76.4): `[Unreleased]` holds one bullet per FR69 to FR76 that changes what a user sees, in the user's words; FR77 changes only `specs/` and has none; no FR, AC, ruling or candidate id is written in `CHANGELOG.md` or a docs page.
- A35 (2026-12-13; bug `get-started-path-print-raises-on-console-encoding`): `main` sets stdout's error handler to `backslashreplace` after parsing, so a path the console cannot encode is printed escaped by `get-started` and `generate`; the lane's test pins `newline="\n"`.
- A36 (2026-12-13; AC76.4, AC76.5): `CHANGELOG.md` and `docs/compatibility.md` say a seeded Spark `fk` value changes once, as NumPy's does; Spark `pk` values do not change and ordinary Spark columns stay unseeded.
