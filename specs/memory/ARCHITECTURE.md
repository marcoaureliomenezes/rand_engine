---
slug: ARCHITECTURE
title: Architecture
tldr: The system's principles, technology stack and structure.
summary: Principles change only with an accepted ADR; Tech Stack and Structure state what rand-engine's code is — a NumPy-first synthetic-data library with pandas and Spark generators, one method catalog and one spec check engine with its generated JSON Schema and types, Arrow text, date, timestamp and decimal columns with one text form, one alias sampler, Arrow-backed files and schema construction, normalized pandas record conversion, stateless PK/FK key columns compiled from a dataset document, an output-only SQLite sink, a CLI that scaffolds starters and generates files, and an isolated docs pipeline deployed from master.
tags:
  - architecture
  - layers
  - design
---

## Principles

No principle is accepted yet: the repo carries no mechanical check (lint contract, import
contract, contract test) a principle could be measured by. Each principle lands here in the
commit that carries its accepted ADR.

## Tech Stack

- Python `>=3.11` library `rand_engine` (`requires-python`, CI-tested on 3.11–3.14), built in CI with `poetry==2.5.1` and the `poetry-core>=2.2.0` backend from a static PEP 621 `[project]` table, then published to PyPI as `rand-engine`; `pyproject.toml` holds the one version.
- NumPy `>=1.26` — the vectorized column engine (`NPCore`); each `DataGenerator` column owns four `np.random.Generator` streams spawned from `SeedSequence([SeedSequence(seed).entropy, crc32(key bytes)])`; keys are computed from definitions, the key seed, column name and row index; a dataset table's seed is the 128-bit integer of `SeedSequence([SeedSequence(seed).entropy, crc32(table name)]).generate_state(4)`.
- pandas `>=2.2,<4` — DataFrame assembly, transformers, JSON-lines output and normalized streamed-record conversion; datetime and transformer-output dtypes follow the installed pandas.
- PyArrow `>=19.0.0` — the generated column types `pd.ArrowDtype` of `pa.string()`, `date32`, `timestamp("us", tz="UTC")` and `decimal128`, their builders and their one text form (`native_text`), CSV and Parquet conversion/output, and Arrow-schema RandSpec construction.
- Python `sqlite3` — the output-only batch-table sink; generation never reads destination state or performs lookup SQL.
- PySpark `^3.5` in the test group and the lock, 3.5 and 4.x on the CI legs — `SparkGenerator` runs on the caller's `SparkSession` and functions module; its key adapter imports Spark SQL types lazily, while PySpark remains outside runtime dependencies.
- Faker `>=28.4.1` (optional extra `faker`, uncapped, also in the test group) — backs `RandSpecs.faker_pool` only; generation never calls it.
- pytest `^9.0`, pytest-cov (test group) — the suite and its fixture data.
- jsonschema `^4.23.0` (test group only, never runtime; pip-installed on the four CI test legs) — checks `rand_engine/randspec.schema.json` against the conformance corpus.
- ruff `>=0.17.1` (test group) — pydocstyle `D` rules with the numpy convention on the public-surface modules.
- Zensical `==0.0.70` and mkdocstrings-python `==2.0.9` (optional `docs` group, Python `>=3.11`) — the strict docs-site build and its API reference from numpy-style docstrings, over `mkdocs.yml`.
- GitHub Actions — test matrix, advisory security scans, same-runner A/B regression benchmarks against the latest closed release, a public end-to-end benchmark run by hand that gates nothing, an agent eval gate, publishing of closed releases through PyPI Trusted Publishing after the operator approves the `production` environment, and an isolated docs build with a guarded GitHub Pages deploy.

## Structure

