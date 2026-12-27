---
slug: get-started-cli
title: The rand-engine CLI
tldr: "The rand-engine console script lists six starters, scaffolds one without overwriting, generates a JSON dataset's files and times writes under a memory budget."
summary: "rand-engine list prints six starter slugs; one Case descriptor owns each description, packaged resource, output filename and kind. get-started copies the chosen resource without overwriting: five starters produce runnable <slug>-example.py files, while agent produces AGENTS.md package-use guidance. generate reads a JSON document, judges it whole and writes one Parquet, CSV or JSON-lines file per table of a dataset, or one file of a column map with --rows, replacing a same-named file and deleting nothing."
tags: [cli, onboarding, scaffolds, examples, generate]
sources:
  - rand_engine/cli.py
  - rand_engine/__main__.py
  - rand_engine/cases/**
---

## Commands

- `rand-engine` (console script) and `python -m rand_engine` run the same parser, with the subcommands `list`, `get-started`, `generate` and `benchmark`; it imports only the standard library and `rand_engine`, and never reads stdin ([[public-api]]).
- A path the console's encoding cannot write is printed escaped (stdout's error handler is `backslashreplace`), so printing a written path never fails, for `get-started` and `generate` alike.
- `rand-engine list` prints one line per case, `<slug>  <description>`, in a fixed order, and exits 0.
- `rand-engine get-started <slug> [--out DIR]` writes the starter's declared filename under `DIR` (default `DIR` is the current directory, created when missing), prints the written path and exits 0. The five runnable starters use `<slug>-example.py`; the Agent starter uses `AGENTS.md`.
- An existing target file is left unchanged: the command prints the path on stderr and exits 1. A folder or file the system refuses gives one stderr line starting `error:` and exit 1. `get-started` with an unknown or missing slug exits 2 with usage that lists all six slugs; a bare `rand-engine` exits 2 with usage that lists the subcommands.
- One `Case` descriptor owns every starter's description, package resource, target filename and kind. A slug always yields the same bytes from its declared resource under `rand_engine/cases/`.

## generate

- `rand-engine generate FILE --out DIR [--format parquet|csv|json] [--seed S] [--rows N]` reads `FILE` as bytes and decodes it as JSON, so its decoding does not depend on the locale; `parquet` is the default, `json` is JSON lines ([[writers-and-streaming]]).
- A dataset document ([[rand-spec-grammar]]) is judged whole before any table is built, then each table is written to `DIR/<table>.<ext>` through `DataGenerator.from_dataset(doc, table, seed)`, each file equal to that table's `get_df()` and holding its `rows`; `--rows` with a dataset exits 2 and writes nothing ([[data-generator]], [[pk-fk-constraints]]).
- A non-empty object that is not a dataset, and whose `tables` value, if present, is an object, is a column map: without `--rows N` it exits 2 (`a column map needs --rows`), valid or defective, a column named `tables` and a misspelled `table` key included. It is written to `DIR/<file stem>.<ext>` through `DataGenerator(doc, seed).size(N)`, with no table name in its seed. A negative `--rows` exits 1 with one `error:` line, the size decider's. A stem the one name rule refuses (`CON.json`, `con.json`, `orders.v2.json`) exits 1 with the record the dataset check gives a table of that name (`out_of_domain at tables.<stem>`), its fix naming the device name or the alphabet; no file is written. An `fk` in a column map is refused.
- `[1, 2]`, `null`, `{}`, `{"tables": []}` and `{"tables": null}` without `--rows` exit 1 with the dataset check's records.
- stdout lists each written path, one per line; exit 0. Two runs with one seed give byte-identical `csv` and `json` files and equal Parquet read-backs.
- A refused document exits 1, writes no file and prints one stderr line per record of `str(SpecValidationError)`; an unreadable file, one that is not JSON, one nested past the decoder's depth, or a write error exits 1 with one stderr line starting `error:`; no Traceback is printed. A `--format` outside the three, or a missing `--out`, exits 2.
- `DIR` is created when missing; an existing same-named file is replaced and nothing is deleted: a file in `DIR` the run does not write is left byte for byte. `generate --help` says so. A table name holding `..`, `/` or `\` is refused by the dataset check, so no file is created inside or outside `DIR`.

## benchmark

- `rand-engine benchmark [--max-memory 1GB]` writes `RandSpecs.customers()` at seed 42 as Parquet (2,000,000 rows), CSV (2,000,000) and JSON lines (500,000) into a temporary folder it removes, and prints one line per format: `<format> rows=<n> chunk_rows=<n> rows_per_us=<rate> est_peak_mb=<n>`, its chunk rows and peak those of `plan(format)` at that budget. It reads no process memory. `--max-memory` takes `<n>KB`, `<n>MB` or `<n>GB`; a value outside those forms, or a write the system refuses, exits 1 with one `error:` line; any other error is a defect of the library and shows its traceback.

## Cases

| slug | teaches |
|---|---|
| `test-data` | a DataFrame for pipeline tests with `null_rate` and `anomaly_rate` ([[generation-methods]]) |
| `lake` | a dataset of `customers` and `orders` related by `pk`/`fk`, each table built with `from_dataset` and written as Parquet under `lake/` in the run directory, read back and joined ([[pk-fk-constraints]], [[writers-and-streaming]]) |
| `kafka` | an event stream printed as JSON lines; a Kafka producer block runs only when the file's `SEND_TO_KAFKA` constant is set to `True`, so no broker or client is needed by default ([[data-generator]]) |
| `databricks` | a Spark notebook on native `SparkGenerator`, with a note on `DataGenerator`-only features and the `spark.createDataFrame` path, which enables Spark's Arrow option first so `pd.NA` text nulls convert ([[spark-generator]]) |
| `faker` | Faker pools drawn once and sampled by NumPy through `RandSpecs.faker_pool`; needs the `rand-engine[faker]` extra ([[templates-and-examples]]) |
| `agent` | concise rand-engine package-use guidance written to `AGENTS.md` for a consuming project; it is context for an agent, not an executable tutorial ([[documentation]]) |

## Scaffold format

- The `test-data` scaffold is a plain Python file with no notebook marker. The `lake`, `kafka`, `databricks` and `faker` scaffolds start with `# Databricks notebook source` and separate cells with `# COMMAND ----------`; both are comments, so the file imports into Databricks and runs with `python <file>`.
- Runnable scaffolds use synthetic data only, generate at most 10^4 rows and write only beneath the directory they run in. Each docs-site tutorial includes its case file verbatim, so the page and the CLI output cannot diverge ([[documentation]]).
- The Agent resource is Markdown. It routes installation, compatibility and the first result to the live Getting started guide; gives supported imports, a first `DataGenerator` path and the `SparkGenerator` boundary; and links the public machine guide and the published copy of the canonical Agent Skill. It tells a user to preserve and merge existing project instructions, and never executes as Python; its `python` block, written in the flat grammar, runs in the documentation contract with the docs pages ([[documentation]]).
