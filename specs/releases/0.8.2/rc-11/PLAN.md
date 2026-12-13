# PLAN — Release: 0.8.2, candidate 11

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-11/SPEC.md`

Sources: the as-is review `.dadaia/reports/rand-engine/2026-12-08-dd-sw-engineer-sr-rc11-asis.md` (written at `193b515`), the grill record `.dadaia/reports/rand-engine/2026-12-08T215708Z-main-thread-grill-rc11-dataset-generate.md` (rulings A1-A11 and A12-A18 hold wherever a position and a ruling disagree), the SPEC. Every `path:line` below was re-read at this tree's HEAD: `git diff --stat 193b515..HEAD -- rand_engine tests scripts benchmarks evals docs` prints nothing (HEAD adds only the SPEC and the birth of `rc-11`) apart from two bug fixes: `constant-text-declared-large-string-on-pandas-3` (`_constant_out`, `rand_engine/validators/catalog.py:100`, one assert added at `tests/test_1_catalog.py:209`) and `docs-description-colon-breaks-site-build` (the `description:` line of `docs/4_CONSTRAINTS.md`, `docs/errors.md` and `docs/1_DATA_GENERATOR.md`, a tightened assert at `tests/test_docs.py:1039-1041`), and `git log 193b515..HEAD --oneline -- specs/bugs` prints four commits, the report and the resolve of each of those two bugs, so two ledger rows moved and no other. Both fixes are KEEP: the tasks that edit `rand_engine/validators/catalog.py` (Job 2, Job 3) keep the `_constant_out` fix and its assert, and the tasks that edit the three pages (J3.T16, J6.T1, J6.T2) keep a `description:` value that parses as one YAML value, under the tightened `tests/test_docs.py` assert. A row marked **changed** differs from the as-is review; the evidence is in `why`. ADR 0005 is proposed in `specs/ADRs/decisions.jsonl` (its text amends 0002; the `amends` field stays null until the operator accepts, because `doctor` refuses a proposed record that names an accepted one); the operator rules it at the closure.

## 1. As-is review

Bug history (`bugs.py status`: 1 open, the CRITICAL `setuptools-ghsa-xmj3-open-on-master`, unrelated; 101 ledger rows read in the as-is): validators 20 rows (all REBUILT in rc-10 as `catalog.py` and `spec_validator.py`), core 19, writers 6, main 5, cli 2. `_keys.py` has no bug and its last commit is `66bd1a4` of 2026-10-17. `spec_validator.py` carries nine rc-10 `fix(J5.T6)` ruling commits and no ledger bug. `cli.py` carries two bugs, both about the scaffold's target file (`16e8fc1`, `f969425`, nothing followed). The fk-parent surface carries two bugs, `fk-parent-args-validates` (`7c3566b`) and `validator-non-string-kwarg-raises-typeerror` (`f6672ff`), both about the nested `parent`, which this candidate deletes; every fix on a touched unit is KEEP (SPEC bug window review).

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `rand_engine/core/_keys.py` | `pk`/`fk` algebra; `_fk_seed` hashes `{parent, parent_size, skew}` + key seed + column (:111-113); parent rebuilt (:128, :148); `gen_fk(size, parent, parent_size, ...)` (:152-155) | 0 | KEEP | key authority unchanged (ruling 2026-10-31); `git diff 193b515 -- rand_engine/core/_keys.py` stays empty (AC70.7); invariant 12 untouched |
| `validators/catalog.py` `pk` entry (:202-203) | six parameters, `kind="key"` | 0 | KEEP | no pk grammar change |
| `validators/catalog.py` `fk` entry (:204-206), `call_args` (:224-231), `_nested` (:220), `RENAMED_PARAMS` (:216) | params `parent` (dict), `parent_size`, `skew`, `born_before`; `out` reads `column["parent"]`; `call_args` nests `parent` by name | 2 (`fk-parent-args-validates`, `validator-non-string-kwarg-raises-typeerror`) | REBUILD | the demand changes the behaviour: params become `references` (text, required, `arg="parent"`), `skew`, `born_before`; `RENAMED_PARAMS` derives `("fk","parent") -> "references"` by itself; `call_args` splats a resolved reference as `parent` and `parent_size`; `out` reads the resolved form (§2.1) |
| `validators/catalog.py` `SUMMARIES` (:123-145) | a 23-line dict parallel to `METHOD_CATALOG` (intake 328) | 0 | DELETE | `summary=` in each `_m(...)`; generated artifacts unchanged (AC75.12) |
| `validators/catalog.py` `Param` (:23-39) | no field says "this parameter holds columns"; `scripts/catalog_artifacts.py:24-27`, `call_args` (:229) and `_flat` (`spec_validator.py:81-84`) each match `parent`/`parts`/`templates` by name (intake 325) | 0 | UPDATE | one `nested` flag read by the three; **changed**: the as-is put this in Job 2, whose `W:` lacks `spec_validator.py` (Job 1's file in the same wave); it moves to Job 3, first (J3.T1), while the suite is green |
| `validators/catalog.py` new constants | no parameters for a table or a dataset; no example context | — | UPDATE | `TABLE` and `DATASET` parameter tuples (`rows`, `columns`, `tables`) beside the column grammar (+8) and `EXAMPLE_PARENTS`, the one-entry context the `fk` example needs (§2.2); no unit-less ADD |
| `validators/spec_validator.py` `_fk_rules` (:342-349), its `CHECKS` entry (:395-399), `_flat` parent branch (:81-82) | validates a nested `parent` and `parent_size <= domain` only when the parent has a domain; never a row count | covered above | REBUILD | replaced by `_reference` (frame rule beside `_frame`, run from `check`): `references` names an existing `table.column` that is a `pk`; with `parents=None` any fk column is `key_rule` at the column. -12, +15 |
| `validators/spec_validator.py` `_pk_rules` (:324-339) | pk value rules, `key_rule` | 0 | KEEP | the code stays `key_rule` (value and reference rules only, AC75.14) |
| `validators/spec_validator.py` `_excluded` (:418-422), `_frame` (:467-480), `CODES` (:20-24) | modifier on pk/fk/correlated -> `key_rule` on NumPy, `unknown_param` on Spark; crc32 name collision -> `key_rule`; `_frame` reads `cols` on Spark (314); `_excluded` has `name != "cols"` (313) | 0 | UPDATE | records 313, 314, 322: one code per fact; `_excluded` iterates its own tuple (`null_rate`, `anomaly_rate`, `anomaly_values`, `apply`), answers `unknown_param`; the collision becomes `stream_collision`; `_frame` reads `cols` on NumPy only; net about 0 |
| `validators/spec_validator.py` `_spark` (:483-495), `_spark_limits` (:498-507) | the catalog bound and the Spark limit are two deciders of one bound; first-wins keeps the NumPy text on a Spark record (312) | 0 | UPDATE | `_spark` overlays `replace(p, max=limit)`; the plain-limit branch (:506-507) leaves; `width` stays; about +3 |
| `validators/spec_validator.py` message sites and `_bad` (:65-118, 301-304, 403-527) | **23** `add(...)` calls (as-is said 22; `grep -nE 'f"\{(where\|path\|column)[^}]*\}[^"]*:'` prints 23 lines) start the message with the path the record carries; `_bad` reuses the reason as the fix (:118) (318, 319) | 0 | UPDATE **changed** (22 -> 23) | drop the `{path}: ` prefix at each site; `_bad` takes an action fix; the AC tests behaviour (AC75.5), not a count; net 0 |
| `validators/spec_validator.py` `check` (:510) | `check(spec, engine)` | 0 | UPDATE | `check(spec, engine, parents=None)`; `parents` maps `"table.column"` to `(pk column node, rows)`; every other caller keeps the two-argument call |
| `validators/dataset.py` (new) | — | — | ADD | `check_dataset`, `compile_table`, `table_seed`, `is_dataset`, `legal_name` (the one name rule, A12), about 60 lines. No unit carries it: `spec_validator.py` is the per-column engine (533 lines) and `catalog.py` is data. One-way imports: `dataset -> spec_validator, catalog`; generators and the CLI import `dataset` |
| `validators/exceptions.py` | `SpecValidationError(errors)`, `_line` prints `<code> at <path>: <message> Fix: <fix>` (:52-60) | 0 | KEEP | after 318 the message holds no path, so `_line` is right as written |
| `main/data_generator.py` (`__init__` :81-93, `size` :221-245, `_resolve_size` :248) | builds from a spec; every path (`get_df` :294, `stream_dict` :334, `write` :370, `writeStream` :400) reads `_resolve_size` | 5 in `main/` (`writer-size-not-from-generator` is the size seam) | UPDATE | classmethod `from_dataset`, a shared `_setup(spec, seed)` moved out of `__init__`, one guard in `size`; about +35 (about 20 are the `ruff --select D` docstring the repo `verify:` enforces on this file) |
| `main/spark_generator.py` (`__init__` :45-58, `size` :93-117, `_add_key_columns` :173-219) | `check(metadata, "spark")` then key setup; `config["parent_size"]` read at :186 and :213 | 0 since the rc-10 rebuild | UPDATE | same classmethod shape, same guard; :186 reads `call_args(config)["parent_size"]`; about +32; nothing else is new on Spark |
| `main/_rand_generator.py` | `map_methods` binds `Keys.gen_fk` (:33); columns read through `call_args` | 1 | KEEP | the resolved column reaches `gen_fk` through `call_args`; no change |
| `cli.py` `list`, `get-started` (:27-54) | argparse, `Case`, `xb` create | 2 (scaffold) | KEEP | `tests/test_9_cli.py` pins them |
| `cli.py` `generate` | — | 2 (same file, a name from outside becoming a file) | UPDATE | a third subparser in the unit that owns the CLI, about +45; lazy `rand_engine` import keeps `list` light; no name rule of its own (A6, A12: `dataset.legal_name` judges a table name and a column map's file stem) |
| `file_handlers/*` | one file or `numFiles` parts; `mode` default overwrite (`writer.py:29`); `handle_path` adds the extension | 6 | KEEP | `generate` calls `.write.format(fmt).save(str(DIR / table))`; no writer change |
| `scripts/catalog_artifacts.py` (:22-27 `_node` `parent`/`parts` by name, :47-49 `_accepts`, :62-69 `schema`, :117-119 `_spark`, :177-181 `main`) | one schema root; `parent` and `parts` by name; `apply` hand-added | 0 | UPDATE **changed** (W gap) | dataset root as `if/then/else` (Job 5); the `parent` name branch leaves with the fk REBUILD (Job 3, so this file is in Job 3's `W:`, which the as-is omitted); `_accepts` and `_spark` pass `EXAMPLE_PARENTS` (§2.2); `required: [method]` per `if` (324), missing marker reported (327), bootstrap (321) in Job 2 |
| `rand_engine/randspec.schema.json` (653), `randspec_types.py` (261), `llms.txt` card | generated | 0 | UPDATE | regenerated: fk branch (:591-648) loses two properties and gains `references`; the root gains the dataset branch; `FkSpec` (:246-261); `TableSpec` and `DatasetSpec` |
| `rand_engine/cases/lake.py.txt` (:11-18) | hand fk, two generators | 0 | REBUILD | a dataset document and two `from_dataset` calls; `check_lake` (`tests/test_9_cli.py:134-145`) keeps asserting the written Parquet |
| the other five starters | no fk (`databricks.py.txt` names `pk`/`fk` in a note) | 0 | KEEP | none carries an fk form |
| `docs/4_CONSTRAINTS.md` (137 lines) | hand fk at :22,75,105,108; false sentences at :7-8, :63-68; executed names `event_time_*` read by `tests/test_docs.py:574-587`; front matter line 2 fails the strict docs build on `feature/0.8.2` (CI run 48174612315) | 0 | REBUILD | the page teaches the old form end to end; the rebuild keeps the executed names and a front matter that parses |
| `docs/5_RECIPES.md:154-170`, `docs/2_SPARK_GENERATOR.md:118-121`, `README.md:40-58` (**the printed `orders.head(3)` block changes with the table seed**, `tests/test_docs.py` asserts README outputs equal a run) | prose and runnable blocks on the old form | 0 | UPDATE **changed** (README output) | one edit each; outputs re-recorded from a run |
| `docs/errors.md:63-64,93-95,105`, `docs/compatibility.md:62,130,140-142`, `CHANGELOG.md:16,25,36,57`, `docs/getting-started.md` | the sentences of §4 | 0 | UPDATE **changed** (`CHANGELOG.md:57` added) | rc-10 sentences this candidate makes false, one probe each (ruling M32) |
| `skills/rand-engine/SKILL.md:95,103-154`, `rand_engine/llms.txt:70` | fk section 50 lines; card line generated | 0 | UPDATE | skill section rewritten; card regenerated |
| `benchmarks/speed.py` (:50 `SAMPLE_KWARGS["fk"]`, :107-114 `serve`), `docs/benchmarks.json` (:189, :378) | the `fk` row builds the hand form in a base tree and a head tree | 0 (`speed-gate-fails-on-runner-noise` KEEP) | UPDATE | per-tree construction, §2.3; the two result rows stay |
| `evals/tasks/pk-fk-constraints/*`, `tests/integrations/test_eval_tasks.py:80-104` | task and checker compare the hand `parent` and `parent_size` | 0 | REBUILD | checker, reference solve and decoy move together, §2.4; `evals/_check.py` needs no change |
| `tests/test_8_consistency.py` (12 `"fk"` lines) | `_fk` helper (:134-140) builds one hand column for about 14 tests; one pinned literal (:281) | 0 | UPDATE | helper builds a two-table dataset; asserts move unchanged; `:281` re-pinned from the oracle; new orphan-free and table-seed tests |
| `tests/test_1_catalog.py` (16), `test_1_spec_validator.py` (4), `test_2_data_generator.py` (4), `test_3_spark_generator.py` (5), `test_docs.py` (1 + the seam below) | hand fk specs; fk params pin (:101-105); `call_args` nesting (:294); `out(method.example)` (:198) | 0 | UPDATE **changed** (`test_docs.py`) | `documented_specs` (`test_docs.py:230-250`) wraps `DataGenerator.__init__`, which `from_dataset` never calls: it wraps `_setup` instead (§2.5); `spark_outcome(spec.example)` (:100-105, :112, :314) passes `EXAMPLE_PARENTS` |
| `tests/fixtures/f1_corpus_wrong.py` (37 fk-bearing lines), `f1_corpus_right.py` (8) | 13 rows state a rule of `parent` or `parent_size` | 0 | REBUILD | the 13 rows leave under the SPEC's map; the rest are re-expressed by changing the helpers `FK` (:197), `child` (:294), `parent` (:298) and `PERMUTED` (right :119) once, plus a `parents` field the harness passes to `check` |
| `tests/test_9_cli.py` (330 lines) | pins `list`, `get-started`, help (:273), stdin, imports (:309) | 0 | UPDATE | + `generate` tests |
| `tests/test_1_dataset.py` (new) | — | — | ADD | `tests/AGENTS.md`: a new file only when no file owns it; none owns the dataset compiler |
| `specs/ADRs`, `specs/constitution.md:35` | ADR 0002 and 0004 sentences; invariant 4 | — | UPDATE | ADR 0005 proposed (this PLAN's commit); invariant 4 revised at the reconcile (AC77.1) |
| `specs/memory/product/*`, `ARCHITECTURE.md` | tell the old fk truth | — | UPDATE | closure memory pass |

Verdict counts over the 37 unit rows (the first word of each verdict cell, counted by script over this table): DELETE 1, REBUILD 6, UPDATE 20, KEEP 8, ADD 2 (the as-is had 33 rows; the PLAN splits its coarse rows).

### 1.1 Authorities

| question | authority after the change | consults | deleted |
|---|---|---|---|
| which tables exist and their rows | the dataset document's `tables.<name>.rows`, judged by `dataset.check_dataset` through the catalog's `TABLE` params | `from_dataset` x2, the CLI, the schema script | `parent_size` typed by hand; `size()` as a table's row count |
| what an fk references | the catalog `fk.references` text `"table.column"` | `compile_table`, the schema, the types | `parent` (a repeated nested pk), `parent_size`, `_fk_rules`' nested walk, the `_flat` parent branch, the `parent` name case in `catalog_artifacts._node` (:24-25), the nested branch of `call_args` (:227-228), 13 corpus rows |
| who checks the reference and the size | `spec_validator._reference` (exists, is a `pk`) through `check(spec, engine, parents)`; `check_dataset` (a table's `rows` against its own permuted pk's `domain`, names, stream keys) | `compile_table` | `parent_size <= parent.domain` (:346-349) |
| who turns a reference into the parent definition the key algebra reads | `dataset.compile_table` (one lookup per fk column) | `call_args` splats `{parent, rows}` into `gen_fk`'s `parent` and `parent_size`; `Keys` unchanged | the user's copy of the parent's pk |
| who derives a table's seed | `dataset.table_seed(seed, table)` over `stream_key` (`spec_validator.py:462-464`, the one decider of stream bytes) | both `from_dataset`; the CLI goes through them | none existed |
| whether a document is a dataset | `dataset.is_dataset(doc)`: a dict whose `tables` value is a dict and whose `tables.method` is not text (A7) | the CLI; the schema's `if` states the same test, a parity test pins both (AC74.2) | — |
| which names a table or an output file may carry | `dataset.legal_name(name)`: ASCII letters, digits, `_`, `-`, no Windows device name in any case (A12) | `check_dataset` (a table name; two names equal ignoring case are `duplicate_output`, A13), `cli.py generate` (a column map's file stem) | none existed (A6's rule lived in the CLI in the as-is §3e) |
| what the CLI accepts and writes | `cli.py generate` | `from_dataset` / `DataGenerator`, `FileBatchWriter.save` | — |
| what the schema and the types state | the catalog params (+ `TABLE`/`DATASET`) read by `scripts/catalog_artifacts.py` | `tests/test_docs.py` drift test | name-keyed cases, `SUMMARIES` |
| which code answers "a column cannot carry this key" | `_excluded` (kind) and `_spark` (engine), both `unknown_param` | — | `key_rule` as an engine/kind answer |
| which code answers two names with one stream key | `stream_collision`, from `_frame` (columns, NumPy) and `check_dataset` (tables, both engines, D14) | — | `key_rule` as the collision's code |

### 1.2 Pre-mortem consumers of the changed grammar and codes

The read-only `dd-researcher` pre-mortem (`dd-release-definition` §2, ruling A18): `.dadaia/reports/rand-engine/2026-12-08-dd-researcher-rc11-premortem.md`, read at `rc-11/SPEC.md` and this PLAN before this pass. Its 20 covered rows each name a task in the job files; its hits not covered are answered in the table below. The counts that follow are the as-is review's own grep, over this repo's `tests docs README.md skills evals benchmarks rand_engine scripts` (one repo; the context has no other consumer repo that reads these names).

- fk grammar (`parent`, `parent_size`): 62 test lines in 8 files, 16 lines in 6 doc files, `lake.py.txt:18`, `benchmarks/speed.py:50`, three `evals/.../` lines, `test_eval_tasks.py:86-87` (as-is §4, recounted, grep `"fk"` per file: 16 + 5 + 12 + 1 + 4 + 4 + 8 + 12 = 62). Each has a task in the job files.
- `key_rule`: `spec_validator.py:325,345,422,470`, `tests/test_1_spec_errors.py:21`, `tests/test_1_spec_validator.py:36,160,261`, 18 lines of `f1_corpus_wrong.py`, `docs/errors.md:93,105`, `docs/compatibility.md:130`, **`CHANGELOG.md:57`** (the as-is and the SPEC's AC76.5 miss it). Tasks: J1.T5-T6, J6.T1-T2.
- "17 codes": `tests/test_1_spec_errors.py:41`, `tests/test_1_spec_validator.py:61` (J1.T5), `CHANGELOG.md:25` (J6.T2).
- The compiled column carries `references` as `{"parent": <pk spec>, "rows": <int>}` where the document carries text. Consumers of the compiled form: `call_args`, `out` (`spark_generator.py:197`, `data_generator.py _catalog_schema`), `spark_generator.py:186,213`, the eval shim's recorded spec (`evals/_check.py:65-70`, the `_file_seam` hook, records the evaluated spec), the benchmark core path (`speed.py:113-114`). Each is in a task below.

| hit | consumer | what the candidate does | task, or why nothing is owed |
|---|---|---|---|
| H1 (HIGH) | `.github/workflows/eval.yml:83,142`: the `pk-fk-constraints` pypi leg installs the published package (0.8.1, no `from_dataset`; `evals/run.py:83`) against the task J3.T22 rewrites | nothing: `evals/gate.py:93-97` fails a usage task only when the wheel passes fewer than `need` trials (`:67`) or fewer than the pypi leg, so a pypi leg at 0 passes the gate; nine of the ten usage tasks are already there since rc-10 changed the grammar, and push run 48174612192 (attempt 2) is green with `pk-fk-constraints` at wheel 3, pypi 0; ruling A19 (grill record): nothing is owed, no gate changes | none |
| M1 | a consumer matching `record["message"]` or `record["fix"]` (`docs/errors.md:39`): AC75.5 and AC75.6 change both texts | state it in the migration: the `message` no longer starts with the path and the `fix` is an action | J6.T1 (`docs/errors.md` fields and outputs), J6.T2 (the FR75 bullet and the migration section; the SPEC's AC76.4/AC76.5 do not list it) |
| M2 | `docs/1_DATA_GENERATOR.md:280`, `docs/compatibility.md:159`, `skills/rand-engine/SKILL.md:213` promise "a corrected example" that `spec_validator.py` never printed, and AC75.6 makes the fix an action | rewrite the three sentences: each record carries a fix | J6.T2 (the first two), J6.T3 (the third); AC75.6 |
| M3 | a user who follows a `renamed` fix (`references`) in a constructor, or the `legacy_kwargs` fix of a 0.8 kwargs fk | none beyond PLAN §5: one `SpecValidationError` lists every record, and the `key_rule` record at the column carries the fix naming `from_dataset`, so the first fix is never alone; the migration teaches `from_dataset` | J6.T2 (migration section); AC70.4 pins the `key_rule` record |
| M4 | a user comparing `DataGenerator.from_dataset(...)` with a constructor of the same columns and seed (an ordinary column differs, FR71) | state it | J6.T2 (`docs/compatibility.md`, the FR71 bullet; the SPEC's AC76.4/AC76.5 do not list it) |
| L1 | `rand_engine/cases/databricks.py.txt:34-36`, `docs/tutorials/databricks.md:32` | nothing: a constructor still refuses `fk` on Spark, so the starter's sentence about `fk` stays true; the `pk` half was already false in 0.8.0 (CHANGELOG 0.8.0 "`SparkGenerator` support for `pk`") and is not this candidate's | none owed; the `pk` half goes to the main thread's intake |
| L2 | `evals/_check.py:230-240` `LEGACY` | nothing: a hand-form solve already fails the pk-fk checker at layers 2 and 3 (`evals/tasks/pk-fk-constraints/tests/check.py:61-64`), and `_check.py` is a shared file | none owed; J3.T19 pins the layer |
| L3 | the `born_before` zero-eligible blocks of `docs/4_CONSTRAINTS.md:104-111` and `skills/rand-engine/SKILL.md:147-151` expect a `RandEngineError` from `.get_df()` naming the column | keep the behaviour: `rand_engine/core/_keys.py:130-131` still raises at generation | J3.T16, J3.T17 (outcomes) |
| L4 | `specs/memory/product/catalog.json` lists `fk` (lines 95, 124, 301-309) | regenerated by `memory.py catalog generate` at the memory pass | §4 reconcile |

## 2. Design seams the as-is left open

### 2.1 One compiled column, one reader

`compile_table` returns the table's spec in which each fk column's `references` text is replaced by `{"parent": <the parent table's pk column>, "rows": <the parent table's rows>}`. No `check` runs on it (the document was checked whole), so `references` holding a dict is never judged. The only readers are `call_args` (`args.update(parent=_nested(ref["parent"]), parent_size=ref["rows"])`, so `Keys._fk_at` gets exactly the arguments it had in 0.8 and `_fk_seed` hashes the same JSON for the same parent) and `out` (`_key_out(column["references"]["parent"])`). The catalog `example` of `fk` is the document form (text), so the one test that applies `out` to every example (`tests/test_1_catalog.py:196-199`) keeps its assert for `fk` too: it applies `out` to the example resolved the way `compile_table` resolves it (`references` replaced by `{"parent": EXAMPLE_PARENTS pk, "rows": 10}`), and `test_out_follows_the_flat_column` (:214-215) pins the resolved form. No assert is removed or narrowed. No branch for "is it resolved" is written in `out` or `call_args`.

### 2.2 The fk example and the probes that read it (as-is finding 5)

`scripts/catalog_artifacts.py` calls `check` on each method's example in two places: `_accepts` (:47-49, "no record names `c.<key>`") and `_spark` (:117-119, prints `refused` when any record exists). `tests/test_docs.py:100-105,112,314` and `tests/test_1_catalog.py:234` do the same.

- `_accepts` is unaffected by construction: the refusal of an fk outside a dataset is one `key_rule` at path `c`, and `_accepts` filters on `c.<key>`.
- `_spark` and `spark_outcome` would print `refused` for fk, which is false (Spark builds fk through `from_dataset`). The one decider: `catalog.EXAMPLE_PARENTS = {"customers.id": ({"method": "pk"}, 10)}` beside the fk entry whose example is `{"references": "customers.id"}`, and every caller writes `check({"c": example}, engine, EXAMPLE_PARENTS)`: the script's `_accepts` and `_spark`, `test_docs.spark_outcome`, `test_every_flat_example_validates`. Four call sites, one constant; the generated Spark table keeps `fk | yes`. Why `parents=None` and the constant: the constructors (`data_generator.py:114`, `spark_generator.py:46`) and `examples/common_rand_specs.py:179` keep their two-argument call and must refuse an fk (the contract of AC70.4), so `None` is the constructor's answer and only a dataset passes a map; the four example callers already call `check` on one example and gain one argument each. The alternative with no new argument, an fk exemption by name in each caller, is four name-keyed branches, the pattern AC75.9 deletes.

### 2.3 The benchmark worker's `fk` row across two trees (as-is finding 2)

`benchmarks/speed.py` runs one worker per tree (`Worker(tree)`, `--worker <tree>`); the base tree is an earlier tree with no `from_dataset` and no `references`, the head tree refuses a bare fk in a constructor. `SAMPLE_KWARGS["fk"]` stays the hand spelling (`{"parent": PK, "parent_size": 1000}`), which `tests/test_benchmarks.py:47` pins only by key. In `serve` (:107-114) a helper `fk_row(rows)` returns the generator and the core kwargs for the `fk` row: when `hasattr(DataGenerator, "from_dataset")` it builds `{"tables": {"p": {"rows": parent_size, "columns": {"k": parent}}, "c": {"rows": rows, "columns": {"c": {"method": "fk", "references": "p.k"}}}}}`, the generator `DataGenerator.from_dataset(doc, "c", seed=42)` and the core kwargs `call_args` of the resolved column; otherwise it builds what it builds today. Both trees time the same work: `get_df` over `rows` child rows, one parent of 1000, the same key algebra; only the seed bytes differ (table seed against seed 42), which the timing does not read. Constructors are outside the timed span in both trees. A `ponytail:` comment names the ceiling: the hand branch is dead once the base tree has `from_dataset` and goes then. `tests/test_benchmarks.py` gains a test that `serve({"row": "fk", "rows": 1000})` on this tree returns a time, and one that a stub class without `from_dataset` takes the hand branch. The two `fk` rows of `docs/benchmarks.json` stay: benchmarks run only in CI (`benchmarks.yml`), and the benchmark pair is unmeasured here: the first CI run after the merge measures it against the limit 1.3 (`compare` is the measurement).

### 2.4 The eval task

Recorded specs reach the checker through the shim's `_file_seam` hook (`evals/_check.py:65-70`), which holds the evaluated spec, so for a `from_dataset` generator the recorded fk column is the compiled one. Layer 3 of `check.py` becomes: a recorded orders `customer_id` fk whose `references["parent"]` generates the customers pk's first rows (`pk_identity`) and whose `references["rows"]` equals the customers' row count; the layer-3 failure for a parent that is another pk (`test_pk_fk_check_refuses_a_parent_that_is_another_pk`) keeps its meaning through a dataset whose referenced table has a permuted pk. The reference solve and the decoy use `from_dataset`. `evals/_check.py` (a shared file) is not touched.

### 2.5 `documented_specs`

`tests/test_docs.py:230-250` records the specs a doc constructed by wrapping `DataGenerator.__init__`; `from_dataset` builds with `cls.__new__` and the shared `_setup`, so no spec is recorded and `test_skill_blocks_build_relations_and_write_through_a_sink` (:266-270, `{"pk","fk"} <= methods`) would fail. The wrapper wraps `_setup` (the one point both paths pass); a refusal raised before `_setup` still reaches the `refused` flag through the `SpecValidationError` the check raises.

### 2.6 The schema's `if` and ruling A7

The as-is wrote the discriminator as `not: {required: [method]}`, which reads a dataset with a table named `method` as a column map, against A7. The `if` is `{"required": ["tables"], "properties": {"tables": {"type": "object", "properties": {"method": {"not": {"type": "string"}}}}}}`: `tables` is an object whose `method`, if present, is not text. AC74.2 pins both on the list that includes that document.

### 2.7 What stays the as-is's

The compiler (as-is §3a), the refusal table (§3b, with D13's paths), the table seed and its oracle (§3c), the size rule (§3d), the CLI (§3e minus its own table-name rules, A6), the Spark shape (§3g). Net source is about +180 hand-written lines (as-is §3h, an estimate; `git diff --numstat` per directory at closure is the measurement), offset by `SUMMARIES` (-22) and `_fk_rules` (-12); the reviewer accepts the stated reason or reopens: the candidate adds a feature no unit carries (the dataset compiler, `from_dataset`, `generate`) and deletes the two deciders it replaces (`SUMMARIES`, `_fk_rules`).

## DAG

Waves follow the SPEC's ranking and the as-is's six jobs (A11). Job 1 validator record pass; Job 2 artifacts and catalog record pass; Job 3 grammar switch (fk grammar, compiler, both generators, every runnable site); Job 4 generate CLI; Job 5 dataset schema and types; Job 6 docs, migration and error pages; Reconciliation is the rc's last commits (`RC-FLOW.md` step 4), not a job. The `verify:` runs every runnable doc block (`tests/test_docs.py`, `tests/test_9_cli.py:183-198`), so the grammar switch is one job (A10): it goes red inside and merges green.

| job | waits on | wave | W: |
|---|---|---|---|
| Job 1 | — | 1 | `rand_engine/validators/spec_validator.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py` |
| Job 2 | — | 1 | `rand_engine/randspec.schema.json`, `rand_engine/validators/catalog.py`, `scripts/catalog_artifacts.py`, `tests/test_docs.py` |
| Job 3 | Job 1, Job 2 | 2 | `README.md`, `benchmarks/speed.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md`, `evals/tasks/pk-fk-constraints/**`, `rand_engine/cases/lake.py.txt`, `rand_engine/llms.txt`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `rand_engine/validators/catalog.py`, `rand_engine/validators/dataset.py`, `rand_engine/validators/spec_validator.py`, `scripts/catalog_artifacts.py`, `skills/rand-engine/SKILL.md`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/integrations/test_eval_tasks.py`, `tests/integrations/test_public_api.py`, `tests/test_1_catalog.py`, `tests/test_1_dataset.py`, `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py`, `tests/test_2_data_generator.py`, `tests/test_3_spark_generator.py`, `tests/test_8_consistency.py`, `tests/test_benchmarks.py`, `tests/test_docs.py` |
| Job 4 | Job 3 | 3 | `rand_engine/cli.py`, `tests/test_9_cli.py` |
| Job 5 | Job 3 | 3 | `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `scripts/catalog_artifacts.py`, `tests/integrations/test_public_api.py`, `tests/test_docs.py` |
| Job 6 | Job 4, Job 5 | 4 | `CHANGELOG.md`, `README.md`, `docs/1_DATA_GENERATOR.md`, `docs/4_CONSTRAINTS.md`, `docs/compatibility.md`, `docs/errors.md`, `docs/getting-started.md`, `rand_engine/llms.txt`, `skills/rand-engine/SKILL.md`, `tests/test_docs.py` |
| Reconciliation | Job 6 | 4 | ADR 0005 acceptance by the operator (`specs/ADRs/decisions.jsonl`), ADR 0004 `measured_by` repair, `specs/constitution.md` invariant 4, `specs/memory/**`, `specs/backlog/BACKLOG.json`, `specs/releases/0.8.2/_RELEASE.json` |

Jobs of one wave write disjoint sets: Jobs 1 and 2 share no file (the as-is's `tests/test_1_catalog.py` leaves Job 2 with record 325, §1); Jobs 4 and 5 share none. `rand_engine/randspec.schema.json`, `scripts/catalog_artifacts.py`, `tests/test_docs.py` appear in jobs of different waves, which run in sequence. **Changed from the as-is `W:`:** Job 2 loses `tests/test_1_catalog.py` (record 325 moves); Job 3 gains `scripts/catalog_artifacts.py`, `rand_engine/llms.txt`, `tests/test_docs.py`, `tests/integrations/test_public_api.py`; Job 5 gains `tests/integrations/test_public_api.py`; Job 6 gains `tests/test_docs.py` and `docs/1_DATA_GENERATOR.md`: the docs tests assert the files Job 6 edits (CHANGELOG header shape and sections at :846-860 and :628, the `compatibility.md` bounds at :979-992, the getting-started map at :142-146, the landing files at :897-912), so a structural edit may need an assert moved, which only a ruling named in a `test(...)` commit allows; the as-is dropped it because AC76.4 and AC75.13 name no test of their own.

### Schedule and sizing

At most four agents work at once; a task is about 100 new lines or less. Line figures are estimates; the measurement is `git diff --numstat` of each task at its merge. A behaviour is its RED test task, then its implementation task; DELETE and REBUILD tasks precede ADD tasks.

The tasks of each job live in `tasks/job<n>.md` (`dd-release-definition` §5); the DAG's `W:` above is each file's exact union. Task counts: Job 1 6, Job 2 5, Job 3 22, Job 4 3, Job 5 2, Job 6 3. Parallelism inside a job, the removal order of the 13 corpus rows and the commit rulings are stated at the head of each job file.

41 tasks in 6 jobs (the as-is had 37: Job 3 grows from 15 to 22 by splitting its RED and corpus work, separating the removal of the 13 corpus rows (J3.T20) and the test and source halves of the benchmark and eval rows (J3.T18/T21, J3.T19/T22), and adding `test_docs.py`, Job 4 from 2 to 3, Job 2 loses one to Job 3, Jobs 1, 5 and 6 hold). Junior tasks, each stated whole by its AC and `W:`: 20 (J1.T2, T4, T6; J2.T1, T2, T4, T5; J3.T1, T11-T17, T20; J5.T2; J6.T1-T3). Everything that designs or states a new contract is `sr`.

Gate cost: no new gate, step, preflight, matrix or review round; the job gate is the repo's `verify:`. The drift tests join the existing `ARTIFACTS` parametrization (`tests/test_docs.py:1054`); the benchmark rows exist.

## 2a. Gates

- Job gate: the repo's `verify:` at each `WT merge`; an implementer's done is `verify:` plus the test directories the change reaches.
- A job that finds a task above 100 new lines splits it at its `W:` boundary, never later.

### Risks

| risk | control |
|---|---|
| `EXAMPLE_PARENTS` and the document-form example make `out(example)` invalid for fk | §2.1, §2.2: the example-wide test runs `out` on fk's resolved form, one test pins it |
| The compiled `references` dict hides under a text-typed parameter | it is never passed to `check`; `compile_table`'s output is the only producer and `call_args`/`out` the only readers (grep in the review) |
| A table or file stem named `CON`, `NUL`, `AUX`, `PRN`, `COM1` passes an alphabet rule and names a device on Windows; two names equal ignoring case are one file on a case-insensitive file system | one function, `dataset.legal_name` (rulings A12, A13), called by `check_dataset` and by `generate` for a column map's stem; the same-fold pair is `duplicate_output` in `check_dataset` (J3.T5, J3.T6, J4.T2, J4.T3) |
| An int-named pk column cannot be referenced from JSON | stated in the docs (J3.T16) |
| README outputs asserted equal to a run | J3.T15 re-records them from a run |
| Time-to-green of `verify:` at Job 3 | unmeasured: no run time of this tree's `verify:` has been read; each task merge's own run is the measurement |

## 3. Acceptance map

| FR | AC | job.task |
|---|---|---|
| FR69 | AC69.1-AC69.7 | J3.T5, J3.T6 |
| FR70 | AC70.1 | J3.T2, J3.T4 |
| FR70 | AC70.2 | J3.T5, J3.T6, J3.T3, J3.T20 |
| FR70 | AC70.3, AC70.4 | J3.T20, J3.T3, J3.T4 |
| FR70 | AC70.5 | J3.T7, J3.T8, J3.T10 |
| FR70 | AC70.6 | J3.T11, J3.T12 |
| FR70 | AC70.7 | J3.T4, J3.T14 |
| FR71 | AC71.1 | J3.T5, J3.T6 |
| FR71 | AC71.2, AC71.3 | J3.T7, J3.T11 |
| FR71 | AC71.4 | existing `GOLDEN_SHA256` run in every `verify:` |
| FR71 | AC71.5 | J3.T9, J3.T10, J3.T12 |
| FR72 | AC72.1-AC72.3 | J3.T7, J3.T8, J3.T9, J3.T10 |
| FR73 | AC73.1-AC73.10 | J4.T1-J4.T3 |
| FR74 | AC74.1-AC74.4 | J5.T1, J5.T2 |
| FR75 | AC75.1 | J2.T1 |
| FR75 | AC75.2, AC75.4 | J1.T3, J1.T4 |
| FR75 | AC75.3, AC75.14 | J1.T5, J1.T6, J6.T1 |
| FR75 | AC75.5, AC75.6 | J1.T1, J1.T2, J6.T1 |
| FR75 | AC75.7, AC75.8, AC75.11 | J2.T3, J2.T4 |
| FR75 | AC75.9 | J3.T1 |
| FR75 | AC75.10 | J2.T2 |
| FR75 | AC75.12 | J2.T5 |
| FR75 | AC75.13 | J6.T2 |
| FR76 | AC76.1 | J3.T13-J3.T17 |
| FR76 | AC76.2 | J3.T19, J3.T22 |
| FR76 | AC76.3 | J3.T18, J3.T21 |
| FR76 | AC76.4, AC76.5 | J6.T1-J6.T3, J3.T16 |
| FR77 | AC77.1-AC77.5 | the reconcile (below) |

## 4. Reconciliation (the rc's last commits, `RC-FLOW.md` step 4)

`release.py phase CLOSURE` first; then, on the operator's ruling, ADR 0005 accepted (`docs(adr): accept dataset-spec`: the main thread writes `accepted`, `ruling`, `amends` 0002 and the final `measured_by` once the named tests exist, the names in the record are the tests of J3.T5, J3.T7, J3.T11); ADR 0004's `measured_by` repaired in place (`chore(adrs): repair 0004`, intake 336); `specs/constitution.md` invariant 4 (AC77.1); the memory pass and atoms of AC77.5 (`dd-product-engineer`), then `memory.py catalog generate` so `specs/memory/product/catalog.json` follows the atoms; backlog exits of `dataset-spec-fk-references` and `randspec-json-schema-generate-cli`; `release.py drift`; the closure readout.

## 5. Where this PLAN and the SPEC differ

- AC70.4 pins no `fix` for the `legacy_kwargs` record of the kept 0.8 fk row: `_flat` (`spec_validator.py:73-85`) spells it, and after `parent` becomes a rename and its nested branch leaves, that text reads `{'method': 'fk', 'references': {...}, 'parent_size': 100, ...}`, a spelling that is itself refused. The row asserts code and path only; the `key_rule` record at `o` carries the useful fix.
- SPEC Sources say the as-is was read at "this tree's HEAD"; the code is identical to `193b515` but for the two bug fixes of the first paragraph (SPEC and this PLAN were written on a tree before them).
- SPEC AC76.1 names the runnable fk blocks but not the printed `orders.head(3)` block of `README.md:49-54`, which changes with the table seed (J3.T15).
- SPEC AC76.4 and AC76.5 omit four pre-mortem items the PLAN assigns: the record `message`/`fix` change (M1, J6.T2), the "corrected example" sentences (M2, J6.T2/T3), the ordinary-column difference from a constructor (M4, J6.T2), and `catalog.json` in AC77.5's reconcile list (L4).

### As delivered (the reconcile, 2026-12-13)

Where the code at the reconcile differs from a row of this PLAN; the reasons are under each ruling id in the grill record of the Sources (SPEC §7 lists them):

- §1 `_spark` row: `_spark` drops the catalog `max` of a Spark-limited parameter (`replace(p, max=None)`) and the limit branch of `_spark_limits` stays; `replace(p, max=limit)` with that branch deleted is not the code (main thread, 2026-12-08, A21).
- §2.6: the schema's `if` is `{"type": "object", "required": ["tables"], "properties": {"tables": {"type": "object", "properties": {"method": {"not": {"type": "string"}}}}}}` (main thread, 2026-12-13, A30).
- §1 `cli.py` `generate` row: `rand_engine/cli.py` imports `DataGenerator` and `rand_engine.validators.dataset` at module top, not lazily, so `list` and `get-started` load `rand_engine` too; AC73.10's import pin holds (no ruling; read at the reconcile).
- §2.7: the measured non-`specs/` diff is in the closure summary of `_RELEASE.json`.
- No other difference was found: the reconcile read §2's seams in the code (`fk_row`, `EXAMPLE_PARENTS`, `call_args`, the `_setup` wrapper, `call_args(config)["parent_size"]`) and every ruling of SPEC §7.

### Asked of the operator beyond SPEC §6

None added from the SPEC; nothing is open beyond the SPEC's §6.
