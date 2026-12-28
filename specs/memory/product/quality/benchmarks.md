---
slug: benchmarks
title: Performance benchmarks
tldr: "Two measurements in CI: a same-runner gate on rand-engine's own speed, and a public page that times it end to end against DuckDB, NumPy, Faker and Mimesis."
summary: "The regression coordinator compares long-lived head workers against the latest closed release tag and enforces method, modifier and sink limits. A separate harness, run by hand and gating nothing, writes one six-column table with five tools to four outputs at up to 100 million rows, one process per sample, and renders the public page, its charts and its raw JSON, losses and unmeasured cells included."
tags: [performance, benchmarks, ci, regression]
sources:
  - benchmarks/**
  - .github/workflows/benchmarks.yml
  - docs/benchmark.*
  - docs/bench-*.svg
---

## Coverage

- The sample catalog, flat columns keyed by method name, covers every NumPy method of the method catalog at two large row sizes by default (a test pins the two sets equal), plus CSV, Parquet, JSON and `stream_dict` sinks; the variant row `date_text_time` times `date_text` with `%Y-%m-%d %H:%M:%S`.
- The `fk` row times `get_df` of a child table over one 1000-row parent: a worker whose tree has `from_dataset` builds it from a two-table dataset, and one whose tree lacks it from the hand spelling that tree accepts, so base and head time the same key work ([[pk-fk-constraints]]).
- Three modifier rows per size time an `integer` column with `null_rate` and with `anomaly_rate`, and the `fk` row with `null_rate` 0.1 (`fk_null_rate`, judged at the `null_rate` limit).
- The script refuses a head method missing from its samples and reports methods added to or deleted from one side of the comparison.

## Measurement

- Base and head run in separate long-lived worker processes on the same CI runner. For every comparable row, the coordinator alternates three requests per side and judges each side by its quickest sample, since runner noise only adds time; a row exceeds its limit only when every head sample is slow.
- Untimed method-only passes record core time and peak memory after all timed rows. Throughput is reported as rows per microsecond.
- The comparison base is the commit of the highest bare `M.m.p` release tag, the latest closed release, never a mid-release commit or a release candidate; the job summary names that tag and its commit, and a repository without such a tag fails the job. The base runs every row its tree can: a plain row imports only `DataGenerator` there. A row absent from the base, or a base failure, is reported with one line of the base's error, while a head failure is fatal. A base whose spec grammar differs compares only the rows both grammars spell alike.

## Delivery and gate

- Pull requests to the principal or integration branch, and a manual dispatch, run stress tests and the speed benchmark in one CI job. The dispatch also runs the public benchmark, a job of its own that no pull request starts.
- The generated Markdown is placed in the job summary and one updated pull-request comment; Markdown and JSON are uploaded as artifacts.
- Any comparable method or sink row slower than 1.3 times its base fails the job, but the rows of the named set `EXEMPT` (`weighted_choice`, `weighted_choice_map`), timed and reported, never gated; a run that compares no row with the base fails.
- A modifier's overhead (its row time minus the unmodified `integer` time) may be at most 1.75 times that unmodified time for `null_rate` and 2.5 times for `anomaly_rate`; a modified column therefore costs at most 2.75 and 3.5 times the plain column. Modifier rows have no base comparison.

## Public benchmark

- `benchmarks/endtoend.py` times five tools that build the same six columns (`SINK_SPEC` of the speed benchmark): rand-engine, DuckDB SQL, hand-written NumPy with pyarrow, Faker and Mimesis. The outputs are Parquet, CSV, JSON lines and records (Python dicts read one by one).
- The grid: rand-engine and DuckDB run every output at 1 and 10 million rows, and Parquet, CSV and records at 100 million; NumPy every output at 1 and 10 million, and records at 100 million; Faker and Mimesis every output at 1 million. Every other cell is on the page with a reason. A curve times rand-engine's Parquet write of 10 million rows at `maxRowsPerBatch` 10,000, 100,000, 1,000,000 and one frame. `--small` runs rand-engine and NumPy alone at 1 million rows, without the curve and with no comparator installed.
- Each sample is one new process. The clock starts after the imports and stops when the file is closed or the last record is read; peak memory is the process's largest resident size, imports included, and is absent on Windows. 1 and 10 million rows are the mean of three samples; 100 million is one. A sample whose row count is wrong, or that fails, leaves its cell with the error as its reason, and the others go on; no cell starts after 90 minutes.
- Each tool runs the quickest form found for it, at its newest release when the pins were set: DuckDB reads a table of row numbers with `preserve_insertion_order` off, so its threads share a file write; Faker and Mimesis fill a column at a time by one recipe. DuckDB may use every core under a 1 GB limit; the others use one thread. The comparators are installed by that CI job alone: no dependency declaration or lock names DuckDB or Mimesis.
- The JSON holds every sample, the commit, the machine, the versions, each tool's threads and memory limit, and the reasons. `--render` writes the page and its three SVG charts from it with the standard library, and a test renders the committed JSON and compares the result with the committed files, so no figure is typed by hand. Under each table the page names every tool that beat rand-engine and by how much; a lead under 5% has no ratio, and one of 5% to 10% from a single run is called close.
- The published run used a GitHub runner with an AMD EPYC 7763 and 4 cores: DuckDB on 4 threads, rand-engine on 1. DuckDB is quicker than rand-engine for Parquet (1.7, 1.7 and 1.4 times at 1, 10 and 100 million rows), JSON lines (7.7 and 4.3 times at 1 and 10 million) and records (3.2, 3.3 and 3.4 times at 1, 10 and 100 million). For CSV neither leads at every size: DuckDB is 1.3 and 1.2 times quicker at 1 and 100 million rows, rand-engine 6% quicker at 10 million.
- The order for CSV and Parquet depends on the machine, and the runner's processor is not fixed, so two published pages do not compare the library's own speed; the same-runner gate does.
- At each release a person dispatches the workflow on the release's code and commits the JSON, the page and the charts; no bot commits. The page names the measured commit, and no Python file of the package or of the harness changes between that commit and the release ([[documentation]]).

## Benchmark record

- The record of the regression gate lives outside the site, in `benchmarks/record/` (`benchmarks.json`, `BENCHMARKS.md`): the CI artifact of the last measured head, byte for byte. It is taken from the same dispatch as the public page, or from a run of its own when a change touches a measured path between releases; the commit that stores it changes no measured path.
- Tests check that the committed JSON names the recorded head and base commits, holds every inventory row at both sizes but the named set `UNRECORDED` of rows added since its recorded head, and passes every repo limit. It compares only the rows the previous release can run: two `uuid4` rows, while that release reads the older grammar.