```text
rand_engine/
  __init__.py        public surface: DataGenerator, SparkGenerator, RandSpecs, SpecValidationError, RandSpec, RandEngineError; __version__ from installed metadata
  __main__.py        python -m rand_engine -> cli.main
  cli.py             the rand-engine console script: list, get-started, generate, benchmark
  cases/             declared Python or Markdown resources for six get-started starters, shipped as package data
  llms.txt           the machine-readable docs index, shipped as package data; the docs site serves it byte-equal at /llms.txt
  py.typed           typing marker
  randspec.schema.json  the RandSpec JSON Schema (draft 2020-12), generated from the catalog, shipped as package data
  randspec_types.py  generated TypedDicts, one per method, the RandSpec alias, TableSpec and DatasetSpec
  main/              composition roots
    data_generator.py      DataGenerator — pandas pipeline, from_dataset, per-column seeded streams, one-row construction check, writers, normalized pandas stream_dict records
    _rand_generator.py     RandGenerator — method dispatch through call_args, column assembly, transformers, null/anomaly modifiers
    spark_generator.py     SparkGenerator — from_dataset, native ordinary columns and indexed PK/FK adapter over spark.range(size)
  core/              stateless generation primitives
    _keys.py               stateless PK/FK sequence, permutation and parent selection
    _np_core.py            NPCore — vectorized NumPy methods, fixed-width and pool Arrow text builders, the one-uniform alias sampler, the date run-table formatter, float grid and decimal lattice helpers; native_text, the one text form of date, timestamp and decimal
    _py_core.py            PyCore — correlated level columns and pattern text; METHODS, the NumPy method map
    _spark_core.py         SparkCore — native Spark column expressions over one draw seam (_int_draw, _unix_draw return a Column; no gen reads its column back by name); spark_pool_column, the one Spark pool column builder
  validators/        RandSpec grammar
    catalog.py             METHOD_CATALOG — the one method authority: parameters from the gen_* signatures, out types, engines, Spark overlay, summaries; TABLE, DATASET, EXAMPLE_PARENTS; call_args, the rename maps
    spec_validator.py      check(spec, engine, parents) — the one spec engine, CODES, recorder, stream_key
    dataset.py             the dataset compiler: check_dataset, compile_table, table_seed, is_dataset, legal_name with NAME (its alphabet) and DEVICES, the one name rule
    arguments.py           the one judge of call arguments: seed, size, path, transformers, trigger interval, stream rates, faker_pool's arguments
    exceptions.py          RandEngineError family; SpecValidationError carries .errors
  file_handlers/     _memory.py (parse_max_memory, chunk_rows: the one rows-per-frame decider, the measured factors), writer.py (FileWriter: the two modes, the wrong-shape refusal, _owned_parts, the one part matcher of both writers), _writer_batch.py (file and SQLite batch output), _writer_stream.py (file streams), file_handler.py (per-file-format sessions; _OPTIONS, the one table of what each writer option accepts, and _COMPRESSIONS, its compression names by format; converting and creating, which turn a failed conversion or creation into RandEngineError; _native_as_text; chunk_check, the type rule of budget chunks)
  examples/          CommonRandSpecs (alias RandSpecs, with faker_pool and from_schema), AdvancedRandSpecs
  templates/         WebServerLogs template, IRandomSpec
  utils/             StreamHandler
scripts/
  docs_site.py       isolated docs-site input and raw resources; RENAMED, the old raw names still served
  catalog_artifacts.py  writes the JSON Schema (column map and dataset), the TypedDicts and five marker blocks (two guides' method tables, the methods page, the skill table, the llms.txt grammar card) from the catalog; --check lists drift
benchmarks/
  speed.py           the regression gate: same-runner A/B against the latest release tag; SINK_SPEC, the six-column table both benchmarks write
  endtoend.py        the public benchmark: one process per sample, five tools, four outputs; renders the page and charts from its JSON
  record/            the regression gate's last CI artifact, byte for byte
evals/
  run.py             CI-only agent eval runner: fresh venv per trial, isolated headless claude -p per round, the task's check
  _check.py          the usage checks' shared layers: artifact, provenance re-run under a recording shim, documented use
  gate.py            the gate verdict over every trial file, and the ceiling calibration
  selfcheck.py       no-agent check: each usage task's reference passes, its decoy fails at provenance
  tasks/             one folder per task: instruction.md, task.toml, optional environment/, tests/check.py, a usage task's tests/solution/ and tests/decoy/
```

