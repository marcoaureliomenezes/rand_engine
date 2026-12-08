# SPEC — Release: 0.8.2, candidate 10 (contract core: one catalog, structured errors, the flat form and the renames, a seed per column, types and the JSON Schema)

**Status:** Draft
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-08
**Origin:** backlog:randspec-catalog-validation,structured-spec-errors,randspec-rename-table,seed-per-column,randspec-types,randspec-flat-columns,randspec-json-schema-generate-cli

- Sources: the main thread's pre-SPEC grill record `.dadaia/reports/rand-engine/2026-12-08T143329Z-main-thread-grill-rc10-contract-core.md`; the as-is review `.dadaia/reports/rand-engine/2026-12-06-dd-sw-engineer-sr-090-rc1-asis.md` (written for this same pick under the working name "0.9.0 rc-1"); the pre-mortem `.dadaia/reports/rand-engine/2026-12-06-dd-researcher-090-rc1-premortem.md`. Every `path:line` is an anchor at `1ce4125` or `d9fae4a`; the PLAN re-greps each one.
- `randspec-json-schema-generate-cli` enters for its JSON Schema half only. Its `generate` CLI half stays in the entry, which stays open for rc-11; this candidate does not exit it.
- FR numbers continue the release: rc-10 owns FR59–FR68.

### Vehicle

- Operator order of 2026-12-08, verbatim: "temos muita até a versão 1.0.0 eu não vou ficar deplyoando versão não idiota. É ruim para os usuários. faremos tudo e publciaremos a porra da versão 1.09.0" (the main thread reads "1.09.0" as 1.0.0). Nothing is published or tagged before 1.0.0; no 0.9.0 release exists.
- Decision, agent default, unruled: the work the backlog calls "0.9.0" lands as further candidates of the live release 0.8.2 on `feature/0.8.2`; this candidate is rc-10.
- Decision, agent default, unruled: user-facing text names 1.0 as the version that carries the break ("Move from 0.8 to 1.0"); `pyproject.toml` stays `0.8.2` until the 1.0 candidate; the CHANGELOG section is `[Unreleased]`.

## Bug window review

Prior candidate: rc-9. Its window review judged `sqlite-overwrite-leaks-database-error` KEEP. rc-9's window (`git log 1ce4125..d9fae4a -- specs/bugs`) registers three bugs and resolves one. Open: `setuptools-ghsa-xmj3-open-on-master` (CRITICAL, older), `eval-sandbox-refused-on-hosted-runner` (HIGH), `changelog-082-date-predates-the-release` (LOW). No bug in the window sits on a unit this candidate REBUILDs or DELETEs; `CHANGELOG.md` and `tests/test_docs.py` are shared with the open changelog bug (see §5).

| bug | fix | pattern hit | verdict | why |
|---|---|---|---|---|
| `codeql-flags-discovery-surface-substring` (resolved) | `d279ab7` `refactor(bugs)` REBUILD, `evals/tasks/discovery/tests/check.py` +1/−1 | none | KEEP | the substring test becomes the `re.search` idiom of the next line; every label is unchanged; no branch, no flag, no test touched. The record's `fix_sha` `c91a514` is a pre-rebase copy of the same diff, not on the work branch |
| `eval-sandbox-refused-on-hosted-runner` (open; fix landed, resolve pending) | `95f7248` `test(...)`, `3640517` `refactor(bugs)` REBUILD, `.github/workflows/eval.yml` +1/−5 | an assert the fix changed; deleted functionality | KEEP, provisional until resolved | both hits carry the operator's order of 2026-12-06, quoted in each commit: "Quarentena e publicar hoje (Recommended)" removes the `pull_request` trigger and rewrites its test; the root cause (the trials job ran on `ubuntu-latest`, which moved past the image its sandbox step was written for) is fixed by naming `ubuntu-24.04`; ceiling: the pin moves when that image retires |

## 1. Problem

