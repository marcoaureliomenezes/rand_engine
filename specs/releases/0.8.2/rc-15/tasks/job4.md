# Job 4 — what 1.0 keeps, pages for a new reader, agents

Wave 1, merged last (E12): `WT sync` after Jobs 1 to 3 merge, before review. FR112, FR113, FR114. One agent, `wt-main`. Read the merged source before writing a promise or a migration line; a page says what the code does.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | sr | AC112.1, AC113.1, AC114.2 | `tests/test_docs.py` | RED page, sentence and template names; row 11 | — |
| J4.T2 | sr | AC114.1 | `tests/integrations/test_eval_check.py` | RED legacy names | — |
| J4.T3 | sr | AC114.1 | `evals/_check.py` | D114.2 | J4.T2 |
| J4.T4 | sr | AC112.1, AC112.2 | `docs/stability.md`, `docs/compatibility.md`, `docs/errors.md`, `mkdocs.yml`, `rand_engine/llms.txt`, `CHANGELOG.md` | D112.1 to D112.3, D114.1, the breaking lines | J4.T1, Jobs 1 to 3 |
| J4.T5 | sr | AC113.1, AC113.2, AC113.3 | `README.md`, `docs/data-generator.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `docs/keys.md`, `docs/recipes.md`, `docs/why.md`, `mkdocs.yml`, `pyproject.toml` | FR113 | J4.T1 |
| J4.T6 | sr | AC107.1 | `tests/test_5_files_write_batch.py`, `rand_engine/file_handlers/file_handler.py` | a refusal that does not know the column gives its fix in words, with no column name (ruling E23) | Job 5 |

Not yours: `docs/reference.md` (Job 1), `docs/methods.md` (Job 2), `docs/benchmark.md` (Job 3), the `catalog:` blocks inside your pages.

## Open point: one assert the SPEC's table does not hold

`test_reference_navigation_exposes_the_main_writer_and_error_destinations` (`test_docs.py:826`) asserts that the Reference menu has exactly four entries. D112.2 adds a fifth. It moves only with the main thread's ruling named in the `test(J4.T1)` commit; proposed: append `("Stability", "stability.md")`. Without the ruling, stop and ask.

## Content

- `docs/stability.md`, about 40 lines, front matter with its own `description` (50 to 160 characters), future tense: the six names of `__all__`; the spec grammar and `randspec.schema.json`; the CLI; the error codes (all of `spec_validator.CODES`) and `.errors`; the seed rule (same spec, seed, size and NumPy version) and its limits above the memory budget. Not promised: message text, `_` names, equal values between NumPy versions. Retiring a name: it is removed only in a new major version, and the CHANGELOG names the replacement. Row 11: 22 pages, 23 descriptions.
- `compatibility.md`: every row of SPEC section 5 with its migration, plus `save("")`, which wrote `./.csv` in 0.8.1 and is refused now; setting an old writer attribute (`writer.write_format = …`) has no effect, call `format()`; a stream overwrite keeps the old files until the first new one is written.
- `CHANGELOG.md`, under `## [Unreleased]`: the six **Breaking** lines, the `save("")` one, and the three of section 5 (Added, Changed, Fixed).
- `errors.md`: what the schema leaves to the library (D109.6); the text of a message is not contract.
- D113.1: README's first lines say the purpose of the constitution's first Purpose bullet (very fast, from a declarative RandSpec, batch and streaming); add "Not for: real data, linked numbers, database lookups". The constitution is not edited.
- D113.2: the sentence "The examples on this page build on each other: run them in order." at the top of `README.md`, `data-generator.md`, `keys.md`, `recipes.md`, `spark-generator.md`, `writing-files.md` (30 of 78 blocks fail alone, all `NameError`); the test names those six.
- D113.3 (the stream guide): each microbatch has a fixed cost, so a high rate needs a larger `size`; no figure. D113.4: name the tool beside each time. D113.5: after Job 3 merges, name only the DuckDB results far apart in `benchmark.md` and say Parquet is close; keep the three source links `test_docs.py` asserts. D113.7: an error inside the user's callable spec or size reaches them unchanged (`data-generator.md`, `spark-generator.md`).
- D113.6: nav `- Home: index.md` becomes `- Synthetic test data: index.md` (`index.md` is the README, copied by `docs_site.py`). `pyproject.toml`: tests in the sdist only (`[tool.poetry] include = [{path = "tests", format = "sdist"}]`); check the wheel list too. The classifier stays (E10).
- D114.1: `llms.txt` names `RandSpecs.customers()` and `RandSpecs.orders()`, outside the generated grammar block; add the stability page.
- D114.2: inside `legacy_hits`, `from rand_engine.validators.catalog import RENAMED_METHODS` in a `try`; `ImportError` (0.8.1 has no such module) means those names are correct. Patterns: `"method": "<old>"` for each key of `RENAMED_METHODS` (13) and `"kwargs":`. The signature stays; `_check` still imports without pandas. AC114.1 fakes the 0.8.1 case with `sys.modules["rand_engine.validators.catalog"] = None`.

## Checks

`pytest tests/test_docs.py tests/integrations/test_eval_check.py tests/test_1_spec_errors.py tests/test_endtoend.py`. AC113.2: in a scratch venv, `pip install zensical==0.0.70 mkdocstrings-python==2.0.9`, then `python scripts/docs_site.py --output S/site` and `zensical build --strict --config-file S/site/input/mkdocs.yml`; quote the home `<title>`; `poetry build -o S/dist` and list `tests/` in the sdist and not in the wheel.
