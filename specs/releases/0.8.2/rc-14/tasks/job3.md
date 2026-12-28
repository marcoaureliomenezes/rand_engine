# Job 3 — the site

Wave 1. FR100, FR103, FR104, AC105.3. One agent, `wt-main`; `WT sync` after Job 1 merges, before review. No file of `benchmarks/`, no `.py` under `rand_engine/`. `docs/BENCHMARKS.md` keeps its name, nav entry and `llms.txt` line (Job 4).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J3.T1 | sr | AC100.1, AC100.3, AC100.6, AC103.3, AC104.1, AC104.2 | `tests/test_docs.py` | RED `test(J3.T1)`: new names and new tests | — |
| J3.T2 | sr | AC100.1-AC100.5 | `docs/data-generator.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `docs/keys.md`, `docs/recipes.md`, `mkdocs.yml`, `scripts/catalog_artifacts.py`, `scripts/docs_site.py`, `rand_engine/llms.txt`, `skills/rand-engine/SKILL.md`, `README.md`, `docs/getting-started.md`, `docs/compatibility.md`, `docs/errors.md`, `docs/explanation.md`, `docs/reference.md`, `docs/tutorials/databricks.md`, `docs/tutorials/faker.md`, `docs/tutorials/kafka.md`, `docs/tutorials/lake.md`, `docs/tutorials/test-data.md`, `evals/tasks/documentation/tests/solution/solve.py`, `docs/1_DATA_GENERATOR.md`, `docs/2_SPARK_GENERATOR.md`, `docs/3_WRITING_FILES.md`, `docs/4_CONSTRAINTS.md`, `docs/5_RECIPES.md` | the renames (`git mv`), redirects, raw names, links, `derived-from` out | J3.T1 |
| J3.T3 | sr | AC100.6, AC100.7 | `docs/errors.md`, `docs/compatibility.md`, `docs/writing-files.md`, `rand_engine/llms.txt` | true outputs and the owed sentences | J3.T2 |
| J3.T4 | sr | AC103.1-AC103.5 | `docs/why.md`, `docs/comparison.md`, `mkdocs.yml`, `rand_engine/llms.txt`, `README.md`, `docs/data-generator.md`, `docs/spark-generator.md`, `docs/writing-files.md`, `docs/keys.md`, `docs/recipes.md`, `docs/compatibility.md`, `docs/errors.md`, `docs/explanation.md`, `docs/getting-started.md` | Why page, ten paragraphs, one home per fact | J3.T3 |
| J3.T5 | sr | AC104.1-AC104.3 | `docs/methods.md`, `docs/gallery.md`, `docs/changelog.md`, `docs/roadmap.md`, `docs/recipes.md`, `scripts/catalog_artifacts.py`, `mkdocs.yml`, `rand_engine/llms.txt` | new pages | J3.T4 |
| J3.T6 | sr | AC105.3 | `CHANGELOG.md` | `## [Unreleased]`: new pages, redirects, corrected types (FR99), the three more private writer names, the four fixes | J3.T5 |

## Tests (J3.T1), line by line

- Names: every old page path or `llms.txt` URL at `:81`, `:289-319`, `:357-436`, `:498-565`, `:591`, `:606`, `:633`, `:778`, `:808`, `:906-910`, `:1004-1014`, `:1073-1074`, `:1149` takes the new name. No assert changes. Lines 522-528 are Job 1's.
- `:189-205`: move lines 191-204 into `printed_and_shown(path, tmp_path, monkeypatch) -> (shown, printed)`; the README test calls it and keeps its `info` assert and line 205 unchanged. New, parametrized over `errors.md`, `compatibility.md`, `gallery.md`: for every block that prints, the next fence is `text` and equals the output (`removesuffix("\n")` on both, pairs with `printed == ""` left out).
- `:613-630`: reads `why.md`; the same three URLs; `"BENCHMARKS.md" in links` (Job 4 renames it); the `speed.py` assert leaves this test (ruling 60; the benchmark page holds it); `"why.md" in nav`, `f"{SITE}why/" in llms`.
- `:812-816`: children are `("Main API","reference.md")`, `("Methods","methods.md")`, `("Returned writers","writing-files.md")`, `("Errors","errors.md")`.
- `:1031-1032` `SPEED_SCAN`: `docs/recipes.md`, `docs/why.md` replace the two old names.
- `:1055` `21`; `:1067` `22`.
- `:1072` `MARKED` gains `"docs/methods.md": "reference"`.
- New: `methods.md` headings ``re.findall(r"^## `(\w+)`$", …) == list(METHOD_CATALOG)``.
- New AC100.1: the literal list `"", 1_DATA_GENERATOR/, 2_SPARK_GENERATOR/, 3_WRITING_FILES/, 4_CONSTRAINTS/, 5_RECIPES/, BENCHMARKS/, comparison/, compatibility/, errors/, explanation/, getting-started/, reference/, tutorials/databricks/, tutorials/faker/, tutorials/kafka/, tutorials/lake/, tutorials/test-data/`; each is `""`, or `docs/<name>.md` exists, or `<name>.md` is a key of `redirect_maps` (read `mkdocs.yml` by regex); every target exists under `docs/`.
- New AC100.3, using `_prepare_docs`: for each old name, `public/docs/<old>.md` equals `docs/<new>.md`.

## Source