- Every method is described by hand at least four times: the validator catalog (`rand_engine/validators/method_specs.py:400-620`, rules as 20 hand `semantic` functions at `:141-345`), the NumPy map (`core/_py_core.py:71-91`), the Spark map (`main/spark_generator.py:97-110`) and the `gen_*` signatures. Names are pinned; defaults and value domains still diverge: `{'a': {'method': 'integers', 'kwargs': {'min': 0, 'max': 3000000000}}}` gets 1 error from the NumPy validator and 0 from the Spark one, and the reverse with `int_type: 'uint64'` (as-is §0, run).
- Two validator classes (`advanced_validator.py` 452 lines, `common_validator.py` 287) repeat one intake; 22 ledger bugs carry a validator component, and `method_specs.py` took 12 REBUILD commits and still takes child bugs.
- `SpecValidationError` is one text with an 80-`=` banner and emoji lines, built from 71 hand-written message lines; it is not importable from `rand_engine`, so neither code nor an agent can read which column failed and why.
- A column nests its arguments under `kwargs`; a flat column is refused as "unknown column key 'min'" with no hint. Names confuse: `distincts` is a method, a parameter and a key inside `distincts_prop`; `transformers` names a per-value column key and a whole-frame generator method; `int_zfilled` and `dates` return text.
- One random stream is shared by all columns in column order (`main/data_generator.py:89`): inserting or reordering a column changes the others, and 1×1000 rows differ from 10×100 rows for 14 of 15 ordinary methods (backlog `seed-per-column`, measured at 0.8.1).
- A spec is typed as a bare `dict` (`main/data_generator.py:81`); no JSON Schema exists, so an IDE or an agent cannot check a spec before running it.

## 2. Measurable goals

- One catalog: `git grep -n "METHOD_SPECS\|COMMON_METHOD_SPECS" -- rand_engine` prints nothing; `advanced_validator.py`, `common_validator.py` and `method_specs.py` are gone.
- `rand_engine/validators/` shrinks: net Python lines under it are below 1507 at the candidate's end (`wc -l`); the as-is estimate is about 850, an expectation, not a promise.
- Every corpus spec gets the same accept or refuse from the engine on NumPy and through the Spark overlay, except the overlay's named differences.
- `python -m pytest -q -p no:cacheprovider tests/` passes; no test or assert is removed or skipped except under the operator's Q5 order (AC60.5).
- The default suite's measured duration after Job 5 and Job 6 is reported against the one before Job 5 (as-is §6, gate cost: the suite is expected to shrink).

### Wave ranking

| wave | scope | FRs |
|---|---|---|
| 1 — law, skills and dev loop | constitution invariants 1 and 4 revised; ADR 0004 proposed; seed pins before any dispatch change | FR64 (pins), FR68 |
| 2 — shared foundation | the catalog, the engine, structured errors, the seed contract | FR59, FR60, FR61, FR64 |
| 3 — features and bugs | the flat form and the renames switch on; types; JSON Schema | FR62, FR63, FR65, FR66 |
| 4 — promote-facing | generated reference blocks, starters, skill, migration section, CHANGELOG; closure | FR67, FR68 |

## 3. Non-goals

The scope edge, as the grill record states it:

- Out, by candidate: the `generate` CLI and dataset fk references (rc-11); fractional weights, native datetime, nullable fk, decimals, dates performance (rc-12); memory budget, hardware study, stream rate (rc-13); docs restructure and benchmark page (rc-14).
- Out, unowned by any entry: the writer `mode()` value set and overwrite scope (intake records 236, 237) wait for the operator's ordering of the intake.
- `integers` default `int_type` differs per engine (`int32` NumPy, `int64` Spark); the catalog states both and unifies nothing (rc-12).
- Spark gets nothing new: its dispatch map takes the renames only. No Spark seed (ADR 0003).
- No `gen_*`, `SparkCore` or `core/_keys.py` body changes (constitution invariant 12; decisions Q1, Q3).
- No docs-site copy of the schema and no public schema function (decision Q7); no README version line (the 1.0 publication answers stale PyPI pages, pre-mortem story 3).

## 4. Requirements

Decisions, each "agent default, unruled" (grill record, open questions):

