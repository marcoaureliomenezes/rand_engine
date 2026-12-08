# PLAN — Release: 0.8.2, candidate 10

**Status:** Draft
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-10/SPEC.md` (8d143f0)

Sources: the as-is review `.dadaia/reports/rand-engine/2026-12-06-dd-sw-engineer-sr-090-rc1-asis.md` (written at `1ce4125` for the same pick), the pre-mortem `.dadaia/reports/rand-engine/2026-12-06-dd-researcher-090-rc1-premortem.md`, the grill record `.dadaia/reports/rand-engine/2026-12-08T143329Z-main-thread-grill-rc10-contract-core.md`. Every `path:line` below was re-read at `d9fae4a` (this tree's code HEAD; `git diff --stat 1ce4125..d9fae4a -- rand_engine` touches only `__init__.py` and `llms.txt`, so every `rand_engine/` anchor of the as-is held). Tree `worktrees/rand-engine/0.8.2/rc-10/wt-rc`. Ledger: 99 records, 3 open (`changelog-082-date-predates-the-release`, `eval-sandbox-refused-on-hosted-runner`, `setuptools-ghsa-xmj3-open-on-master`); none sits on a unit below. "est" is an estimate; each names what measures it. The bug window review is the SPEC's.

## 1. As-is review

Bug history: 22 of the 99 ledger records carry a `validators`, `method_specs`, `advanced_validator` or `common_validator` component and 12 an `_spark_core` one (run, id-line query); per-unit commit slices are the as-is's (`git log -E --grep '^(fix|refactor)\(bugs\): ' -- <file>`; second figure = REBUILD commits), re-run only for the units this PLAN adds. A row marked **changed** differs from the as-is review; the evidence is in `why`.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `validators/method_specs.py` (640) | `METHOD_CATALOG` `:400` (21 `_spec`), `COMMON_METHOD_SPECS` `:622`, 20 `semantic` functions `:141-345`, 8 `_*_arrow_type` helpers `:65-132`, `matches_type`/`type_name` `:631-640`, `is_declared_scalar` `:186` (imported by `examples/common_rand_specs.py:9`) | 15 commits (12) | REBUILD as `validators/catalog.py` | rules are code, so no schema, type or doc derives from them; child bugs after 12 REBUILDs; `is_declared_scalar` moves into the catalog file, it is not deleted |
| `validators/advanced_validator.py` (452) | NumPy intake; key and correlated rules `_correlated_errors :200`, `_complex_errors :254`, `_pk_errors :302`, `_fk_errors :363`; 36 `kwargs` lines | 11 (8) | DELETE | repeats `common_validator`'s loop; its rules become named checks of the engine |
| `validators/common_validator.py` (287) | param engine, Spark intake `:168-267`, `COLUMN_KEYS :24-26`, int64 injection `:243`, banner `raise_validation :276` | 7 (4) | DELETE | second copy of the intake; Spark rules become the catalog overlay; banner leaves with structured errors |
| `validators/spec_validator.py` | none | — | ADD | no unit can carry one engine once both classes are deleted; it returns records (`check(spec, engine) -> list[dict]`) and holds the code constant `CODES`; it raises nothing, so Job 2 needs no exception change |
| `validators/exceptions.py` `SpecValidationError` | message-only; built from a string at 8 sites: `common_validator.py:287`, `examples/common_rand_specs.py:144,148,150,159,165,179,186` | 0 | REBUILD (Job 5) **changed** | the as-is had it as its own Job 3, but the constructor change breaks those 8 sites, so it cannot merge green alone; it moves into the flip |
| `validators/exceptions.py` other four classes | docstrings and doctests (run by `test_docs.py:743`) | 0 | KEEP | import path has 48 consumer files outside `specs/` (`git grep -l validators.exceptions`); doctest `kwargs` lines flatten with the class's own task |
| `validators/__init__.py` | re-exports the two classes `:20-28` | 0 | REBUILD | exports the engine entry only |
| `core/_np_core.py` | `gen_*` bodies; `_alias_draw :54-68` (two array draws per call) | 6 (1) | KEEP | invariant 12; renames ride the catalog `arg` map |
| `core/_py_core.py` | `METHODS` `:71-91` keyed by the old names, spread by `_rand_generator.py:30`; `gen_complex_distincts :39` reads `templates[i]["kwargs"]` | 3 (2) | UPDATE **changed** (was KEEP) | AC59.1 needs the keys renamed (19 key strings, no `gen_*` body touched); `:39` is a `gen_*` body, so the catalog's `call_args` hands it the nested form, as Q3 does for `fk` |
| `core/_keys.py` | `gen_pk`, `gen_fk`; fk seed hashes the parent JSON `:112-113`; reads `parent["kwargs"]` `:128,:148` | 0 | KEEP | `call_args` translates flat `parent` to the nested form, so values and seeds stay byte-identical (Q3) |
| `core/_spark_core.py` | Spark `gen_*`, hand defaults | 9 (3) | KEEP | Spark gets nothing new |
| `main/data_generator.py` (384) | one shared `self._rng :89`; intake via both classes `:85,:98`; 1-row net `__refuse_ungeneratable :103-116`; `_catalog_schema :244` reads `kwargs`; `random_spec: Callable[[], dict] \| dict :81` | 6 (2) | REBUILD | seed ownership and intake form change; the net stays and becomes `cannot_generate` |
| `main/_rand_generator.py` (202) | `generate_first_level :47`, `v.get("kwargs", {}) :53`, `apply_modifiers(df, rng) :185` | 1 (1) | UPDATE | per-column generators, `call_args` |
| `main/spark_generator.py` (239) | splits key and ordinary columns `:50-72`; `map_methods :97-108` (12 old keys); `kwargs` readers `:176`, `:200-205`, `:211-212`, `:225-234` | 3 (2) | UPDATE | one engine call, flat reads through `call_args`, new map keys; net lines <= 0 |
| `file_handlers/` | writers; docstring examples with nested specs: `writer.py` 8, `_writer_batch.py` 2, `_writer_stream.py` 3 lines, run as doctests (`test_docs.py:743-770`) | 0 | KEEP code, UPDATE docstrings **changed** (was KEEP) | the doctests execute the nested form and go red at the flip |
| `examples/common_rand_specs.py` | 96 `kwargs` lines; `from_schema :104` merges `override["kwargs"]` `:184-190`; `_schema_recipe :200-236` returns nested columns; `faker_pool :101`; imports `AdvancedValidator :7,:193` and `is_declared_scalar :9,:98` | 0 | REBUILD `from_schema`, `_schema_recipe`, `faker_pool`; UPDATE the rest **changed** (was "mechanical") | `RandSpecs.from_schema(schema, overrides)` is public API whose override grammar is `kwargs`-merge; one form means overrides are flat, so the contract changes |
| `examples/advanced_rand_specs.py` | 75 `kwargs` lines | 2 (1) | UPDATE | mechanical |
| `templates/web_server_logs.py`, `cases/*.txt` | 11 and 25 nested lines; `cases/faker.py.txt:25` reads `spec["name"]["kwargs"]["distincts"]` | 1, 1 (1) | UPDATE | codemod; the one reader is retyped by hand |
| `cli.py` | `list`, `get-started`; `agent.md.txt` copied once, never overwritten (`:51`) | 1 | KEEP | the generate CLI is rc-11 |
| `rand_engine/__init__.py` | `__all__` of three names | 0 | UPDATE | `SpecValidationError` (Job 5), `RandSpec` (Job 6) |
| `rand_engine/llms.txt` | prose "method + kwargs" `:3`, `:12`; no grammar card | 0 | UPDATE | two prose lines, one generated card |
| `skills/rand-engine/SKILL.md` | method table (`Required kwargs`/`Optional kwargs` columns), 18 `"kwargs"` lines | 0 | REBUILD | table becomes a generated block |
| `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md` tables | hand tables pinned by `tests/test_docs.py:125-137`, `:320-358` (as-is had `:123-137,:309-350`; moved) | 0 | REBUILD | generated blocks; pins become drift tests |
| `docs/1_DATA_GENERATOR.md:229` | "Migration to `kwargs`" | 0 | DELETE | the nesting leaves; the "Move from 0.8 to 1.0" section is new in `docs/compatibility.md` (precedent `:46`) |
| other docs, `README.md` | 88 `"kwargs"` lines in 8 docs; README 10 (as-is said 5: rc-9 rewrote it), 3 `text` outputs `:32,:52,:75` | 0 | UPDATE | executed blocks; the README outputs are asserted equal to a run, so Job 4 re-pins them |
| `benchmarks/speed.py` | `SAMPLE_KWARGS :25` keyed by old names and `gen_*` parameter names; `column() :91`; `core(rows, **SAMPLE_KWARGS[row]) :114`; `SINK_SPEC :53` | 3 (2) | UPDATE **changed** | `:114` calls the core function with `gen_*` argument names, so flat names (`true_rate`) need `call_args`; see risk R1 for the A/B |
| `benchmarks/comparison.py` | `:235-263` nested specs | 0 | UPDATE **new** | mechanical |
| `evals/_check.py` | `documented_method :248-251` reads `e.get("kwargs")`; `SURFACES :228` holds the token `method_specs` | 11 (11, provenance and shim units; `documented_method` untouched by them) | UPDATE **new** | a reader of the column `kwargs` key: flat means `set(kwargs) <= set(column)`; the token follows the file name |
| `evals/tasks/*/tests/check.py` | `documented_method(specs, "integers", ...)` at `rand-spec-grammar/:33`, `writers-and-streaming/:30`; `spark-generator/:41`; `pk-fk-constraints/:62-64` reads `fk["kwargs"]`; `generation-methods/:37` | 0 | UPDATE **new** | graders on the old names and nesting |
| `evals/tasks/**/{solution,decoy}/solve.py`, `rand-spec-grammar/environment/spec.py`, `templates-and-examples/{instruction.md,task.toml}`, `evals/README.md` | 26 `"kwargs"` lines in 12 files; old names | 0 | UPDATE | codemod |
| `.github/workflows/pr_to_development.yml:290-291` | wheel smoke test builds a nested spec with `integers`, `floats` | 0 | UPDATE **new** | runs on every PR; red on the first push after the flip otherwise |
| `tests/test_1_advanced_validator.py` (1033, 72 `test_*`) and `tests/test_1_common_validator.py` (892, **65** `test_*`: 37 at module level, 28 in 4 classes `:19,:126,:193,:720`) | assert the text of the deleted classes | 22 closed by them | DELETE on the operator's order (Q5) | the SPEC's "37" counts only module-level functions; the map needs 137 rows |
| importers of the deleted modules | `tests/test_benchmarks.py:10,46`; `tests/test_docs.py:116-119,127,133,322,342`; `tests/integrations/test_public_api.py:442-449`; `tests/test_3_spark_generator.py:15,600`; `tests/integrations/test_eval_check.py:38` | 0 | UPDATE **new** | retarget to the engine and the catalog; the Spark-versus-NumPy parity test `:600` becomes an engine call per engine |
| other tests | `"kwargs"` key in 22 files (496 lines), also `dict(..., kwargs=dict(...))` in `tests/fixtures/f2_spark_generator_specs_right.py:117-119` and `f1_data_generator_specs_right.py`; `kwargs` as a Python variable in `test_0_*` is not the column key | — | UPDATE | codemod handles three spellings: `"kwargs":`, `kwargs=dict(`, `["kwargs"]` |
| `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, corpus fixtures, drift tests | none | — | ADD | no unit generates from the catalog; the corpus is the contract test the ruling names |

35 rows; 10 differ from the as-is review: 5 verdict changes marked **changed**, 5 units the as-is did not list marked **new**.

### 1.1 Authorities

| question | authority after | consults | deleted |
|---|---|---|---|
| which methods exist | `catalog.py` `METHOD_CATALOG` | `_py_core.METHODS` and `SparkGenerator.map_methods`, both renamed and pinned by one contract test (J5.T2) | `COMMON_METHOD_SPECS :622`, `AdvancedValidator.METHOD_SPECS :29`, `CommonValidator.METHOD_SPECS :32`, three hand tables, `SAMPLE_KWARGS` as a grammar copy |
| parameters, types, required | catalog `Param` rows | engine, `call_args`, exporters | `MethodSpec.required/optional`, `matches_type`/`type_name` |
| the call a column makes | catalog `call_args(column)` (pops `method`, maps names through `arg`, nests `parent` and `parts`) | `_rand_generator`, `spark_generator`, `benchmarks/speed.py` | five `v.get("kwargs", {})` reads (list in 1.2) |
| defaults | the NumPy `gen_*` signature, read at import | catalog, schema, docs | defaults typed by hand; Spark's differing ones live only in its overlay |
| value-domain rules | catalog `domain` data first, a named check where data cannot say it | engine, schema (data part) | the 20 `semantic` functions that data replaces |
| column keys | catalog `COLUMN_KEYS` | engine, schema | `common_validator.py:24`; the `args`/`constraints` special cases become `renamed` data |
| what an error says | `SpecValidationError.errors`, built by the engine | text rendered from them | 71 hand message lines, `raise_validation :276` |
| closed code set | `spec_validator.CODES` | exceptions test, corpus | none (new) |
| JSON Schema, TypedDicts, reference blocks | `scripts/catalog_artifacts.py` output | `RandSpec`, docs, SKILL, llms.txt | hand tables, `Dict[str, Any]`-style annotation `data_generator.py:81` |
| output Arrow type | catalog `out` | `_catalog_schema`, `from_schema`, Spark `key_field :211` | the 8 `_*_arrow_type` helpers |
| `from_schema` override grammar | `RandSpecs.from_schema` (flat overrides) | the engine validates its result | the `kwargs` merge `:184-190` |
| "documented use" of a method in an eval trial | `evals/_check.py documented_method` over the flat column | the five `check.py` | the nested read |
| seeded streams | `data_generator.py` `_column_rngs` (private) | `_rand_generator` | shared `self._rng :89`, shared `rng` in `apply_modifiers :185` |

### 1.2 Readers of the column `kwargs` key

The as-is review named two readers; `git grep -n 'kwargs' -- rand_engine` finds 15 files and the readers (code that takes a column and reads its `kwargs`, not docstrings or the `**kwargs` of `writer.options`) are these 17 sites in 11 files. The flip's owner is the task that rewrites the file.

| # | site | reads | owner |
|---|---|---|---|
| 1 | `main/_rand_generator.py:53` | call arguments | J5.T4 |
| 2 | `main/data_generator.py:244` | `arrow_types(kwargs)` for the file schema | J5.T4 |
| 3 | `main/spark_generator.py:176` | Spark ordinary dispatch | J5.T5 |
| 4 | `main/spark_generator.py:200-205` | fk `born_before`, `parent_size` pre-check | J5.T5 |
| 5 | `main/spark_generator.py:211-212` | key field Arrow type | J5.T5 |
| 6 | `main/spark_generator.py:225-234` | `pk` `**kwargs`, fk `parent`, `parent_size`, `skew`, `born_before` | J5.T5 |
| 7 | `core/_keys.py:128`, `:148` | `parent["kwargs"]`; left untouched, fed the nested form by `call_args` | none (KEEP) |
| 8 | `core/_py_core.py:39` | `templates[i]["kwargs"]`; a `gen_*` body, left untouched | none (KEEP) |
| 9 | `validators/common_validator.py:71-118,:239-263` | parameter engine, Spark width and pool | deleted, J5.T6 |
| 10 | `validators/advanced_validator.py:130,:205-211,:254-257,:282-283,:303-328,:364-397` | mixed types, complex, pk, fk | deleted, J5.T6 |
| 11 | `validators/method_specs.py:131` | `_fk_arrow_type` reads `parent["kwargs"]` | deleted, J5.T6 |
| 12 | `examples/common_rand_specs.py:184-190` | `override["kwargs"]` merge; `_schema_recipe` writes nested columns | J5.T6 |
| 13 | `cases/faker.py.txt:25` | `spec["name"]["kwargs"]["distincts"]` | J5.T7 | jr | AC63.3 | `rand_engine/examples/common_rand_specs.py`, `rand_engine/examples/advanced_rand_specs.py`, `rand_engine/templates/web_server_logs.py`, `rand_engine/cases/agent.md.txt`, `rand_engine/cases/databricks.py.txt`, `rand_engine/cases/faker.py.txt`, `rand_engine/cases/kafka.py.txt`, `rand_engine/cases/lake.py.txt`, `rand_engine/cases/test-data.py.txt`, `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py` | flatten and rename by codemod (kept in scratch); `faker.py.txt:25` read as `spec["name"]["values"]`; `transformers` key to `apply`; `common_rand_specs.py` after J5.T6 |
| 14 | `benchmarks/speed.py:91` (writes) and `:114` (reads `SAMPLE_KWARGS`) | per-method call | J5.T11 |
| 15 | `evals/_check.py:250-251` | `documented_method` | J5.T13 |
| 16 | `evals/tasks/pk-fk-constraints/tests/check.py:62-64`, `generation-methods/tests/check.py:37` | graders | J5.T13 |
| 17 | tests: `test_4_rand_specs_helpers.py:141,:261,:287`, `test_docs.py:310,:386,:404,:411,:504-505`, `test_2_data_generator_fails.py:95,:138` (asserts the word in a message) | | J5.T8 | jr | AC62.3, AC63.3 | `tests/fixtures/f1_data_generator_specs_right.py`, `tests/fixtures/f1_data_generator_specs_wrong.py`, `tests/fixtures/f1_right_specs.py`, `tests/fixtures/f2_spark_generator_specs_right.py`, `tests/test_0_np_core.py`, `tests/test_0_py_core.py`, `tests/test_0_spark_core.py`, `tests/test_2_data_generator.py`, `tests/test_2_data_generator_fails.py`, `tests/test_3_spark_generator.py`, `tests/test_4_rand_specs_helpers.py`, `tests/test_5_empty_schema.py`, `tests/test_5_file_batches_formats.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`, `tests/test_5_writer_fixture_paths.py`, `tests/test_6_stream_objects.py`, `tests/test_8_consistency.py`, `tests/test_docs.py` | codemod in three spellings (`"kwargs":`, `kwargs=dict(`, `["kwargs"]`) on column specs only, never on `gen_*` calls or Python variables named `kwargs`; asserts unchanged except the spelling; `test_spec_with_keys_is_unchanged_by_generation` (`test_8_consistency.py:446`) flattened, asserts unchanged |

Sweep for the closing check: `git grep -nE "[\"']kwargs[\"']|kwargs=dict" -- rand_engine evals benchmarks docs README.md skills .github` and over `tests`, with the listed exceptions, prints nothing at the end of Job 5.

### 1.3 The pre-mortem, hit by hit

| pre-mortem hit | answer |
|---|---|
| `rand_engine/examples` 173 nested, 191 names (wheel) | J5.T6 (`from_schema`, `faker_pool`), J5.T7 (literals, doctests); AC63.3 grep |
| `rand_engine/cases` 25 (starters copied into user projects), `agent.md.txt:14-15` | J5.T7; J6.T2 adds the `agent.md.txt` entry to `test_doc_python_blocks_execute_in_order` (`tests/test_docs.py:63-65`); `tests/test_9_cli.py` runs the runnable starters as today |
| `templates/web_server_logs.py` 11, `transformers` 5 | J5.T7; the column key becomes `apply`, the `.transformers()` method keeps its name (Q4) |
| `validators/` 173 incl. messages | deleted (J5.T6) or rebuilt (J2) |
| `main/`, `core/` 31 + 3, dispatch maps | 1.2 rows 1-8; map keys: J5.T4 (`_py_core.METHODS`), J5.T5 (Spark) |
| `file_handlers/` 13 docstring examples | J5.T7 |
| `tests/` 699 nested, 140 message asserts, 176 `seed=`; goldens `:565,:588,:595,:603`; `test_0_np_core.py:614,:698`; `test_docs.py:64,:124,:130` | J5.T8 (flatten), J5.T9 (message asserts, Q5), J4 (goldens: the dict has **19** entries, not 21; `test_legacy_normal_seeded_golden_is_unchanged` calls `NPCore` with its own rng, `:698-703`, and does not move), J6.T2 (pins become drift tests) |
| `benchmarks/` 19 | J5.T11 (`speed.py`), J5.T15 (`comparison.py`); risk R1 |
| `evals/` 27 | J5.T12-T14 |
| `docs/` 88, README 4, SKILL 18 | J5.T15 flatten; J6.T5 blocks; J7 compat table and codes; README outputs J4 |
| `llms.txt` no table | J6.T5 grammar card and the two prose lines |
| `CHANGELOG.md` history keep | J7.T3 adds `[Unreleased]` only |
| 0.8.x public names table: `SpecValidationError` not exported | J5.T3 |
| 0.8.x public names: `.transformers`, `RandSpecs.from_schema` "shape not verified" | `.transformers` unchanged; `from_schema` verified and rebuilt (row above) |
| story 1 (user reruns old code) | the engine's `renamed`/`legacy_kwargs` fix lines (J2.T7); `SpecValidationError` stays a `RandEngineError` (J5.T1); "Move from 0.8 to 1.0" with the seed note (J7.T1) |
| story 2 (an agent writes old names; `AGENTS.md` written once) | the same fix lines; `agent.md.txt` rewritten (J5.T7) and executed (J6.T2); `SKILL.md` regenerated (J6.T5) |
| story 3 (stale pages) | SPEC non-goal; the 1.0 publication answers it |
| flag: constitution Direction vs flat form | SPEC Q8 reading; no benchmark row added |
| flag: invariant 1 | closure commit (section 4) |
| flag: invariant 12 | no `gen_*` body changes: `_py_core.py:39` and `_keys.py` receive nested input from `call_args` |
| flag: Spark map needs the rename | J5.T5 |

Found beyond the pre-mortem (each a row above): `from_schema` overrides; `evals/_check.py` and five graders; `pr_to_development.yml:290`; `benchmarks/comparison.py`; `faker.py.txt:25`; the importers of the deleted modules; `llms.txt` prose.

## DAG

Waves follow the SPEC's ranking; job names are the as-is review's (Job 1 pins, Job 2 catalog and engine unwired, Job 4 seed per column, Job 5 grammar switch, Job 6 derived artifacts, Job 7 migration and error docs). Job 3 of the as-is is dissolved into Job 5 (its tasks are J5.T1 and J5.T3): the constructor change breaks 8 construction sites, so it cannot merge green on its own. A job's tasks that write disjoint files run together; Job 5 goes red inside and green at its merge.

| job | waits on | wave | W: |
|---|---|---|---|
| Job 1 | — | 1 | `tests/test_0_np_core.py`, `tests/test_0_py_core.py` |
| Job 2 | Job 1 | 2 | `rand_engine/validators/catalog.py`, `rand_engine/validators/spec_validator.py`, `tests/fixtures/f1_corpus_right.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/test_1_catalog.py`, `tests/test_1_spec_validator.py` |
| Job 4 | Job 1 | 2 | `README.md`, `rand_engine/main/_rand_generator.py`, `rand_engine/main/data_generator.py`, `tests/AGENTS.md`, `tests/fixtures/f2_seed_oracle.py`, `tests/test_1_advanced_validator.py`, `tests/test_1_common_validator.py`, `tests/test_2_data_generator.py`, `tests/test_3_advanced_rand_specs.py`, `tests/test_4_advanced_rand_specs.py`, `tests/test_4_common_rand_specs.py`, `tests/test_4_rand_specs_helpers.py`, `tests/test_5_empty_schema.py`, `tests/test_5_file_batches_formats.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`, `tests/test_6_stream_objects.py` |
| Job 5 | Job 2, Job 4 | 3 | `.github/workflows/pr_to_development.yml`, `README.md`, `_writer_batch.py`, `_writer_stream.py`, `benchmarks/comparison.py`, `benchmarks/speed.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/3_WRITING_FILES.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md`, `docs/BENCHMARKS.md`, `docs/benchmarks.json`, `docs/errors.md`, `docs/explanation.md`, `docs/getting-started.md`, `evals/README.md`, `evals/_check.py`, `evals/tasks/data-generator/tests/decoy/solve.py`, `evals/tasks/data-generator/tests/solution/solve.py`, `evals/tasks/documentation/tests/decoy/solve.py`, `evals/tasks/documentation/tests/solution/solve.py`, `evals/tasks/generation-methods/task.toml`, `evals/tasks/generation-methods/tests/check.py`, `evals/tasks/generation-methods/tests/decoy/solve.py`, `evals/tasks/generation-methods/tests/solution/solve.py`, `evals/tasks/get-started-cli/tests/decoy/solve.py`, `evals/tasks/get-started-cli/tests/solution/solve.py`, `evals/tasks/pk-fk-constraints/tests/check.py`, `evals/tasks/pk-fk-constraints/tests/decoy/solve.py`, `evals/tasks/pk-fk-constraints/tests/solution/solve.py`, `evals/tasks/public-api/tests/decoy/solve.py`, `evals/tasks/public-api/tests/solution/solve.py`, `evals/tasks/rand-spec-grammar/environment/spec.py`, `evals/tasks/rand-spec-grammar/tests/check.py`, `evals/tasks/rand-spec-grammar/tests/decoy/solve.py`, `evals/tasks/rand-spec-grammar/tests/solution/solve.py`, `evals/tasks/spark-generator/tests/check.py`, `evals/tasks/spark-generator/tests/decoy/solve.py`, `evals/tasks/spark-generator/tests/solution/solve.py`, `evals/tasks/templates-and-examples/instruction.md`, `evals/tasks/templates-and-examples/task.toml`, `evals/tasks/templates-and-examples/tests/decoy/solve.py`, `evals/tasks/templates-and-examples/tests/solution/solve.py`, `evals/tasks/writers-and-streaming/tests/check.py`, `evals/tasks/writers-and-streaming/tests/decoy/solve.py`, `evals/tasks/writers-and-streaming/tests/solution/solve.py`, `kwargs`, `rand_engine/__init__.py`, `rand_engine/cases/*.txt`, `rand_engine/core/_py_core.py`, `rand_engine/examples/advanced_rand_specs.py`, `rand_engine/examples/common_rand_specs.py`, `rand_engine/file_handlers/writer.py`, `rand_engine/main/_rand_generator.py`, `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/templates/web_server_logs.py`, `rand_engine/validators/__init__.py`, `rand_engine/validators/advanced_validator.py`, `rand_engine/validators/common_validator.py`, `rand_engine/validators/exceptions.py`, `rand_engine/validators/method_specs.py`, `skills/rand-engine/SKILL.md`, `tests/`, `tests/fixtures/*.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/integrations/test_eval_check.py`, `tests/integrations/test_eval_tasks.py`, `tests/integrations/test_public_api.py`, `tests/test_1_advanced_validator.py`, `tests/test_1_catalog.py`, `tests/test_1_common_validator.py`, `tests/test_1_spec_errors.py`, `tests/test_1_spec_validator.py`, `tests/test_benchmarks.py`, `tests/test_docs.py` |
| Job 6 | Job 5 | 4 | `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `poetry.lock`, `pyproject.toml`, `rand_engine/__init__.py`, `rand_engine/llms.txt`, `rand_engine/main/data_generator.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py`, `scripts/catalog_artifacts.py`, `skills/rand-engine/SKILL.md`, `tests/integrations/test_public_api.py`, `tests/test_docs.py` |
| Job 7 | Job 5 | 4 | `CHANGELOG.md`, `docs/compatibility.md`, `docs/errors.md` |
| Reconciliation | Job 6, Job 7 | 4 | `specs/ADRs/decisions.jsonl`, `specs/constitution.md`, `specs/memory/ARCHITECTURE.md`, `specs/memory/product/catalog.json`, `specs/backlog/BACKLOG.json`, `specs/bugs/BUGS.jsonl`, `specs/releases/0.8.2/_RELEASE.json` |

Disjoint inside a wave: Jobs 2 and 4 share no file; Jobs 6 and 7 share none (`docs/errors.md`, `docs/compatibility.md` are J7's, the two reference pages J6's). Sequencing inside shared files: `tests/test_1_catalog.py` and `test_1_spec_validator.py` (J2 then J5), `README.md` and the seeded test files, the two validator test files included (J4 then J5), `rand_engine/__init__.py` (J5 then J6), `rand_engine/main/data_generator.py` (J4, J5, then J6's one annotation), `tests/test_docs.py` (J5.T8, then J6.T2), `tests/integrations/test_public_api.py` (J5.T2, then J6.T2). Agent cap proposed: 4 tasks in flight (a proposal; the operator confirms at approval).

### Schedule and sizing

Net lines are estimates; `git diff --numstat <base>...HEAD` at each job merge measures them and the closure summary quotes them (AC68.3).

| directory | today (`wc -l`, run) | after (est) | net (est) |
|---|---|---|---|
| `rand_engine/validators/` | 1507 | ~850 (catalog ~380, engine ~330, exceptions ~130, init ~10) | -650 |
| `rand_engine/core/`, `main/` | 647, 825 | 647, ~830 | 0, ~0 (per-column generators add ~30, the intake and the net shrink) |
| `rand_engine/examples,templates,cases` | 1663 | ~1640 | -20 |
| `rand_engine/` generated: types +150 Python, schema ~250 JSON | 0 | +150 Python | +150 |
| `scripts/` | 68 | ~190 | +120 |
| `tests/` | 14700 | ~14100 if the Q5 order is given (-1925 old validator tests, +~350 corpus, +~90 seed, +~40 pins, +~150 drift, +~100 retargets) | -600 |

If the engine passes ~450 lines the catalog is carrying rules it cannot declare and the reviewer reopens that row. Without the Q5 order the net `tests/` line is about +1300 and J5.T9 splits in two (one per file).

**Job 1 — pins (green on creation; `test(J1.Tk)`)**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J1.T1 | sr | AC64.1 | `tests/test_0_np_core.py` | rng-injected `default_rng(seed)` hashes for `gen_ints`, `gen_booleans`, `gen_unix_timestamps`, `gen_distincts_prop`, and the value of `gen_constant`; ~25 lines |
| J1.T2 | sr | AC64.1 | `tests/test_0_py_core.py` | the same for `gen_distincts_map`, `gen_distincts_multi_map`, `gen_distincts_map_prop`, `gen_complex_distincts`; ~25 lines (these four are `PyCore`, tested in this file; the as-is put all nine in `test_0_np_core.py`) |

**Job 2 — catalog and engine, unwired**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J2.T1 | sr | AC59.1-59.3 | `tests/test_1_catalog.py` | RED: params equal the `gen_*` signature through `arg`; no parameter is a column key; defaults equal the signature; the Spark overlay holds only the listed differences; every entry has `out`; every flat `example` validates (the name-equals-`METHODS` clause waits for the rename, J5.T2) |
| J2.T2 | sr | AC59.1 | `rand_engine/validators/catalog.py` | `Method`/`Param`/domain types, `COLUMN_KEYS`, `is_declared_scalar`; entries `integer, float, normal, boolean, digit_string, epoch_seconds, exponential, lognormal` |
| J2.T3 | sr | AC59.1 | `rand_engine/validators/catalog.py` | entries `poisson, zipf, constant, uuid4, choice, weighted_choice, date_text`; named checks date bounds, float lattice |
| J2.T4 | sr | AC59.1, AC62.4 | `rand_engine/validators/catalog.py` | entries `choice_map, weighted_choice_map, choice_levels, compose, pk, fk`; `renamed` data; `call_args` (nests `parent` and `parts`); Spark overlay |
| J2.T5 | sr | AC60.1, AC60.2 (accept and refuse), AC61.3, AC64.4 | `tests/fixtures/f1_corpus_wrong.py`, `tests/fixtures/f1_corpus_right.py`, `tests/test_1_spec_validator.py` | RED: 36 probe specs (the audit's plus the 14 of `tests/fixtures/f1_data_generator_specs_wrong.py`) and the 21 validator-family ledger repros, each `(spec, code, column, path)`; valid specs accepted; NumPy and Spark verdicts agree except named overlay cases; `CODES` has the 17 members; two crc32-equal names give `key_rule` |
| J2.T6 | sr | AC60.1 | `rand_engine/validators/spec_validator.py` | structure, unknown, renamed, `legacy_kwargs`, missing, wrong type, did-you-mean, records |
| J2.T7 | sr | AC60.1, AC61.4 | `rand_engine/validators/spec_validator.py` | domain data, named checks, `cols`, duplicate outputs, crc32 collision, nested `parts` |
| J2.T8 | sr | AC60.1, AC60.2 | `rand_engine/validators/spec_validator.py` | pk/fk key rules, Spark overlay, `engine="spark"` |

Order: T1 and T5 together; T2, T3, T4 in turn (one file); T6, T7, T8 in turn after T4 and T5. Each ~100 lines (est; the engine bound above).

**Job 4 — seed per column**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J4.T1 | sr | AC64.2, AC64.3 | `tests/test_2_data_generator.py`, `tests/fixtures/f2_seed_oracle.py` | RED, named as ADR 0004's `measured_by`: `test_column_values_are_independent_of_other_columns`, `test_chunked_get_df_equals_one_call_for_the_thirteen_methods`, `test_poisson_and_zipf_are_not_chunk_invariant`, `test_max_rows_per_batch_files_equal_get_df`; the oracle drives `NPCore.gen_*` with the documented per-column streams |
| J4.T2 | sr | AC64.6 | `tests/test_2_data_generator.py` | `GOLDEN_SHA256` (19 entries) and the multi-column golden `:565-608` rewritten from the oracle, in a `test(J4.T2)` commit whose body names the `seed-per-column` ruling and its words |
| J4.T3 | sr | AC64.2, AC64.3 | `rand_engine/main/data_generator.py`, `rand_engine/main/_rand_generator.py` | per-column generator pairs, modifier stream, signatures; net lines <= 0 |
| J4.T4 | sr | AC64.6, AC67.5 | `README.md`, `tests/test_1_advanced_validator.py`, `tests/test_1_common_validator.py`, `tests/test_3_advanced_rand_specs.py`, `tests/test_4_advanced_rand_specs.py`, `tests/test_4_common_rand_specs.py`, `tests/test_4_rand_specs_helpers.py`, `tests/test_5_empty_schema.py`, `tests/test_5_file_batches_formats.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`, `tests/test_6_stream_objects.py` | re-pin each test red after J4.T3 from the oracle (a file green after T3 is not touched), the two validator files included (seeded literals at `test_1_common_validator.py:692-696`, `test_1_advanced_validator.py:973,:985,:1021`; J5.T9 deletes or rewrites them later); re-record the three README `text` blocks from a run; each commit names the ruling |
| J4.T5 | jr | AC64.6 | `tests/AGENTS.md` | only on ruling R8, option (a): line 18 of "Golden seeded outputs" reads "the job merge that changes generation output carries the rewritten golden, its body stating why"; a `docs(law)` commit |

`tests/AGENTS.md:18` says the commit that changes generation output rewrites the golden in the same commit; `worktrees/AGENTS.md` §2 step 1 refuses an implementation commit that touches `tests/`, and AC64.6 cannot amend repo law. Job 4 is not dispatched before ruling R8 (PLAN section 5): T1-T4 are option (b), the golden a `test(...)` commit (T2) before the implementation (T3), the job merge the unit that goes green; T5 is option (a), the law amended. A file outside the W: list that is red after T3 stops the job; the main thread amends this PLAN, nothing is edited silently. `tests/test_8_consistency.py` is not in W: (AC64.5).

**Job 5 — grammar switch (red inside, green at the job merge)**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J5.T1 | sr | AC61.1-61.5 | `tests/test_1_spec_errors.py` | RED: export, subclass, six fields, `CODES` membership, `fix` and `did_you_mean`, one ASCII line per error |
| J5.T2 | sr | AC59.1 (names), AC60.2 (generates), AC60.3, AC62.1, AC63.1, AC63.2 | `tests/test_1_catalog.py`, `tests/test_1_spec_validator.py`, `tests/integrations/test_public_api.py` | RED: names equal `METHODS` keys plus `pk`, `fk`, Spark keys equal the Spark subset; flat generates on both engines; every old name refused with `renamed` (table-driven over the SPEC's rename table, not "29"); the valid corpus generates; the 1-row net gives `cannot_generate` |
| J5.T3 | jr | AC61.1-61.5 | `rand_engine/validators/exceptions.py`, `rand_engine/__init__.py` | `SpecValidationError(errors)` with `.errors` and one-line text, doctests flat; the export; ~40 lines |
| J5.T4 | sr | AC60.4, AC62.1-62.4, AC63.2 | `rand_engine/main/data_generator.py`, `rand_engine/main/_rand_generator.py`, `rand_engine/core/_py_core.py`, `rand_engine/validators/__init__.py` | one engine call; `call_args`; `_catalog_schema` reads `out`; the net raises `cannot_generate`; `METHODS` keys renamed; docstrings flat; net lines <= 0 |
| J5.T5 | sr | AC60.4, AC63.2 | `rand_engine/main/spark_generator.py` | one engine call with the overlay; map keys; the readers 3-6 of 1.2; `key_field` reads `out`; net lines <= 0 |
| J5.T6 | sr | AC59.4, AC60.4, AC61.6 | `rand_engine/validators/method_specs.py`, `rand_engine/validators/common_validator.py`, `rand_engine/validators/advanced_validator.py`, `rand_engine/examples/common_rand_specs.py` | delete the first three files (the banner goes with them); `from_schema` takes flat overrides and raises records (non-dict schema, overrides or override: `not_a_dict`; duplicate fields: `duplicate_output`; override naming a missing field: `unknown_key`; no recipe and no `method`: `missing_method`); `_schema_recipe` and `faker_pool` return flat columns |
| J5.T7 | jr | AC63.3 | `rand_engine/examples/common_rand_specs.py` (after T6), `rand_engine/examples/advanced_rand_specs.py`, `rand_engine/templates/web_server_logs.py`, `rand_engine/cases/*.txt`, `rand_engine/file_handlers/writer.py`, `_writer_batch.py`, `_writer_stream.py` | flatten and rename by codemod (kept in scratch); `faker.py.txt:25` read as `spec["name"]["values"]`; `transformers` key to `apply` |
| J5.T8 | jr | AC62.3, AC63.3 | every `tests/` file with a column `kwargs` or an old name that T1, T2, T9, T10, T12 do not own, `tests/fixtures/*.py`, `tests/test_docs.py` | codemod in three spellings; asserts unchanged except the spelling; `test_spec_with_keys_is_unchanged_by_generation` (`test_8_consistency.py:446`) flattened, asserts unchanged |
| J5.T9 | sr | AC60.5 | `tests/test_1_advanced_validator.py`, `tests/test_1_common_validator.py`, `tests/fixtures/f1_corpus_wrong.py`, `tests/test_1_spec_validator.py` | on the operator's order: delete both files in a `test(J5.T9)` commit whose body maps every one of the 137 `test_*` (72 and 65) to its corpus case, adding corpus cases for any without one; without the order: rewrite both to assert codes (two tasks, one per file) |
| J5.T10 | jr | AC59.1 | `tests/test_benchmarks.py` | import and inventory test (`:10,:46`) retarget to the catalog, `test(J5.T10)` |
| J5.T11 | sr | AC63.3 | `benchmarks/speed.py` | `SAMPLE_KWARGS` flat with new names, `column()` flat, `core(...)` through `call_args`, `SINK_SPEC`, `PK` |
| J5.T12 | sr | AC63.3 | `tests/integrations/test_eval_check.py`, `tests/integrations/test_eval_tasks.py` | RED: `documented_method` over a flat column; the `SURFACES` token |
| J5.T13 | sr | AC63.3 | `evals/_check.py`, `evals/tasks/rand-spec-grammar/tests/check.py`, `evals/tasks/writers-and-streaming/tests/check.py`, `evals/tasks/spark-generator/tests/check.py`, `evals/tasks/pk-fk-constraints/tests/check.py`, `evals/tasks/generation-methods/tests/check.py` | graders read the flat column and the new names |
| J5.T14 | jr | AC63.3 | `evals/tasks/data-generator/tests/solution/solve.py`, `evals/tasks/documentation/tests/solution/solve.py`, `evals/tasks/generation-methods/tests/solution/solve.py`, `evals/tasks/get-started-cli/tests/solution/solve.py`, `evals/tasks/pk-fk-constraints/tests/solution/solve.py`, `evals/tasks/public-api/tests/solution/solve.py`, `evals/tasks/rand-spec-grammar/tests/solution/solve.py`, `evals/tasks/spark-generator/tests/solution/solve.py`, `evals/tasks/templates-and-examples/tests/solution/solve.py`, `evals/tasks/writers-and-streaming/tests/solution/solve.py`, `evals/tasks/data-generator/tests/decoy/solve.py`, `evals/tasks/documentation/tests/decoy/solve.py`, `evals/tasks/generation-methods/tests/decoy/solve.py`, `evals/tasks/get-started-cli/tests/decoy/solve.py`, `evals/tasks/pk-fk-constraints/tests/decoy/solve.py`, `evals/tasks/public-api/tests/decoy/solve.py`, `evals/tasks/rand-spec-grammar/tests/decoy/solve.py`, `evals/tasks/spark-generator/tests/decoy/solve.py`, `evals/tasks/templates-and-examples/tests/decoy/solve.py`, `evals/tasks/writers-and-streaming/tests/decoy/solve.py`, `evals/tasks/rand-spec-grammar/environment/spec.py`, `evals/tasks/templates-and-examples/instruction.md`, `evals/tasks/templates-and-examples/task.toml`, `evals/tasks/generation-methods/task.toml`, `evals/README.md` | codemod |
| J5.T15 | jr | AC63.3, AC67.4 | `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/3_WRITING_FILES.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md`, `docs/errors.md`, `docs/explanation.md`, `docs/getting-started.md`, `README.md`, `skills/rand-engine/SKILL.md`, `benchmarks/comparison.py`, `.github/workflows/pr_to_development.yml` | codemod; delete "Migration to `kwargs`" (`1_DATA_GENERATOR.md:229`); `docs/errors.md` and the two reference pages keep their tables for J6 and J7 |
| J5.T16 | jr | AC59.1 | `docs/benchmarks.json`, `docs/BENCHMARKS.md` | rename the 13 method names in the committed artifact's row keys and table labels (`test_committed_benchmark_artifact_has_every_inventory_row_at_1m_and_10m`, `test_benchmarks.py:343`, goes red at the rename otherwise); numbers and commits untouched, a `note` key and a `docs/BENCHMARKS.md` line say the keys were renamed without a new measurement; needs ruling R7, option (a) |

Order inside Job 5 (disjoint files run together): first T1 and T2; then T3, T4, T5 and T6 (T6 deletes what T4 and T5 stop importing); then T7, T8, T9, T10, T11, T12, T14, T15, T16; T13 after T12. Net lines of T4, T5, T6 together are negative (est -700 in `rand_engine/`). A shape-6 implementation commit never touches `tests/` (T10, T12 are `test(...)` commits).

**Job 6 — derived artifacts**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J6.T1 | jr | AC66.2 | `pyproject.toml`, `poetry.lock` | `jsonschema` in `[tool.poetry.group.test.dependencies]` only, `poetry lock` re-recorded; the wheel `Requires-Dist` test stays green (this task needs network; if the sandbox has none it reports, and the main thread runs it) |
| J6.T2 | sr | AC65.1, AC65.2, AC66.1-66.3, AC67.1, AC67.2 | `tests/test_docs.py`, `tests/integrations/test_public_api.py` | RED: drift tests (types, schema, marker blocks), `RandSpec` export and keys, the schema against `jsonschema` on the corpus subset, wheel resource read, one `agent.md.txt` entry in `test_doc_python_blocks_execute_in_order`; the old pin tests `:125-137,:320-358` removed in the same commit because the blocks replace them, the commit body naming each |
| J6.T3 | sr | AC66.1 | `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json` | schema generator; draft 2020-12, one `if/then` per method; ~100 lines (est) |
| J6.T4 | sr | AC65.1-65.3 | `scripts/catalog_artifacts.py`, `rand_engine/randspec_types.py`, `rand_engine/__init__.py`, `rand_engine/main/data_generator.py` | `TypedDict` generator, `RandSpec` export, the annotation at `:81`; ~70 lines (est) |
| J6.T5 | sr | AC67.1 | `scripts/catalog_artifacts.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt` | the marker-block generator (the as-is assigned no task to it), the three tables as blocks, the llms.txt card and its two prose lines |

Order: T1 and T2 together; T3, T4, T5 in turn (one script file).

**Job 7 — migration and error docs**

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J7.T1 | jr | AC67.3 | `docs/compatibility.md` | "Move from 0.8 to 1.0": every row of the rename table, the flat rewrite, one `.errors` example, the one-time seed change and what stays |
| J7.T2 | jr | AC67.4, AC66.2 | `docs/errors.md` | the 17 codes, `SpecValidationError` imported from `rand_engine`, what the schema cannot express |
| J7.T3 | jr | AC67.4 | `CHANGELOG.md` | `[Unreleased]`, one bullet per FR |

## 2. Gates

The job gate is the repo's `verify:` line, unchanged; no preflight, matrix, readiness script or review round is added. Each implementer's Done-when is that line plus the test directories the job reaches: Job 1 `tests/test_0_*`; Job 2 `tests/test_1_catalog.py` and `test_1_spec_validator.py`; Job 4 `tests/test_2_*`, `test_8_consistency.py`, `test_docs.py`; Job 5 the whole suite; Job 6 `test_docs.py`, `integrations/`; Job 7 `test_docs.py`. Cost: the suite is expected to shrink (1925 lines of text-assert tests leave, 5 pin and 3 hand-table tests become drift tests); the implementer measures the `verify:` duration before Job 5 and after Job 6 and reports both numbers with their source (SPEC goal). The drift tests run inside the existing `pytest tests/`; no CI job is added.

### Risks

| risk | control |
|---|---|
| R1. CI A/B at the break: `benchmarks/speed.py` runs one spec on the head and the base tree; the 0.8.2 base refuses the flat spec | the harness already degrades: a base that raises marks the row `absent` (`speed.py:304`), `compare` ignores rows with no base (`:200-203`), and `plan_keys` records renamed rows "added in head"/"deleted in head" (`:240-246`); the A/B is therefore silent for those rows once, at the rc-10 merge, and the next candidate's base carries the new names. Not a gate change; named so the reviewer does not read it as a regression |
| R2. ADR 0003's `measured_by` names tests this rc moves: `tests/test_1_common_validator.py -k refuses_correlated_methods_on_spark` (`:228`, Q5-conditioned), `test_validator_tables_match_engine_maps_and_signatures` (`test_1_advanced_validator.py:684`), `test_benchmark_inventory_covers_every_numpy_catalog_method` (`test_benchmarks.py:45`) | a `chore(adrs): repair 0003 measured_by` commit in the reconcile (law: in-place repair is allowed there); the counterparts are the corpus Spark cases and J5.T10 |
| R3. `CHANGELOG.md` and `tests/test_docs.py` are shared with the open `changelog-082-date-predates-the-release` | its fix lands in its own lane; `WT sync` rebases the rc; Job 5.T8, J6.T2 and J7.T3 rebase over it |
| R4. `setuptools-ghsa-xmj3-open-on-master` (CRITICAL): the alert is on master's `poetry.lock` and `benchmarks/comparison-requirements.txt`; the work branch already pins `setuptools` at 84.1.0 or above (`pyproject.toml:52`, `benchmarks/comparison-requirements.txt:5`, `c2a02bd`), so no rc-10 file touches the pin and no lane can close the alert before master takes the work branch | owner: the main thread. The record cannot resolve now: `resolve` needs a `fix(bugs): <id>` or `refactor(bugs): <id>` commit (`specs/bugs/AGENTS.md:26`) and `c2a02bd` is a `chore`; the alert closes only at the promote. rc-10 closing is not the ship; the refusal of an open bug is `release.py ship` (`specs/bugs/AGENTS.md:24`), which needs the operator's verbatim authorization of this exact id. Asked at approval (R4, section 5) and repeated in the closure report |
| R5. The corpus is the contract: a ledger repro written against the old messages may not translate to a code | J2.T5 records a repro with no code as a finding to the main thread, never drops it |
| R6. `poetry lock` for `jsonschema` needs network | J6.T1 states it |
| R7. `docs/benchmarks.json` is a CI-recorded artifact keyed by the old method names (commit `7d7f772`, runner `GitHub Actions 1000042455`), and `tests/test_benchmarks.py:343-349` (named in ADR 0003's `measured_by`) asserts its row keys equal `SAMPLE_KWARGS`; the rename makes it red, and a new artifact exists only after a CI run on a pushed head | RULING NEEDED at approval (section 5). Option (a), recommended: J5.T16 renames the 13 row keys and table labels, numbers and commits untouched, and records the rename in `docs/BENCHMARKS.md` and a `note` key of the JSON ("keys renamed in rc-10 from the record of 7d7f772; not re-measured; the next CI run replaces this file"), the assert unchanged. Option (b), let the next CI run replace the file: the assert stays red until then and `verify:` runs it, so rc-10 cannot merge without loosening that assert, which only the operator orders |

## 3. Acceptance map

| AC | owner task | check |
|---|---|---|
| AC59.1-59.3 | J2.T1 (RED), J2.T2-T4; names clause J5.T2; benchmark inventory J5.T10, J5.T16 | `tests/test_1_catalog.py`, `tests/test_benchmarks.py` |
| AC59.4 | J5.T6 | `git grep -n "METHOD_SPECS\|COMMON_METHOD_SPECS\|_arrow_type" -- rand_engine` prints nothing |
| AC60.1, AC60.2, AC61.3, AC64.4 | J2.T5 (RED), J2.T6-T8; generates clause J5.T2 | corpus tests |
| AC60.3 | J5.T2 (RED), J5.T4 | the net test |
| AC60.4 | J5.T4, J5.T5, J5.T6 | grep and a read |
| AC60.5 | J5.T9 | commit body map; Q5 |
| AC61.1-61.5 | J5.T1 (RED), J5.T3 | `tests/test_1_spec_errors.py` |
| AC61.6 | J5.T6 | `git grep -nE "raise_validation|❌" -- rand_engine` prints nothing |
| AC62.1-62.4 | J5.T2 (RED), J5.T4, J5.T5, J5.T8 | public API test, consistency test |
| AC63.1, AC63.2 | J5.T2 (RED), J2.T4, J5.T4, J5.T5 | table-driven test |
| AC63.3 | J5.T7, T8, T11, T13-T15 | per-directory greps of 1.2 and the old-name grep over the same directories |
| AC64.1 | J1.T1, J1.T2 | pins |
| AC64.2, AC64.3 | J4.T1 (RED), J4.T3 | the four named tests |
| AC64.5 | none | `tests/test_8_consistency.py` unchanged in the diff |
| AC64.6 | J4.T2, J4.T4 | oracle-derived hashes |
| AC65.1-65.3 | J6.T2 (RED), J6.T4 | drift and export tests; grep |
| AC66.1-66.3 | J6.T1, J6.T2 (RED), J6.T3 | drift, `jsonschema`, wheel resource |
| AC67.1, AC67.2 | J6.T2 (RED), J6.T5 | drift and execute tests |
| AC67.3, AC67.4 | J7.T1-T3, J5.T15 | read and grep |
| AC67.5 | J4.T4 | README assert unchanged |
| AC68.1-68.3 | Reconciliation | section 4 |

## 4. Reconciliation (the rc's last commits, `RC-FLOW.md` step 4)

`dd-product-engineer`, in order: (1) `release.py phase CLOSURE`; (2) `chore(adrs): repair 0003 measured_by` for R2; (3) constitution invariants 1 and 4 get the SPEC's revised wording (AC68.2), after the operator's approval of the SPEC; (4) ADR 0004 gets the status the operator ruled, written by the main thread, never by a role agent; (5) the memory pass from the final diff (AC68.1): the atoms `rand-spec-grammar`, `data-generator`, `generation-methods`, `public-api`, `spark-generator`, `templates-and-examples`, `documentation`, and four the SPEC omits that name the old grammar or the seed (`get-started-cli`, `agent-eval`, `benchmarks`, `pk-fk-constraints`, `writers-and-streaming`; `git grep` over `specs/memory/product` finds old names or the validators in 11 atoms) and `ARCHITECTURE.md` (7 hits, `## Structure` and `## Tech Stack` naming `jsonschema`), then `catalog generate`; (6) backlog exits for the six fully carried entries, `randspec-json-schema-generate-cli` stays; (7) the closure summary quotes `git diff --numstat d9fae4a..HEAD -- . ':!specs'` per directory and the two `verify:` durations.

## 5. Where this PLAN and the SPEC differ

Each is for the product engineer to settle in the SPEC; this PLAN does not edit it.

- AC60.5 (`SPEC.md:94`) counts 37 `test_*` in `tests/test_1_common_validator.py`; the file has 65 (37 at module level, 28 in the classes at `:19,:126,:193,:720`). The map has 137 rows.
- AC59.1 (`SPEC.md:81`) says the catalog names equal `_py_core.METHODS` keys; the keys are the old names (`core/_py_core.py:71-91`), so the file is an UPDATE the SPEC does not list (Replaces, §3). `gen_complex_distincts` reads `templates[i]["kwargs"]` (`:39`), so Q3 (`SPEC.md:71`) must also say the catalog translates `parts`, not only `fk` `parent`.
- FR62 and Replaces omit `RandSpecs.from_schema(schema, overrides)` (`examples/common_rand_specs.py:104,:184-190`; `docs/5_RECIPES.md` 4 hits, `tests/test_4_rand_specs_helpers.py` 37 hits): its override grammar merges `kwargs`, so one form changes a public signature's contract. This PLAN rules overrides flat, and its argument errors take existing codes (J5.T6); the closed set stays 17.
- AC63.3 (`SPEC.md:122`) omits `rand_engine/llms.txt`, `rand_engine/file_handlers/`, `rand_engine/main/`, `rand_engine/validators/exceptions.py` docstrings, `benchmarks/comparison.py`, `.github/workflows/pr_to_development.yml:290-291` and `tests/`.
- FR63 and Replaces omit `evals/_check.py:248-251` (`documented_method` reads the column `kwargs`) and `:228` (the token `method_specs`; `tests/integrations/test_eval_check.py:38` pins it), and five graders in `evals/tasks/*/tests/check.py`.
- AC60.2 (`SPEC.md:91`) says every valid corpus spec "is accepted and generates"; generating needs the wired engine, so the accept half is a Job 2 test and the generate half a Job 5 test.
- AC64.1 (`SPEC.md:165`) names `tests/test_0_np_core.py` for all nine pins; four methods are `PyCore` and their tests are in `tests/test_0_py_core.py`.
- AC68.1 (`SPEC.md:205`) lists 7 atoms; 5 more name the old grammar or the seed (section 4). FR68 omits the ADR 0003 `measured_by` repair (R2).
- `tests/AGENTS.md` "Golden seeded outputs" (the golden changes in the commit that changes the output) and `worktrees/AGENTS.md` §2 step 1 (a task commit touching `tests/` is a test commit) cannot both hold per task; AC64.6's two commits settle it (Job 4 note).
- FR59-FR63 and Replaces omit the committed benchmark artifact (`docs/benchmarks.json`, `docs/BENCHMARKS.md`): `tests/test_benchmarks.py:343-349` equals its row keys to `SAMPLE_KWARGS`, which the rename changes (R7).
- SPEC §3 and FR67 name no task for the marker-block generator; Job 6 adds J6.T5. AC66.2 puts `jsonschema` in the lock; no task of the as-is wrote the manifest line, so J6.T1 does (new dependency enters only through a task whose `W:` names it).
- `docs/benchmarks.json` (R7), `tests/AGENTS.md:18` (R8) and the `setuptools` authorization (R4) are not in SPEC §6, which is the product engineer's to extend; this PLAN carries them below until it does.

### Asked of the operator beyond SPEC §6

One call with SPEC §6:

- R4. Authorize `setuptools-ghsa-xmj3-open-on-master` by exact id for `release.py ship`; it stays open until master takes the work branch's pin, and rc-10 closes with it open.
- R7. The committed benchmark artifact: (a) rename its keys with a provenance note (recommended), or (b) loosen `tests/test_benchmarks.py:343-349`, since it is red until the next CI run otherwise.
- R8. The golden rule: (a) amend `tests/AGENTS.md:18` to the job merge (J4.T5), or (b) rule that the `test(J4.T2)` commit plus the implementation under one job merge satisfy it. Job 4 waits on this answer.
