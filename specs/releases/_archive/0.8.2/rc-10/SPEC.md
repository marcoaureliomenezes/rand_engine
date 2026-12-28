# SPEC — Release: 0.8.2, candidate 10 (contract core: one catalog, structured errors, the flat form and the renames, a seed per column, types and the JSON Schema)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-08
**Origin:** backlog:randspec-catalog-validation,structured-spec-errors,randspec-rename-table,seed-per-column,randspec-types,randspec-flat-columns,randspec-json-schema-generate-cli

- Sources: the grill record `.dadaia/reports/rand-engine/2026-12-08T143329Z-main-thread-grill-rc10-contract-core.md`; the as-is review `.dadaia/reports/rand-engine/2026-12-06-dd-sw-engineer-sr-090-rc1-asis.md` (same pick, working name "0.9.0 rc-1"); the pre-mortem `.dadaia/reports/rand-engine/2026-12-06-dd-researcher-090-rc1-premortem.md`; the main thread's rulings of 2026-12-08. Code anchors are read at `bde99e5`, this tree's code HEAD.
- The operator's quotes are cited from the picked backlog entries' `provenance`, the surviving record of the 2026-10-24 and 2026-10-31 answers (their handoffs were reaped by TTL).
- `randspec-json-schema-generate-cli` enters for its JSON Schema half only; its `generate` CLI half stays open for rc-11.
- rc-10 owns FR59–FR68.

### Vehicle

- Operator order of 2026-12-08, verbatim: "temos muita até a versão 1.0.0 eu não vou ficar deplyoando versão não idiota. É ruim para os usuários. faremos tudo e publciaremos a porra da versão 1.09.0" (read as 1.0.0). Nothing is published or tagged before 1.0.0.
- Agent default, unruled: the "0.9.0" work lands as further candidates of the live release 0.8.2 on `feature/0.8.2`; this is rc-10. User-facing text names 1.0 as the version that carries the break ("Move from 0.8 to 1.0"); `pyproject.toml` stays `0.8.2`; CHANGELOG entries go under the existing `## [Unreleased]`.

## Bug window review

Prior candidate: rc-9. Window `git log 1ce4125..HEAD -- specs/bugs`: five bugs registered and resolved; open: the older `setuptools-ghsa-xmj3-open-on-master` (§5). No fix sits on a unit this candidate REBUILDs or DELETEs (the writers take docstring edits only, J5.T7).

| bug | fix | pattern hit | verdict | why |
|---|---|---|---|---|
| `codeql-flags-discovery-surface-substring` | `d279ab7` REBUILD, `evals/tasks/discovery/tests/check.py` +1/−1 | none | KEEP | the substring test becomes the next line's `re.search` idiom; labels unchanged |
| `eval-sandbox-refused-on-hosted-runner` | `95f7248` test, `3640517` REBUILD, `.github/workflows/eval.yml` +1/−5 | an assert the fix changed; deleted functionality | KEEP | both carry the operator's order of 2026-12-06, quoted in each commit: "Quarentena e publicar hoje (Recommended)"; naming `ubuntu-24.04` fixes the cause; the pin moves when that image retires |
| `changelog-082-date-predates-the-release` | `98562e9` test, `febcdbd` REBUILD, `CHANGELOG.md` and `docs/compatibility.md` +1/−1 each | an assert the fix changed | KEEP | the replaced assert pinned a 0.8.2 release day the operator's order of 2026-12-08, quoted in the commit, abolished |
| `save-numfiles-onto-symlinked-folder-raises-raw-oserror`, `stream-overwrite-onto-folder-with-subfolder-raises-raw-oserror` | `135cae1`, `e37e23e` tests (added only), `bde99e5` REBUILD, `writer.py` +11, two writers +1/−1 | none | KEEP | two one-shape deleters (`rmtree`, `os.remove`) collapse into one `FileWriter._remove`; no assert changed |

## 1. Problem