- **Q1.** Parameter renames ride the catalog's `arg` map; `gen_*` and `SparkCore` are untouched — reason: invariant 12 and the goldens stay untouched.
- **Q2.** `dates` becomes `date_text`; `date` and `timestamp` stay free for the native types — reason: one rename, no second break.
- **Q3.** The catalog translates the flat fk `parent` to the internal nested form; `core/_keys.py` is untouched — reason: fk values stay byte-identical; the fk form is replaced in rc-11.
- **Q4.** Column key `transformers` becomes `apply`; the generator method `.transformers()` keeps its name — reason: fewer consumers, the method API does not move.
- **Q6.** The schema is tested with `jsonschema` in the pyproject `test` group only, never runtime — reason: a schema claim needs an independent validator; a hand checker would test itself. It is not in `poetry.lock` today (`d9fae4a`), so the lock gains it and `ARCHITECTURE.md` `## Tech Stack` names it at closure.
- **Q7.** The schema ships as the wheel resource `rand_engine/randspec.schema.json`; no new public function; the docs-site copy waits for the publication — reason: offline and agent use need it in the wheel.
- **Q8.** No new benchmark row — reason: the rename and the flat form add no generation path; the existing rows carry the new names at 1M and 10M. **The reading the operator sees:** the constitution's Direction line "No new method or key lands without a benchmark row at 1M and 10M rows" (`specs/constitution.md:25`) is read as "a new generation path"; a method or key that is a renamed spelling of one that already has its row, and a parameter that moves from inside `kwargs` to beside `method`, is not new. The per-column generator cost shows in the existing multi-column row (`SINK_SPEC`) at 1M and 10M in the CI A/B. This reading interprets an operator Direction line, so the operator rules it at approval (§6 item 5; pre-mortem §6 asks for that ruling).

### FR59 — One declared catalog is the grammar (REBUILD `method_specs.py` as `validators/catalog.py`)

Operator's words (`randspec-catalog-validation`): "Catálogo declarativo + rede (Recomendado)".

- AC59.1 (unit, the catalog contract test): the catalog's method names equal `_py_core.METHODS` keys plus `pk`, `fk`, and the Spark map's names equal its Spark-enabled subset; each method's parameters equal its `gen_*` signature names through `arg`; every entry declares `out`; every entry's flat `example` validates on each engine it names.
- AC59.2 (unit, same test): no parameter name of any method is a column key (`method`, `cols`, `apply`, `null_rate`, `anomaly_rate`, `anomaly_values`).
- AC59.3 (unit, same test): every NumPy default the catalog reports equals the `gen_*` signature's default; the Spark overlay holds only the differences the as-is §3 lists (`int_type` default `int64`, `uint64` refused, width `<= 2**53`, `length <= 15`, the pool probe, `engines`).
- AC59.4 (no test; a grep): the 8 `_*_arrow_type` helpers, `COMMON_METHOD_SPECS`, `AdvancedValidator.METHOD_SPECS` and `CommonValidator.METHOD_SPECS` are gone; `_catalog_schema` and the Spark key fields read `out`.

### FR60 — One validation engine, a conformance corpus and the 1-row net

Operator's words: "Catálogo declarativo + rede (Recomendado)".

