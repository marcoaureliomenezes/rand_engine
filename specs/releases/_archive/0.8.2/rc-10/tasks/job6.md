# Job 6 — derived artifacts (wave 4)

Waits on: Job 5.

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J6.T1 | jr | AC66.2 | `pyproject.toml`, `poetry.lock`, `.github/workflows/test_on_push.yml`, `.github/workflows/pr_to_development.yml`, `.github/workflows/pr_to_master.yml`, `.github/workflows/auto_tag_publish_master.yml` | `jsonschema` in `[tool.poetry.group.test.dependencies]` only, `poetry lock` re-recorded; the wheel `Requires-Dist` test stays green (this task needs network; if the sandbox has none it reports, and the main thread runs it); the four CI test legs install `jsonschema` beside pytest (main-thread ruling M34) |
| J6.T2 | sr | AC65.1, AC65.2, AC66.1-66.3, AC67.1, AC67.2 | `tests/test_docs.py`, `tests/integrations/test_public_api.py` | RED: drift tests (types, schema, marker blocks), `RandSpec` export and keys, the schema against `jsonschema` on the corpus subset, wheel resource read, one `agent.md.txt` entry in `test_doc_python_blocks_execute_in_order`; the old pin tests `:125-137,:320-358` removed in the same commit because the blocks replace them, the commit body naming each |
| J6.T3 | sr | AC66.1 | `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json` | schema generator; draft 2020-12, one `if/then` per method; ~100 lines (est) |
| J6.T4 | sr | AC65.1-65.3 | `scripts/catalog_artifacts.py`, `rand_engine/randspec_types.py`, `rand_engine/__init__.py`, `rand_engine/main/data_generator.py` | `TypedDict` generator, `RandSpec` export, the annotation at `:81`; ~70 lines (est) |
| J6.T5 | sr | AC67.1 | `scripts/catalog_artifacts.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt`, `rand_engine/validators/catalog.py` | the marker-block generator (the as-is assigned no task to it), the three tables as blocks, the llms.txt card and its two prose lines; one summary line per method in the catalog, the source of the `Produces` cell (main-thread ruling M33) |

Order: T1 and T2 together; T3, T4, T5 in turn (one script file).

Done when, per task: `verify:`; `python -m pytest -q -p no:cacheprovider tests/test_docs.py tests/integrations/test_public_api.py`; the wheel's `Requires-Dist` is unchanged (`test_wheel_requires_only_open_floors_of_the_three_core_dependencies`); the `verify:` duration is reported.