- Every method is described by hand at least four times: the validator catalog (`rand_engine/validators/method_specs.py:400-620`, rules as hand `semantic` functions at `:141-345`), the PyCore map `METHODS` (`core/_py_core.py:71-91`), the Spark map (`main/spark_generator.py:97-110`) and the `gen_*` signatures. Defaults and value domains diverge between the NumPy and Spark validators (as-is §0, run).
- Two validator classes (452 and 287 lines) repeat one intake; 22 ledger bugs carry a validator component; `method_specs.py` took 12 REBUILD commits.
- `SpecValidationError` is one text with an 80-`=` banner and emoji lines, not importable from `rand_engine`.
- A column nests its arguments under `kwargs`. A flat column is refused, one line per key, as "unknown column key 'min'" plus the accepted-key list; nothing says `min` belongs under `kwargs` (run at `bde99e5`). Names confuse: `distincts` is a method, a parameter and a key inside `distincts_prop`; `transformers` names a per-value column key and a whole-frame generator method; `int_zfilled` and `dates` return text.
- One random stream is shared by all columns in column order (`main/data_generator.py:89`): inserting or reordering a column changes the others, and 1×1000 rows differ from 10×100 rows for 14 of 15 ordinary methods (backlog `seed-per-column`, measured at 0.8.1).
- A spec is a bare `dict` (`main/data_generator.py:81`); no JSON Schema exists.

## 2. Measurable goals

- One catalog: `git grep -n "METHOD_SPECS\|COMMON_METHOD_SPECS" -- rand_engine` prints nothing; `advanced_validator.py`, `common_validator.py` and `method_specs.py` are gone.
- Net Python lines under `rand_engine/validators/` are below 1507 at the candidate's end (`wc -l`); the as-is estimate of about 850 is an expectation, not a promise.
- Every corpus spec gets the same accept or refuse from the engine on NumPy and through the Spark overlay, except the overlay's named differences.
- `python -m pytest -q -p no:cacheprovider tests/` passes; no test or assert is removed or skipped except under the operator's Q5 order (AC60.5).
- The suite's measured duration after Job 6 is reported against the one before Job 5.

### Wave ranking

The PLAN's DAG, wave by wave:

| wave | jobs | FRs |
|---|---|---|
| 1 — law, skills and dev loop | Job 1: `gen_*` pins before any dispatch change | FR64 (AC64.1) |
| 2 — shared foundation | Job 2: catalog and engine, unwired; Job 4: the seed contract | FR59, FR60 (accept half), FR64 |
| 3 — features and bugs | Job 5: the grammar switch — names, structured errors, flat form, renames, the generate half | FR59, FR60, FR61, FR62, FR63 |
| 4 — promote-facing | Job 6: types, JSON Schema, generated blocks; Job 7: migration and error docs; the reconcile | FR65, FR66, FR67, FR68 |

## 3. Non-goals

- Out, by candidate: the `generate` CLI and dataset fk references (rc-11); fractional weights, native datetime, nullable fk, decimals, dates performance (rc-12); memory budget, hardware study, stream rate (rc-13); docs restructure and benchmark page (rc-14).
- Chunk invariance for `poisson`, `zipf` and the four correlated methods: when `fractional-weights-alias-sampler` (rc-12) rebuilds the alias draw, it draws once per row so the guarantee can grow.
- Out, unowned: the writer `mode()` value set and overwrite scope (intake records 236, 237).
- `integers` default `int_type` differs per engine (`int32` NumPy, `int64` Spark); the catalog states both and unifies nothing (rc-12).
- Spark gets nothing new: its dispatch map takes the renames only. No Spark seed (ADR 0003).
- No `gen_*`, `SparkCore` or `core/_keys.py` body changes (constitution invariant 12; Q1, Q3); `_py_core.METHODS` changes its keys only.
- No docs-site copy of the schema, no public schema function (Q7), no README version line.

## 4. Requirements

Decisions, each an agent default but Q8 (ruled by the operator, §6):

- **Q1.** Parameter renames ride the catalog's `arg` map; `gen_*` and `SparkCore` are untouched — invariant 12 and the goldens stay untouched.
- **Q2.** `dates` becomes `date_text`; `date` and `timestamp` stay free for the native types — one rename, no second break.
- **Q3.** The catalog's `call_args` hands `core/` the nested form it reads today: the flat fk `parent` and each flat `compose` part become `{'method', 'kwargs'}` for `core/_keys.py:128,148` and `gen_complex_distincts` (`core/_py_core.py:39`), both untouched — fk values stay byte-identical; the fk form is replaced in rc-11.
- **Q4.** Column key `transformers` becomes `apply`; the method `.transformers()` keeps its name.
- **Q6.** The schema is tested with `jsonschema` in the pyproject `test` group only, never runtime; the lock gains it.
- **Q7.** The schema ships as the wheel resource `rand_engine/randspec.schema.json`; no new public function.
- **Q8.** No new benchmark row: a renamed method keeps its 1M and 10M row under its new name (operator, 2026-12-08, §6 item 3).
- **Q9.** `RandSpecs.from_schema(schema, overrides)` takes flat overrides, like the column — one form.