- AC60.1 (unit, `tests/test_1_spec_validator.py` over the corpus fixtures): each wrong spec — the 36 probe specs (the audit's probes and the 14 of `tests/fixtures/f1_data_generator_specs_wrong.py`) and the 21 validator-family ledger repros (as-is §0) — raises `SpecValidationError` whose records carry the case's expected `code`, `column` and `path`; no case asserts message text.
- AC60.2 (unit, same file): every valid corpus spec is accepted and generates; each corpus spec gets the same accept or refuse with `engine="spark"`, except a case the overlay names, which asserts its overlay code.
- AC60.3 (unit): a spec the catalog accepts but that cannot generate one row is refused at construction with code `cannot_generate` naming the column (the net of `data_generator.py:104-116`, kept).
- AC60.4 (no test; a grep and a read): `DataGenerator` and `SparkGenerator` each call the engine once; `advanced_validator.py` and `common_validator.py` are deleted; `validators/__init__.py` exports the engine entry only.
- AC60.5 (no test; the commit body), **conditioned on the operator's order (Q5)**: `tests/test_1_advanced_validator.py` and `tests/test_1_common_validator.py` leave only if the operator orders it, and only in a commit whose body carries a case-to-corpus map in which every `test_*` of both files (72 and 65 functions at `d9fae4a`, the 65 being 37 at module level and 28 in four classes; 137 rows) names its corpus counterpart; a case with no counterpart is a finding, never a silent drop. Without the order, both files stay and are rewritten to assert codes.

### FR61 — Structured spec errors (REBUILD `SpecValidationError`)

Operator's words (`structured-spec-errors`): "Erros estruturados (Recomendado)".

- AC61.1 (unit, `tests/test_1_spec_errors.py`): `from rand_engine import SpecValidationError` works and is the class of `rand_engine.validators.exceptions`; it is a subclass of `RandEngineError`, so `except RandEngineError` still catches it (pre-mortem story 1).
- AC61.2 (unit, same file): `.errors` is a list of dicts, each with exactly the keys `column`, `path`, `code`, `message`, `fix`, `did_you_mean`; `column` is `None` only for `not_a_dict` and `empty_spec`.
- AC61.3 (unit, same file): every `code` raised by the corpus belongs to the closed set `not_a_dict, empty_spec, missing_method, unknown_method, unknown_key, unknown_param, renamed, legacy_kwargs, missing_param, wrong_type, out_of_domain, cols_required, cols_count, duplicate_output, key_rule, transformer_invalid, cannot_generate`, held as one constant; the test pins the constant's members.
- AC61.4 (unit, same file): `fix` is a non-empty string for `renamed` and `legacy_kwargs`; `did_you_mean` names the nearest known name for `unknown_method`, `unknown_key` and `unknown_param` when one is within the engine's distance, else `None`.
- AC61.5 (unit, same file): for a spec with ASCII names, `str(error)` has one line per record and holds no `=` run of 10 or more and no character outside ASCII; the assert reads structure (line count, character class), never wording.
- AC61.6 (no test; a grep): the banner `raise_validation` and every `❌` line are gone from `rand_engine/`.

### FR62 — The flat column form, one form only

Operator's words (`randspec-flat-columns`, ruling 3, 2026-12-06): "Plana, forma única (Recommended)".

- AC62.1 (integration, `tests/integrations/test_public_api.py`): `{'age': {'method': 'integer', 'min': 18, 'max': 80}}` generates on `DataGenerator`, and on `SparkGenerator` for a Spark-enabled method.
- AC62.2 (unit, the corpus): a column carrying `kwargs` is refused with code `legacy_kwargs` and a `fix` that is the same column spelled flat, with old names already renamed; no alias, no deprecation window.
- AC62.3 (unit, `tests/test_8_consistency.py` `test_spec_with_keys_is_unchanged_by_generation`, its spec flattened, its asserts unchanged): the spec dict and every nested dict a caller passed are equal before and after construction and generation (constitution invariant 2).
- AC62.4 (unit, the catalog test): a nested spec inside a flat column (`fk` `parent`, `compose` `parts[i]`) is itself flat; `fk` values for the same seed equal the 0.8.2 values (decision Q3; the `tests/test_8_consistency.py` key pins pass, AC64.5).

### FR63 — One name per concept, renamed once, no alias

Operator's words (`randspec-rename-table`): "Renomear na 0.9.0, sem apelido (Recomendado)", confirmed by the 2026-10-31 summary "Confirmo tudo (Recomendado)".

- AC63.1 (unit, table-driven over every old name of the table below): each old method name, old parameter name and old column key is refused with code `renamed`, its `fix` holding the exact new spelling; `kwargs` is answered by `legacy_kwargs` (AC62.2).
- AC63.2 (unit, the catalog test): no old name of the table is accepted anywhere in the grammar; `SparkGenerator.map_methods` keys carry the new method names.
- AC63.3 (no test; a grep the PLAN names per directory): no old method name, old parameter name, `kwargs` or `transformers` column key remains in `rand_engine/examples`, `rand_engine/templates`, `rand_engine/cases`, `docs/`, `README.md`, `skills/`, `benchmarks/speed.py` and `evals/`, `CHANGELOG.md` history and the compatibility table's "old" column excepted.

#### The rename table — proposed, pending the operator's approval at SPEC approval

Flat form: a column is `{'method': 'integer', 'min': 18, 'max': 80}`; `kwargs` leaves; one form, no alias. Whole, as the as-is review §4 proposes it.

| today | after | note |
|---|---|---|
| method `integers` | `integer` | singular, one rule |
| `int_zfilled` | `digit_string` | returns text, the name must not say int |
| `floats` | `float` | |
| `floats_normal` | `normal` | |
| `booleans` | `boolean` | |
| `distincts` | `choice` | |
| `distincts_prop` | `weighted_choice` | |
| `unix_timestamps` | `epoch_seconds` | integer result; `timestamp`/`date` stay free for the native types (native-datetime-output, rc-12) |
| `dates` | `date_text` | text stays under a text name; the native column takes `date`/`timestamp` later without renaming again (Q2) |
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
| `date_format`, `start`, `end`, `min`, `max`, `int_type`, `length`, `decimals`, `mean`, `std`, `scale`, `value`, `pattern`, `style`, `step`, `domain`, `key`, `format`, `skew`, `born_before`, `parent`, `parent_size` | unchanged | `parent`/`parent_size` leave in rc-11 with the old fk form; renaming them now would be a second break |
| column key `kwargs` | removed | flat form |
| column key `transformers` | `apply` | per-value; the generator method `.transformers()` (whole frame) keeps its name (Q4) |
| column keys `method`, `cols`, `null_rate`, `anomaly_rate`, `anomaly_values` | unchanged | |

Collision proof (as-is §4): after the rename the parameter set and the key set `method cols apply null_rate anomaly_rate anomaly_values` share no name; AC59.2 keeps it so. One naming seam rides this approval: the proposed error code `transformer_invalid` (AC61.3) names the old column key; codes freeze at 1.0, so the operator may rename it `apply_invalid` with this table — kept as proposed until then.

### FR64 — The seed contract: one generator per column (REBUILD `DataGenerator` rng ownership)

Operator's words (`seed-per-column`): "Um gerador por coluna (Recomendado)".

What changes: `root = SeedSequence(seed)`; each column gets `SeedSequence([root.entropy, zlib.crc32(name)])` from its spec key (not a `cols` output name), spawned into two streams: values and modifiers (`null_rate`, `anomaly_rate`). Streams live on the `DataGenerator` and persist across `get_df`, stream and writer calls. Every seeded value of a drawing NumPy column, every modifier mask and anomaly value, and seeded writer and `stream_dict` output change once.
What does not change: `pk` and `fk` values (`_key_seed` keeps `generate_state(1)` of the root); unseeded output (still unseeded); Spark entirely (ADR 0003); every direct `NPCore.gen_*(rng=...)` call; `constant`.
ADR 0004 (seed contract), proposed by `dd-sw-engineer-sr` in the PLAN stage, records this contract; its `measured_by` names AC64.2 and AC64.3's tests and the exact method set of AC64.3.

- AC64.1 (unit, `tests/test_0_np_core.py`, green on creation, before any dispatch change): `gen_*` goldens with an injected `default_rng(seed)` exist for `integers, booleans, unix_timestamps, distincts_prop, distincts_map, distincts_multi_map, distincts_map_prop, complex_distincts` and the value of `constant`; no existing assert of the file changes (`test_legacy_normal_seeded_golden_is_unchanged` included).
- AC64.2 (unit, `tests/test_2_data_generator.py`): for a seeded spec, a column's values are equal when another column is appended, inserted before it, or the columns are reordered; adding `null_rate` to column A leaves A's non-null values at their positions and every other column unchanged.
- AC64.3 (unit, same file): for exactly `integer, digit_string, float, normal, boolean, choice, weighted_choice, epoch_seconds, date_text, exponential, lognormal, constant, uuid4`, in a column without `anomaly_rate` (`null_rate` allowed), ten `get_df` calls of 100 rows on one generator equal one call of 1000 rows on a fresh generator with the same seed, and `maxRowsPerBatch` files read back equal `get_df`; the test also asserts `poisson` and `zipf` are not chunk-invariant (two draws per call in `_alias_draw`, `core/_np_core.py:54`), and that an `integer` column with `anomaly_rate` is not chunk-invariant (`apply_modifiers` draws `rng.random(n)` then `rng.choice(len(pool), size=len(hits))` per call, `main/_rand_generator.py:193-195`, so the modifier stream is read in a different order per batch); the docs state the guarantee for the 13 names without `anomaly_rate` only. The four correlated methods are outside the guarantee until a later SPEC measures them.
- AC64.4 (unit, the corpus): two column names sharing a `crc32` are refused with code `key_rule`.
- AC64.5 (unit, `tests/test_8_consistency.py`): every `pk`/`fk` head and seed pin passes with its assert lines and pinned literals unchanged; the file's specs change only by the flat spelling (AC62.3).
- AC64.6 (unit; a `test(...)` commit naming the ruling `seed-per-column` and its words): `GOLDEN_SHA256` and the multi-column golden (`tests/test_2_data_generator.py:565-607`) and the seeded literals of `test_4_*`, `test_5_*`, `test_6_*` are rewritten once, from an oracle that drives `NPCore.gen_*` with the documented per-column streams, never from the implementation's own output.

Constitution revisions by this SPEC (the wording lands in `specs/constitution.md` after the operator approves this SPEC):

- Invariant 1, revised: "The public import surface is `DataGenerator`, `SparkGenerator`, `RandSpecs`, `RandSpec` and `SpecValidationError`; it changes only through an approved release, under semantic versioning."
- Invariant 4, revised: "Seeded generation is reproducible. In `DataGenerator`, each column draws from its own stream derived from the seed and the column's key, so adding, removing or reordering other columns leaves its values unchanged, and for the methods ADR 0004 names, in a column without `anomaly_rate`, the values do not depend on how rows are split into batches; `pk` and `fk` depend on the seed and the row index only. Any change to seed behaviour revises this contract in an approved SPEC first."

### FR65 — `RandSpec` types generated from the catalog

Operator's words (`randspec-types`): "Tipos gerados do catálogo (Recomendado)".

- AC65.1 (unit, the drift test in `tests/test_docs.py`): the committed `rand_engine/randspec_types.py` equals the output of `scripts/catalog_artifacts.py` run on the tree.
- AC65.2 (integration, `tests/integrations/test_public_api.py`): `from rand_engine import RandSpec` works; each method's `TypedDict` keys equal that method's catalog parameters plus the column keys; method names are a `Literal` of the catalog's names; importing `rand_engine` imports no module outside the stdlib and the existing runtime dependencies.
- AC65.3 (no test; a grep): `DataGenerator.__init__`'s `random_spec` annotation (`data_generator.py:81`, today `Callable[[], dict] | dict`) names `RandSpec` in place of `dict`.

### FR66 — The RandSpec JSON Schema, generated, in the wheel (schema half of `randspec-json-schema-generate-cli`)

Operator's words: "JSON Schema + `generate` (Recomendado)"; this candidate carries the schema only.

- AC66.1 (unit, drift): the committed `rand_engine/randspec.schema.json` equals the generator's output; it declares draft 2020-12, one `if method const then properties` per method over the flat column, `additionalProperties: false`.
- AC66.2 (unit, `jsonschema` from the test group, Q6): the schema accepts every valid corpus spec, and on the data-expressible subset of wrong specs (codes `not_a_dict`, `empty_spec`, `missing_method`, `unknown_method`, `unknown_key`, `unknown_param`, `renamed`, `legacy_kwargs`, `missing_param`, `wrong_type`, and `out_of_domain` from a declared min, max or enum) its verdict equals the engine's; cross-parameter relations and named checks are outside it, and `docs/errors.md` says so.
- AC66.3 (integration): `importlib.resources.files("rand_engine") / "randspec.schema.json"` reads and parses from the installed package.

### FR67 — Docs, starters, skill and the migration path on the new grammar

Pre-mortem stories 1–3, guarded where the pick already owns the text.

- AC67.1 (unit, drift tests replacing `tests/test_docs.py:123-137,309-350`): the method tables of `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md` and `skills/rand-engine/SKILL.md` are marker blocks equal to the generator's output; `rand_engine/llms.txt` carries one generated grammar card.
- AC67.2 (unit, `test_doc_python_blocks_execute_in_order` extended by one parametrize entry for `rand_engine/cases/agent.md.txt`, no new file): every `python` block of the docs, `SKILL.md` and the agent starter runs on the new grammar; the runnable starters run in `tests/test_9_cli.py` as today.
- AC67.3 (no test; a read): `docs/compatibility.md` has a section titled "Move from 0.8 to 1.0", after the 0.7-to-0.8 precedent (`docs/compatibility.md:46`): every row of the rename table, the flat rewrite, one `.errors` example, and the one-time change of every seeded value with what stays (`pk`, `fk`, Spark).
- AC67.4 (no test; a grep): `docs/1_DATA_GENERATOR.md` "Migration to `kwargs`" (`:229`) is gone; `docs/errors.md` lists the closed code set and imports `SpecValidationError` from `rand_engine`; `CHANGELOG.md` `[Unreleased]` names the break, each FR in one bullet.
- AC67.5 (unit, rc-9's AC55.2 assert, unchanged): the README examples are flat, and their printed `text` blocks equal a run on this tree (the seeded values change once).

### FR68 — Closure

- AC68.1 (closure memory pass, `pe`): `release.py memory` records the pass; `rand-spec-grammar`, `data-generator`, `generation-methods`, `public-api`, `spark-generator`, `templates-and-examples` and `documentation` are reconciled from the diff; `ARCHITECTURE.md` `## Tech Stack` names `jsonschema` (test group).
- AC68.2 (no test; a diff read): `specs/constitution.md` invariants 1 and 4 read the revised wording of FR64.
- AC68.3 (no test): ADR 0004's status is what the operator ruled; backlog exits for the six fully carried entries; `randspec-json-schema-generate-cli` stays active for its `generate` half; the summary quotes net lines under `rand_engine/validators/` and `tests/`.

## Replaces

- The rules-as-code catalog of `method_specs.py` (20 `semantic` functions, 8 Arrow-type helpers) → declared catalog data (FR59). Consumers: `tests/test_docs.py:123-137` imports `METHOD_CATALOG` from `method_specs`.
- The two intake classes `AdvancedValidator` and `CommonValidator`, re-exported by `rand_engine.validators` → one engine (FR60). Consumers: their two test files (Q5); any caller importing the classes.
- The banner text, the emoji lines and the 71 hand messages of `SpecValidationError` → `.errors` records rendered one line each (FR61). Consumers: 47 hits of the markers or banner in tests, docs, benchmarks.
- The nested `kwargs` form → the flat form (FR62). Consumers: about 1,165 lines across examples, cases, templates, skill, docs, README, benchmarks, evals and tests (as-is §1.1).
- Every old name of the rename table → its new name, no alias (FR63).
- One random stream shared by all columns in column order, and the shared modifier stream → a stream pair per column (FR64). Consumers: every seeded golden and literal through `DataGenerator`, the README printed outputs.
- The bare `dict` spec annotation of `DataGenerator` → `RandSpec` (FR65).
- The hand method tables in two docs pages and `SKILL.md`, and their pin tests → generated marker blocks and drift tests (FR67).
- The "Migration to `kwargs`" section of `docs/1_DATA_GENERATOR.md` → the "Move from 0.8 to 1.0" section (FR67).

## 5. Constraints and risks

| risk | control |
|---|---|
| The grammar cannot change in two steps (one form, no alias) | the switch is one job, red inside, green at its merge (as-is §6, Job 5) |
| Goldens re-blessed from the code under test | AC64.6 oracle; AC64.1 pins land first and survive |
| fk or pk values move | Q3 translation; AC64.5 pins unchanged |
| The engine re-grows the rules the catalog should declare | the as-is bound: an engine past ~450 lines reopens the catalog row at review |
| An agent's 0.8 `AGENTS.md` survives an upgrade (`cli.py:51` never overwrites) | `legacy_kwargs`/`renamed` answers carry the new spelling (AC62.2, AC63.1) |
| The agent eval grades on names | `evals/**` moves with the codemod (AC63.3); the eval cannot run green while `eval-sandbox-refused-on-hosted-runner` is open |
| `CHANGELOG.md` and `tests/test_docs.py` are shared with the open `changelog-082-date-predates-the-release` | its fix lands in its own lane; Job 7 and the drift tests rebase over it |

The as-is §6 DAG (seven jobs, waves 1–4) is the PLAN's starting point; the PLAN owns the jobs and tasks.

## 6. Asked of the operator at approval

One call, the four items of the grill record and Q8:

1. The rename table (FR63) — approve it as proposed, or edit rows.
2. Q5 — order the deletion of `tests/test_1_advanced_validator.py` and `tests/test_1_common_validator.py`, on the case-to-corpus map of AC60.5.
3. The acceptance of ADR 0004, the seed contract of FR64.
4. The approval of SPEC and PLAN.
5. Q8 — rule that a renamed method or a parameter moved beside `method` is not a "new method or key" under `specs/constitution.md:25`, so no benchmark row is added (proposed); the other answer adds a 1M and 10M row per flat key and per renamed method before the flip lands.
