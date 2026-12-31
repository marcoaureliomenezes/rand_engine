---
slug: index
title: rand-engine
tldr: A Python library that generates synthetic test data, related tables included, from one declarative dict.
summary: What rand-engine is, each capability with its entry point and its atom, the tech, the known limits and the product decisions in force.
tags: [product, index]
---

# rand-engine

## What it is

- A Python library, `rand-engine` on PyPI and `rand_engine` in code, that generates synthetic test data from one Python dict, the RandSpec, naming each column and how to fill it.
- It gives pandas DataFrames, files, endless record streams or a Spark DataFrame, and related tables whose foreign keys match. The same spec and seed give the same pandas values.
- The core is NumPy, pandas and PyArrow in one process; Spark and Faker are optional, and no broker or database is needed to generate.
- It never forwards data to a platform: the caller sends the frame, the records or the files to a queue, a lake or a database.
- Its users are data engineers who feed pipeline tests and stress throughput, QA engineers who need reproducible related fixtures, and developers who mock data.

## Capabilities

Each link is an atom under `specs/memory/product/`.

### Describe the data

- RandSpec grammar: flat columns, a dataset document of related tables, and one check that returns one record per defect with its fix. Entry: `RandSpec`, `SpecValidationError.errors`, `rand_engine/randspec.schema.json`. Atom: [rand-spec-grammar](spec/rand-spec-grammar.md)
- Generation methods: 24, of which 13 ordinary methods and `pk`/`fk` run on pandas and Spark, and 9 on pandas alone; null and anomaly rates on pandas. Entry: a column's `method` key; `docs/methods.md`. Atom: [generation-methods](generation/generation-methods.md)
- Related tables: `pk` and `fk` columns computed from the row index, with no key store. Entry: `{"tables": …}` and `"references": "<table>.<column>"`. Atom: [pk-fk-constraints](relations/pk-fk-constraints.md)
- Ready-made specs, pools of Faker values and specs built from an Arrow schema. Entry: `RandSpecs.customers()` and nine more, `RandSpecs.faker_pool`, `RandSpecs.from_schema`. Atom: [templates-and-examples](content/templates-and-examples.md)

### Generate it

- pandas generator: frames, record streams and a memory plan. Entry: `DataGenerator(spec, seed).size(n).get_df()`, `.stream_dict()`, `.plan()`; `DataGenerator.from_dataset(doc, table, seed)`. Atom: [data-generator](generation/data-generator.md)
- Spark generator, on the caller's session. Entry: `SparkGenerator(spark, F, spec, seed).size(n).get_df()`, `SparkGenerator.from_dataset`. Atom: [spark-generator](generation/spark-generator.md)
- Writers: CSV, JSON lines and Parquet in batch or as a stream of files, and one SQLite table in batch. Entry: `.write.format(f).mode(m).option(k, v).save(path)`, `.writeStream…start(path)`. Atom: [writers-and-streaming](output/writers-and-streaming.md)
- Command line: list and scaffold six starters, generate the files of a JSON document, time writes on this machine. Entry: `rand-engine list | get-started | generate | benchmark`. Atom: [get-started-cli](onboarding/get-started-cli.md)

### Publish and prove it

- Public surface: six names, the spec types, the version and the typed wheel; every other module is internal. Entry: `from rand_engine import …`. Atom: [public-api](api/public-api.md)
- Docs site, README, `llms.txt` and the agent skill, their examples run by the suite. Entry: `docs/`, `mkdocs.yml`, `skills/rand-engine/SKILL.md`. Atom: [documentation](onboarding/documentation.md)
- Benchmarks: a pull-request gate on the library's own speed, and a public page against DuckDB, NumPy, Faker and Mimesis. Entry: `benchmarks/speed.py`, `benchmarks/endtoend.py`. Atom: [benchmarks](quality/benchmarks.md)
- Agent eval: a CI gate on whether the shipped docs let a headless agent use each feature. Entry: `.github/workflows/eval.yml`. Atom: [agent-eval](quality/agent-eval.md)

## Tech

- Python 3.11 to 3.14, NumPy, pandas, PyArrow; the standard library's `sqlite3` for the SQLite sink; Faker as the extra `rand-engine[faker]`; PySpark supplied by the caller.
- Zensical and mkdocstrings build the site on GitHub Pages; GitHub Actions tests, measures and publishes to PyPI.
- Versions, layers and dependency direction: `specs/memory/ARCHITECTURE.md`; tests and gates: `specs/memory/QUALITY.md`.

## Known limits

- pandas alone runs `exponential`, `lognormal`, `poisson`, `zipf`, `constant`, the correlated `choice_map`, `weighted_choice_map`, `choice_levels` and `compose`, and every column key but `method`: null and anomaly rates, `apply`, `cols`. `SparkGenerator` refuses them, its fix naming `DataGenerator`.
- On Spark a seed fixes only `pk` and `fk`; ordinary columns differ on each run. A Spark `fk` cannot be nullable.
- `zipf`, and `compose` with two or more random parts, can give other values when the output is made in pieces; the other methods keep theirs.
- An `fk` exists only inside a dataset document. A table's rows live in that document, so another scale means editing it, and a `pk` column named by an integer cannot be referenced from JSON.
- Generation runs in one process and one thread.
- The memory budget, `max_memory`, is an estimate from factors measured on one machine, not a limit. Above 100,000 rows `get_df` refuses a frame estimated above it; the writers and `stream_dict` generate in chunks instead.
- Above the budget, a column whose chunks would be typed differently is refused, and `transformers` functions run once per chunk.
- Built-in sinks are CSV, JSON lines, Parquet and SQLite, on a local or mounted path; there is no Kafka, object-storage or database-server client, and SQLite has no stream.
- A folder overwrite, by `numFiles` or a stream, is not atomic: a killed process can leave old parts beside the new ones. A single file is replaced atomically.
- Two inputs exhaust the machine instead of being refused: a list that contains itself twice, in a column a transformer made, takes all the memory when a writer reads it, and a huge `numFiles` writes empty files until the disk is full.
- In the published benchmark DuckDB, on four threads, is quicker than rand-engine for Parquet, JSON lines and records; for CSV neither leads at every size.
- Spark is not tested on Windows with Python 3.12 or later.

## Product decisions

Each is in force until the operator rules otherwise; the number is its record in `specs/ADRs/decisions.jsonl`. The direction, the seed contract, the stateless relations, the publication rule and the exclusions are in `specs/constitution.md`, their one home.

- Every 1.x release keeps what `docs/stability.md` promises: names, arguments, defaults, grammar, commands, error codes and seeded values. A break, a changed seeded value included, ships only in a new major version, so a user upgrades without touching a spec or a script (0010).
- Relations are declared in one dataset document that states each table's rows once, and an `fk` outside it is refused: a parent size typed by hand gave orphan keys (0005).
- An `fk` may be null on pandas, never an anomaly, and every non-null value exists in its parent: a child row without a parent is legal SQL, an orphan is not (0007).
- Weights are relative and may be fractions, and one sampler with one draw per row serves every weighted method: a large weight then costs no memory (0006).
- `date`, `timestamp` and `decimal` are native columns on both engines, with one text form in CSV, JSON, SQLite and records decided by the column's type: the text never depends on the values around it (0008).
- The memory budget is 1 GB by default and one function decides the rows per frame; a 1.x release may change the chunk sizes, never the default: a large write then stays near the budget without an option (0009, 0010).