### FR59 — One declared catalog is the grammar (REBUILD `method_specs.py` as `validators/catalog.py`)

Operator's words (`randspec-catalog-validation`): "Catálogo declarativo + rede (Recomendado)".

- AC59.1 (unit, the catalog contract test): the catalog's method names equal the keys of the PyCore map `_py_core.METHODS`, renamed to the new names, plus `pk`, `fk`, and the Spark map's names equal its Spark-enabled subset; each method's parameters equal its `gen_*` signature names through `arg`; every entry declares `out`; every entry's flat `example` validates on each engine it names.
- AC59.2 (unit, same test): no parameter name of any method is a column key (`method`, `cols`, `apply`, `null_rate`, `anomaly_rate`, `anomaly_values`).
- AC59.3 (unit, same test): every NumPy default equals the `gen_*` signature's default; the Spark overlay holds only the as-is §3 differences (`int_type` default `int64`, `uint64` refused, width `<= 2**53`, `length <= 15`, the pool probe, `engines`).
- AC59.4 (no test; a grep): the 10 Arrow-type helpers (`method_specs.py:65-131`), `COMMON_METHOD_SPECS`, `AdvancedValidator.METHOD_SPECS` and `CommonValidator.METHOD_SPECS` are gone; `_catalog_schema` and the Spark key fields read `out`.

### FR60 — One validation engine, a conformance corpus and the 1-row net

Operator's words: "Catálogo declarativo + rede (Recomendado)".