- `mkdocs.yml` `plugins`, after `search`:

```yaml
  - redirects:
      redirect_maps:
        1_DATA_GENERATOR.md: data-generator.md
        2_SPARK_GENERATOR.md: spark-generator.md
        3_WRITING_FILES.md: writing-files.md
        4_CONSTRAINTS.md: keys.md
        5_RECIPES.md: recipes.md
        comparison.md: why.md
```
- Nav: `Why rand-engine: why.md` after `Agent context`; `Gallery` last in How-to; `Methods` after `Main API`; `Changelog: changelog.md` and `Roadmap: roadmap.md` after `Benchmarks`; `Comparison` out.
- `docs_site.py` `prepare`, after the `copytree` of `docs`: `RENAMED = {"1_DATA_GENERATOR": "data-generator", …, "comparison": "why"}` at module level; copy `public/docs/<new>.md` to `public/docs/<old>.md`.
- `catalog_artifacts.py`: `ARTIFACTS` paths of the two generator guides take the new names; add `reference()` and `"docs/methods.md": (reference, "reference")`. Per method: heading, summary verbatim, required, optional (through `_cells`), a `` Column field: `cols` `` line only when `cols_required`, `Spark: yes|refused` (`_spark`), the example, three values:

````markdown
## `integer`

ints in range

- Required: `min` (int), `max` (int)
- Optional: `int_type` (text, one of int8, …, uint64, default `int32`)
- Spark: yes

```json
{"method": "integer", "min": 18, "max": 65}
```

Three values with seed 42: `24`, `58`, `48`
````
  Example: `json.dumps(method.example, ensure_ascii=False)` plus `cols`. Values: `DataGenerator({"c": method.example}, seed=42).size(3).get_df()`; for `fk`, `DataGenerator.from_dataset` over `EXAMPLE_PARENTS` (a parent `customers` with `id`), same seed; each value `json.dumps(v, default=str, ensure_ascii=False)`; a method with several columns shows one JSON list per row. (Probed: all 24 generate; no value matches AC103.5's pattern.) If a CI leg prints other values, the values line leaves; no condition is added.
- `solve.py:8`: `"writing-files" in u`. `llms.txt`: new URLs; `Why rand-engine` replaces `Comparison`; add Methods, Gallery, Roadmap, one line each, no URL twice; the writing-files description keeps `writeStream`; line 11 says the 0.8-to-1.0 migration.
- Every page link, `SKILL.md`'s two URLs, the README's `comparison/` link (to `why/`). Link `BENCHMARKS.md` only from `why.md` and `explanation.md` (Job 4 retargets them).
- D100.7 sentences in `writing-files` (old `3_WRITING_FILES.md:78-83`) and `compatibility` (:169-200), each probed first and the probe quoted; the mixed-null probe as AC100.7 writes it. `errors.md:123` and `compatibility.md:194` also take D98.4's advice (`generate fewer rows, …`), Job 1's text.
- `errors.md`: paste the block's real output (adds `date, timestamp, decimal`). `compatibility.md`: add the `text` fence after each printing block that has none.
- Paragraphs: the table of D103.3, each replacement as that row says, no paragraph or cell above 60 words. One home per fact: D103.4; `SKILL.md` keeps its one-line mentions.
- `why.md`, about 30 lines, `description: When rand-engine fits a job, and when Faker, Mimesis, DuckDB or dbldatagen is the better choice.`: what it is for; one bullet per other tool saying when it is the better choice, linking `https://faker.readthedocs.io/en/stable/`, `https://github.com/databrickslabs/dbldatagen` and its API reference URL (the three of the test), Mimesis, DuckDB; a link to the README's which-tool table; a link to `BENCHMARKS.md`; no figure.
- `spark-generator`: the dbldatagen sentence with the link `https://github.com/marcoaureliomenezes/rand_engine/blob/0.8.1/docs/comparison.md`.
- `gallery.md`, `description: Four realistic specs written out in full, each run in CI and followed by the first rows it prints.`: orders (keys, weighted status, dates), user sign-ups (nulls), sensor readings (normal, timestamp), a two-table dataset (`pk`/`fk`); each `print(df.head(3))` then its `text` output.
- `recipes`: S3, `upload(client, bucket, key, spec, rows)` writing `get_df().to_parquet(BytesIO())` and calling `client.put_object(Bucket=…, Key=…, Body=…)`, run with a small recording class. Database: `sqlite3`, `get_df().to_sql("orders", db, index=False)` and `db.executemany("insert into events values (:order_id, …)", islice(gen.stream_dict(), 25))`, both read back with `count(*)` (probed). No `no-run` fence, no dependency.
- `changelog.md`: front matter `description: Release notes of rand-engine, with each breaking change and the action it asks for.` and `--8<-- "CHANGELOG.md"` (probed: strict build passes).
- `roadmap.md`, `description: What may come after version 1.0 of rand-engine, listed without dates and without promises.`: D104.5's six items.

## Checks

`pytest tests/test_docs.py tests/integrations/test_eval_tasks.py tests/integrations/test_public_api.py`; `python scripts/catalog_artifacts.py --check`; the strict build of `.github/workflows/docs.yml` (both commands from the repo root, output in scratch), then `site/<old>/index.html` for the six redirects and `/changelog/` holding `Unreleased`; the greps of AC100.4, AC103.2, AC103.5; AC103.1's word count.