- Dependency direction: `main` -> `core`, `validators`, `file_handlers`, `utils`; `validators.arguments` -> `validators.exceptions` alone, and both generators, `cli`, `validators.dataset`, `file_handlers` and `examples.common_rand_specs` -> it for those arguments, while `max_memory` keeps `parse_max_memory` and a writer option its table; `validators.catalog` -> `core` (`NPCore`, `PyCore`, `Keys`) to read each method's `gen_*` signature, and `arrow_safe` before it types a pool; `validators.spec_validator` -> `validators.catalog`, `core._np_core` for date directives, the one date-bound parse (`_parse_date_bound`, which `SparkCore` also calls), float-domain predicates and `decimal_type`, and -> `core._spark_core` for `spark_pool_column`, the one Spark pool column builder that `SparkCore.gen_distincts` and the Spark pool rule share; the catalog's Spark width and length limits and its float-decimals bound are literals that contract tests tie to the core deciders at their boundary, so grammar and engine decide each numeric rule once; `main.data_generator` -> `randspec_types` for the annotation, -> `validators.spec_validator` for `check` and `stream_key`, -> `file_handlers.file_handler._native_as_text` and `chunk_check` for `stream_dict`, and -> `file_handlers._memory` for the budget; both generators -> `validators.dataset` for `compile_table` and `table_seed`; `validators.dataset` -> `validators.spec_validator`, `validators.catalog`, `validators.arguments` and `validators.exceptions`, and no generator; `cli` imports the standard library, `rand_engine.DataGenerator` and `RandSpecs`, `validators.arguments`, `validators.dataset` and `validators.exceptions`, and reads `cases/` as package resources; `core._keys` imports only `validators.exceptions`; `file_handlers` import `validators.exceptions`, `validators.arguments` and, from `core._np_core`, `native_text`, the one text form, and `arrow_safe`, the check that keeps a mix of `np.datetime64` and another NumPy type from Arrow, and no generator; `examples.common_rand_specs` runs `check` on `from_schema` output; `randspec_types` imports only the standard library; `scripts/catalog_artifacts.py` imports the catalog, `check`, and `DEVICES` and `NAME` from `validators.dataset`; `core` imports no generator and `examples` import no generator or core module.
- A RandSpec is a dict keyed by column name, each column flat (`method` beside its parameters); the NumPy path has one method-name -> function map shared by columns and `compose` parts, keyed by the catalog's names, while `METHOD_CATALOG` owns the accepted grammar: names, parameters, engines and Arrow output types; the JSON Schema, the TypedDicts and the docs method blocks are generated from it.
- Generation is NumPy-first: every column is one array call; one `RandGenerator` decider makes an all-text column `string[pyarrow]`, then the columns are assembled into one DataFrame and transformed.
- The Spark path builds ordinary columns as native expressions plus one broadcast join per `choice` or `weighted_choice` column; a key-only `mapInPandas` adapter applies the shared indexed `Keys` authority, with no row-wise Python UDF or Spark hash substitute.
- Relations are stateless `pk` and `fk` column methods; an `fk` lives in a table of a dataset document, and `validators.dataset` checks the whole document and resolves each `references` to the parent `pk` column and rows before any row exists; no database read, lookup SQL, checkpoint or retained key state participates in generation. The SQLite integration persists generated rows only.
- File writers stage output beside the destination and move it in only after every file closes; a final file is generated in `chunk_rows`' near-equal chunks above the memory budget, or one `maxRowsPerBatch` row batch at a time, each budget chunk passing `chunk_check`. A single file is replaced atomically; a folder overwrite moves the new parts in, then removes the part files one matcher says the writers own, removing the moved parts again when a move raises. A stream overwrite removes the earlier parts only after its first microbatch has written its part. The text writers and `stream_dict` render `date`, `timestamp` and `decimal` columns through `native_text`, decided by the column type. SQLite overwrite stages an adjacent database and replaces only the selected table; append uses one transaction.
- Documentation preparation copies tracked sources into a caller-owned isolated input and emits raw Markdown under the current and the old page names, a site-root byte copy of `rand_engine/llms.txt`, all starter resources and a byte copy of the canonical Agent Skill. The workflow renders that isolated input with Zensical and combines its HTML with those prepared resources.
- Only a push to `master` uploads the site and deploys it to GitHub Pages, through one bounded `pages-public-site` queue.

<!-- dadaia:fixed slop-code -->
### Slop — code (fixed)
- A docstring or comment follows the root `AGENTS.md` map §1 docstring sentence; a comment explains a non-obvious why.
- Code is born with a real caller in the same change; without a caller it does not exist.
- A fix replaces the old path; it never wraps it and never opens a second path.
- A port exists only with two production adapters; a parameter exists only when it is read.
- Detection: `dd-code-review` SLOP.md S1, S2, S4, S5.
<!-- /dadaia:fixed slop-code -->