- AC60.1 (unit, `tests/test_1_spec_validator.py` over the corpus fixtures): each wrong spec — the 36 probe specs (the audit's probes and the 14 of `tests/fixtures/f1_data_generator_specs_wrong.py`) and the 21 validator-family ledger repros (as-is §0) — raises `SpecValidationError` whose records carry the case's expected `code`, `column` and `path`; no case asserts message text.
- AC60.2 (unit, same file), two halves. Accept (Job 2): every valid corpus spec is accepted, and each corpus spec gets the same accept or refuse with `engine="spark"`, except a case the overlay names, which asserts its overlay code. Generate (Job 5): every valid corpus spec generates on `DataGenerator`, and on `SparkGenerator` when its methods are Spark-enabled.
- AC60.3 (unit): a spec the catalog accepts but that cannot generate one row is refused at construction with code `cannot_generate` naming the column (the net of `data_generator.py:104-116`, kept).
- AC60.4 (no test; a grep and a read): `DataGenerator` and `SparkGenerator` each call the engine once; `advanced_validator.py` and `common_validator.py` are deleted; `validators/__init__.py` exports the engine entry only.
- AC60.5 (no test; the commit body), **the operator's order (Q5, §6 item 2)**: `tests/test_1_advanced_validator.py` and `tests/test_1_common_validator.py` leave only in a commit whose body maps every `test_*` of both files (72 and 65; 137 rows) to its corpus counterpart; a test without one blocks the removal until its corpus case exists.

### FR61 — Structured spec errors (REBUILD `SpecValidationError`)

Operator's words (`structured-spec-errors`): "Erros estruturados (Recomendado)".

- AC61.1 (unit, `tests/test_1_spec_errors.py`): `from rand_engine import SpecValidationError` works and is the class of `rand_engine.validators.exceptions`; it subclasses `RandEngineError`, so `except RandEngineError` still catches it.
- AC61.2 (unit, same file): `.errors` is a list of dicts, each with exactly the keys `column`, `path`, `code`, `message`, `fix`, `did_you_mean`; `column` is `None` only for `not_a_dict` and `empty_spec`.
- AC61.3 (unit, same file): every `code` raised by the corpus belongs to the closed set `not_a_dict, empty_spec, missing_method, unknown_method, unknown_key, unknown_param, renamed, legacy_kwargs, missing_param, wrong_type, out_of_domain, cols_required, cols_count, duplicate_output, key_rule, apply_invalid, cannot_generate` (the `apply_invalid` row of the rename table), held as one constant; the test pins the constant's members.
- AC61.4 (unit, same file): `fix` is a non-empty string for `renamed` and `legacy_kwargs`; for `unknown_method`, `unknown_key` and `unknown_param`, `did_you_mean` is the match of the stdlib `difflib.get_close_matches(name, known, n=1)` at its default cutoff, else `None`.
- AC61.5 (unit, same file): for ASCII names, `str(error)` has one line per record, no `=` run of 10 or more and no non-ASCII character; the assert reads structure, never wording.
- AC61.6 (no test; a grep): the banner `raise_validation` and every `❌` line are gone from `rand_engine/`.

### FR62 — The flat column form, one form only

Operator's words (`randspec-flat-columns`, ruling 3, 2026-12-06): "Plana, forma única (Recommended)".

- AC62.1 (integration, `tests/integrations/test_public_api.py`): `{'age': {'method': 'integer', 'min': 18, 'max': 80}}` generates on `DataGenerator`, and on `SparkGenerator` for a Spark-enabled method.
- AC62.2 (unit, the corpus and `tests/test_4_rand_specs_helpers.py`): a column carrying `kwargs` is refused with code `legacy_kwargs` and a `fix` that is the same column spelled flat, old names already renamed; no alias, no deprecation window. `RandSpecs.from_schema` overrides are flat (Q9): `{'id': {'max': 9}}` sets `max` of the recipe's column, and its argument errors raise records with existing codes (PLAN J5.T6).
- AC62.3 (unit, `tests/test_8_consistency.py` `test_spec_with_keys_is_unchanged_by_generation`, spec flattened, asserts unchanged): the spec and every nested dict a caller passed are unchanged by construction and generation (invariant 2).
- AC62.4 (unit, the catalog test): a nested spec inside a flat column (`fk` `parent`, `compose` `parts[i]`) is itself flat; `fk` values for the same seed equal the 0.8.2 values (Q3; AC64.5).

### FR63 — One name per concept, renamed once, no alias

Operator's words (`randspec-rename-table`): "Renomear na 0.9.0, sem apelido (Recomendado)", and the 2026-10-31 summary "Confirmo tudo (Recomendado)".

- AC63.1 (unit, table-driven over every old name of the table below): each old method name, old parameter name and old column key is refused with code `renamed`, its `fix` holding the exact new spelling; `kwargs` is answered by `legacy_kwargs` (AC62.2).
- AC63.2 (unit, the catalog test): no old name of the table is accepted anywhere in the grammar; the keys of `_py_core.METHODS` and `SparkGenerator.map_methods` are the new method names.
- AC63.3 (a grep the PLAN names per directory; the eval reader also by `tests/integrations/test_eval_check.py`): no old method name, old parameter name, `kwargs` or `transformers` column key remains in `rand_engine/` (examples, templates, cases, `llms.txt`, the `file_handlers/` and `main/` docstrings, the `validators/exceptions.py` docstrings), `docs/`, `README.md`, `skills/`, `benchmarks/speed.py`, `benchmarks/comparison.py`, `evals/` (the reader `evals/_check.py` `documented_method` and its `SURFACES` token, the five graders `evals/tasks/*/tests/check.py`), the wheel smoke lines of `.github/workflows/pr_to_development.yml` and `tests/`; excepted are `CHANGELOG.md` history, the compatibility table's "old" column and the corpus's `renamed`/`legacy_kwargs` cases.

#### The rename table (operator, 2026-12-08, §6 item 1)

Flat form: a column is `{'method': 'integer', 'min': 18, 'max': 80}`; `kwargs` leaves; one form, no alias.

| today | after | note |
|---|---|---|
| method `integers` | `integer` | singular, one rule |
| `int_zfilled` | `digit_string` | returns text, the name must not say int |
| `floats` | `float` | |
| `floats_normal` | `normal` | |
| `booleans` | `boolean` | |
| `distincts` | `choice` | |
| `distincts_prop` | `weighted_choice` | |
| `unix_timestamps` | `epoch_seconds` | integer result; `timestamp`/`date` stay free for the native types (rc-12) |
| `dates` | `date_text` | text under a text name (Q2) |
| `distincts_map` | `choice_map` | |
| `distincts_map_prop` | `weighted_choice_map` | |
| `distincts_multi_map` | `choice_levels` | |
| `complex_distincts` | `compose` | method and its `pattern` param no longer share a role |
| `exponential`, `lognormal`, `poisson`, `zipf`, `constant`, `uuid4`, `pk`, `fk` | unchanged | no confusion cited |
| param `distincts` (5 shapes) | `values` (choice), `weights` (weighted_choice), `map` (the three map methods) | one name per shape |
| `true_prob` | `true_rate` | beside `null_rate`, `anomaly_rate` |
| `lam` (poisson) | `mean` | it is the mean |
| `a` (zipf) | `exponent` | |
| `replacement` | `slot` | |
| `templates` | `parts` | |
| `date_format`, `start`, `end`, `min`, `max`, `int_type`, `length`, `decimals`, `mean`, `std`, `scale`, `value`, `pattern`, `style`, `step`, `domain`, `key`, `format`, `skew`, `born_before`, `parent`, `parent_size` | unchanged | `parent`/`parent_size` leave in rc-11 with the old fk form |
| column key `kwargs` | removed | flat form |
| column key `transformers` | `apply` | per-value; the generator method `.transformers()` (whole frame) keeps its name (Q4) |
| column keys `method`, `cols`, `null_rate`, `anomaly_rate`, `anomaly_values` | unchanged | |
| error code for an invalid `apply` value (AC61.3) | `apply_invalid` | codes freeze at 1.0 and name the key the user wrote; the alternative `transformer_invalid` names the old key |

Collision proof (as-is §4): after the rename the parameter set and the key set `method cols apply null_rate anomaly_rate anomaly_values` share no name; AC59.2 keeps it so.

### FR64 — The seed contract: one generator per column (REBUILD `DataGenerator` rng ownership)

Operator's words (`seed-per-column`): "Um gerador por coluna (Recomendado)".

What changes: `root = SeedSequence(seed)`; each column's sequence is `SeedSequence([root.entropy, zlib.crc32(key)])`, keyed by its spec key (never a `cols` output name), spawned into one stream per draw kind — values, null mask, anomaly mask, anomaly pick — so no interleaving of draws depends on the batch size. If J4.T1's RED test shows the pick draw is not prefix-stable across batch sizes, the implementation draws one pick per row and uses it at the hits. The streams live on the `DataGenerator` and persist across `get_df`, stream and writer calls. Every seeded NumPy value, null and anomaly, writer and `stream_dict` output included, changes once.
Agent default, design, under the operator's words above and not the ruling itself: the spec key as the stream key, and several streams per column; ADR 0004's acceptance is their gate.
What does not change: `pk` and `fk` values (ADR 0002; `core/_keys.py`, `_key_seed` keeps `generate_state(1)` of the root); unseeded output; Spark entirely (ADR 0003); every direct `NPCore.gen_*(rng=...)` call; `constant`.
ADR 0004 (seed contract, proposed) records this contract; its `measured_by` names AC64.2 and AC64.3's tests and method set; the operator rules it at this candidate's closure (AC68.3).

- AC64.1 (unit, green on creation, before any dispatch change): `gen_*` goldens with an injected `default_rng(seed)` exist for `integers, booleans, unix_timestamps, distincts_prop` and the value of `constant` in `tests/test_0_np_core.py`, and for `distincts_map, distincts_multi_map, distincts_map_prop, complex_distincts` in `tests/test_0_py_core.py`; no existing assert of either file changes (`test_legacy_normal_seeded_golden_is_unchanged` included).
- AC64.2 (unit, `tests/test_2_data_generator.py`): for a seeded spec, a column's values are equal when another column is appended, inserted before it, or the columns are reordered; adding `null_rate` to column A leaves A's non-null values at their positions and every other column unchanged.
- AC64.3 (unit, same file): for exactly `integer, digit_string, float, normal, boolean, choice, weighted_choice, epoch_seconds, date_text, exponential, lognormal, constant, uuid4`, and for a column carrying `null_rate` and `anomaly_rate`, ten `get_df` calls of 100 rows on one generator equal one call of 1000 rows on a fresh generator with the same seed, and `maxRowsPerBatch` files read back equal `get_df`. Outside the guarantee, named in ADR 0004 and the docs (AC67.3), never asserted (a test that pins a limitation turns red when the limitation is fixed): `poisson` and `zipf` (the alias sampler draws twice per call, `core/_np_core.py:54-68`; zipf's tail draws a data-dependent count, `:208-209`) and the four correlated methods.
- AC64.4 (unit, the corpus): two column names sharing a `crc32` are refused with code `key_rule`.
- AC64.5 (unit, `tests/test_8_consistency.py`): every `pk`/`fk` head and seed pin passes with its assert lines and pinned literals unchanged; the file's specs change only by the flat spelling (AC62.3).
- AC64.6 (unit; `test(...)` commits naming the ruling `seed-per-column` and its words): `GOLDEN_SHA256`, the multi-column golden (`tests/test_2_data_generator.py:565-608`) and the seeded literals of `test_4_*`, `test_5_*`, `test_6_*` are rewritten once, from an oracle that drives `NPCore.gen_*` with the documented per-column streams, never from the implementation's own output. `tests/AGENTS.md:18` cannot hold under `worktrees/AGENTS.md` §2 step 1, so J4.T5 rewrites it: the job merge that changes generation output carries the golden rewrite, in a `test(...)` commit whose body states why.

Constitution revisions by this SPEC (the wording lands in `specs/constitution.md` at the reconcile, AC68.2):

- Invariant 1, revised: "The public import surface is `DataGenerator`, `SparkGenerator`, `RandSpecs`, `RandSpec` and `SpecValidationError`; it changes only through an approved release, under semantic versioning."
- Invariant 4, revised: "Seeded generation is reproducible. In `DataGenerator`, each column draws from its own streams, derived from the seed and the column's key, so adding, removing or reordering other columns leaves its values unchanged, and for the methods ADR 0004 names its values, nulls and anomalies do not depend on how rows are split into batches. A `pk` value depends on its parameters and the row index only, never on the seed; an `fk` value on its parameters, the seed, its column name and the row index. Any change to seed behaviour revises this contract in an approved SPEC first."

### FR65 — `RandSpec` types generated from the catalog

Operator's words (`randspec-types`): "Tipos gerados do catálogo (Recomendado)".

- AC65.1 (unit, the drift test in `tests/test_docs.py`): the committed `rand_engine/randspec_types.py` equals the output of `scripts/catalog_artifacts.py` run on the tree.
- AC65.2 (integration, `tests/integrations/test_public_api.py`): `from rand_engine import RandSpec` works; each method's `TypedDict` keys equal its catalog parameters plus the column keys; method names are a `Literal`; importing `rand_engine` imports nothing outside the stdlib and the runtime dependencies.
- AC65.3 (no test; a grep): `DataGenerator.__init__`'s `random_spec` annotation (`data_generator.py:81`, today `Callable[[], dict] | dict`) names `RandSpec` in place of `dict`.

### FR66 — The RandSpec JSON Schema, generated, in the wheel (schema half of `randspec-json-schema-generate-cli`)

Operator's words: "JSON Schema + `generate` (Recomendado)"; this candidate carries the schema only.

- AC66.1 (unit, drift): the committed `rand_engine/randspec.schema.json` equals the generator's output; it declares draft 2020-12, one `if method const then properties` per method over the flat column, `additionalProperties: false`.
- AC66.2 (unit, `jsonschema`, Q6): the schema accepts every valid corpus spec, and on the wrong specs whose code data can express (every code of AC61.3 up to `wrong_type`, and `out_of_domain` from a declared min, max or enum) its verdict equals the engine's; `docs/errors.md` says cross-parameter relations and named checks are outside it.
- AC66.3 (integration): `importlib.resources.files("rand_engine") / "randspec.schema.json"` reads and parses from the installed package.

### FR67 — Docs, starters, skill and the migration path on the new grammar

- AC67.1 (unit, drift tests replacing `tests/test_docs.py:125-137,320-358`): the method tables of `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md` and `skills/rand-engine/SKILL.md` are marker blocks equal to the generator's output; `rand_engine/llms.txt` carries one generated grammar card.
- AC67.2 (unit, `test_doc_python_blocks_execute_in_order` plus one parametrize entry for `rand_engine/cases/agent.md.txt`): every `python` block of the docs, `SKILL.md` and the agent starter runs on the new grammar.
- AC67.3 (no test; a read): `docs/compatibility.md` has a section "Move from 0.8 to 1.0", after the 0.7-to-0.8 precedent (`:46`): every row of the rename table, the flat rewrite, one `.errors` example, the one-time change of every seeded value with what stays (`pk`, `fk`, Spark), and the chunk-invariance guarantee with the methods outside it (AC64.3).
- AC67.4 (no test; a grep): `docs/1_DATA_GENERATOR.md` "Migration to `kwargs`" (`:229`) is gone; `docs/errors.md` lists the closed code set and imports `SpecValidationError` from `rand_engine`; `CHANGELOG.md` `[Unreleased]` names the break, each FR in one bullet.
- AC67.5 (unit, rc-9's AC55.2 assert, unchanged: each README `text` block equals the stdout of its `python` block): the README examples are flat (AC63.3's grep), and their `text` blocks are re-recorded from a run on this tree.

### FR68 — Closure

- AC68.1 (closure memory pass, `pe`): `release.py memory` records the pass; all twelve product atoms — `rand-spec-grammar`, `data-generator`, `generation-methods`, `spark-generator`, `public-api`, `templates-and-examples`, `documentation`, `get-started-cli`, `writers-and-streaming`, `pk-fk-constraints`, `agent-eval`, `benchmarks` — and `ARCHITECTURE.md` (`## Structure`; `## Tech Stack` names `jsonschema`, test group) are reconciled from the diff.
- AC68.2 (no test; a diff read): `specs/constitution.md` invariants 1 and 4 read the revised wording of FR64.
- AC68.3 (no test; a read of `specs/ADRs/decisions.jsonl` and the summary): ADR 0003's `measured_by` is repaired in place to the tests that replace those this candidate moves (PLAN R2); ADR 0004 carries the status the operator rules at this closure, once its `measured_by` tests exist (Job 4) — backlog `seed-per-column`: "the operator accepts it at that rc's closure"; backlog exits for the six fully carried entries, `randspec-json-schema-generate-cli` stays active; the summary quotes net lines under `rand_engine/validators/` and `tests/`.

## Replaces

- The rules-as-code catalog of `method_specs.py` (hand `semantic` functions, 10 Arrow-type helpers) → declared catalog data (FR59). Consumers: `tests/test_docs.py` imports `METHOD_CATALOG`.
- `AdvancedValidator` and `CommonValidator` → one engine (FR60). Consumers: their two test files (Q5), the importers of PLAN §1.
- The banner text, the emoji lines and the 71 hand messages of `SpecValidationError` → `.errors` records rendered one line each (FR61).
- The nested `kwargs` form → the flat form (FR62), the `kwargs`-merge override grammar of `RandSpecs.from_schema` included (`examples/common_rand_specs.py:184-190`). Consumers: about 1,165 lines (as-is §1.1).
- Every old name of the rename table → its new name, no alias (FR63). Consumers: the keys of `_py_core.METHODS` and `SparkGenerator.map_methods`; the eval reader `evals/_check.py` (`documented_method`, the `SURFACES` token) and the five graders `evals/tasks/*/tests/check.py`; the row keys of the committed `docs/benchmarks.json` and the labels of `docs/BENCHMARKS.md`, renamed with their numbers, commits and provenance kept and a note that the keys were renamed without a new measurement (J5.T16; `tests/test_benchmarks.py:343-349` unchanged).
- One random stream shared by all columns in column order, and the shared modifier stream → per-column streams, one per draw kind (FR64). Consumers: every seeded golden and literal through `DataGenerator`, the README printed outputs; `tests/AGENTS.md:18` (J4.T5).
- The bare `dict` spec annotation of `DataGenerator` → `RandSpec` (FR65).
- The hand method tables of two docs pages and `SKILL.md`, and their pin tests → generated marker blocks and drift tests (FR67).
- The "Migration to `kwargs`" section of `docs/1_DATA_GENERATOR.md` → the "Move from 0.8 to 1.0" section (FR67).

## 5. Constraints and risks

| risk | control |
|---|---|
| The grammar cannot change in two steps (one form, no alias) | the switch is one job, red inside, green at its merge (Job 5) |
| Goldens re-blessed from the code under test | AC64.6 oracle; AC64.1 pins land first and survive |
| fk or pk values move | Q3 translation; AC64.5 pins unchanged |
| The engine re-grows the rules the catalog should declare | an engine past ~450 lines reopens the catalog row at review |
| An agent's 0.8 `AGENTS.md` survives an upgrade (`cli.py:51`) | `legacy_kwargs`/`renamed` fixes carry the new spelling |
| The agent eval grades on names | `evals/**` moves with the codemod (AC63.3) |
| `setuptools-ghsa-xmj3-open-on-master` (CRITICAL) is open on the default branch only; the work branch already pins the fixed version | the default branch is untouched until the 1.0.0 publication (operator order, 2026-12-08), so the bug closes at that promote; owner: the main thread |

## 6. Operator rulings at approval

2026-12-08, one call, four answers (verbatim):

1. The rename table (FR63), error code `apply_invalid`: "Aprovar a tabela (Recommended)".
2. Q5, deleting `tests/test_1_advanced_validator.py` and `tests/test_1_common_validator.py`: "Remover com o mapa (Recommended)" — they leave only after a map in which each of the 137 tests names its corpus counterpart; a test without one blocks the removal.
3. Q8, `specs/constitution.md:25` applied to a renamed method or a parameter moved beside `method`: "Renomear não é novo (Recommended)" — every renamed method keeps its 1M and 10M row under its new name; no row is added.
4. SPEC and PLAN: "Aprovar SPEC e PLAN (Recommended)" — 6 jobs, 39 tasks, up to 4 agents in parallel.

## 7. Rulings during implementation

The requirements above stay as approved (`specs/releases/AGENTS.md` §2: a candidate is never amended); each line below states what was delivered where a ruling made during implementation moved it. Reasons: the grill record `.dadaia/reports/rand-engine/2026-12-08T143329Z-main-thread-grill-rc10-contract-core.md`, under each ruling's id. Dates: git dates of the commits naming each ruling (the record heads M29-M37 "2026-12-09").

Operator, 2026-12-08, one call, three answers (verbatim):

13. Keys 0.8 accepted and ignored (`anomaly_values` on a key or correlated column, `null_rate` in a `compose` part, `cols` on an ordinary Spark column, `anomaly_values` and `apply` on Spark): "Recusar com erro (Recommended)". The engine refuses each.
14. A number parameter that is `inf` or `nan`: "Recusar sempre (Recommended)". Every one is refused, `out_of_domain`.
15. The column name: "Só texto ou inteiro (Recommended)". A spec key is a `str` or an `int` (a `bool` is not), else `wrong_type`.

Main thread, 2026-12-08, agent rulings:

- M13 (FR64, AC64.4): the bytes hashed for a spec key are its UTF-8 text for a `str`, else the byte `0xFF` then the UTF-8 text of `str(key)`; one function decides the streams and the `key_rule` collision.
- M15: a rule refuses only for a reason the generator acts on, a SPEC line or a ledger row, with one decider; the Spark pool rule is 0.8's, whole; a positive `anomaly_rate` without `anomaly_values` is `missing_param`; an anomaly value's dtype fit is the 1-row net's (`cannot_generate`); `apply` is accepted on `fk`, refused on `pk`; `born_before` takes any mapping.
- AC64.4 on Spark (M15, intake record 295): the crc32 collision is judged on NumPy only; Spark has no per-column stream.
- M16: the `legacy_kwargs` fix is flat all the way down (an fk `parent`, each `compose` part); a `method` key in `born_before` is refused; `fk` is a key method.
- Rename table, two rows the FR63 table lacks: column key `args` -> the parameters by name, spec-level `constraints` -> `pk` and `fk` columns, each refused `renamed`; a column named `args` or `transformers` with no `method` is `missing_method`.
- M17: on Spark two spec keys with the same text are `duplicate_output`; `SparkGenerator` names each column `str(key)`.
- M18: the public API tests assert a 0.8 validation text as the record's code and path.
- M19, narrowed by M25: a number beyond float64 is `out_of_domain` on a parameter whose value becomes a float; the four `born_before` fields are exact.
- M20: Job 5's closing grep excepts the internal nested call form and the legacy detection (`core/_keys.py`, `core/_py_core.py`, `validators/catalog.py`, `validators/spec_validator.py`, the corpus, the `tests/test_1_*` contract files).
- M26: AC60.5's map was re-read: each assert of the deleted files beyond a verdict (names, values, dtypes, counts) lives again as a literal assert, and the generate test asserts the frame's column names; the 1-row net writes its record through the engine's recorder, keeping the spec key.
- M27: on Spark `cols` is refused on every column, `unknown_param` at `<col>.cols`, its `fix` naming `DataGenerator`.
- M28, as corrected: `.errors` holds one record per (column, path, code), the first; the column is compared with its type, so `1` and `"1"` keep one record each.
- M29 (AC66.2): the schema states only the column grammar the catalog holds as data; the subset compared with the engine is derived from the catalog on the value, not from the code.
- M30 (AC65.2): `RandSpec` is the fifth export; the reference page documents the callable exports.
- M33 (AC67.1): `Method.summary`, one line per method, is the one source of the `Produces` cell and of the grammar card's line.
- M34 (Q6): the four CI test legs install `jsonschema` by pip beside `pytest`.
- M35 (AC67.1): a generated cell says only what the library accepts: `constant` `value` is a scalar; a default is printed unless writing it on the example gets a record at that parameter (`pk` `domain` and `key` print none).
- M36 (FR65): `RandSpec` is `Mapping[Any, <the union of the method TypedDicts>]` and a dict parameter is bare `dict`; the key rule stays a runtime refusal. AC65.3 as delivered: the annotation names `RandSpec` beside `dict`, not in place of it: `Callable[[], RandSpec] | RandSpec | Callable[[], dict] | dict` (`rand_engine/main/data_generator.py:81`).
- M37 (AC67.1, AC66.2): every catalog method is named once in the generated tables of `docs/1_DATA_GENERATOR.md`, `SKILL.md` and the `llms.txt` card, with the catalog's required and optional names; the schema accepts `apply: []` wherever the library takes `apply`.
