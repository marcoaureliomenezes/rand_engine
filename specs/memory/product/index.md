---
slug: index
title: Product catalog
tldr: Index of every product feature with summaries and context metadata.
summary: Consolidated view of every product feature. Entry point for self-pulling a specific feature atom. Maintained by dd-product-engineer at each release CLOSURE.
tags:
  - catalog
  - product
  - index
---

## Atomic view

rand-engine generates synthetic data very fast, for any platform and any sink, from a declarative
RandSpec: the NumPy core ([[data-generator]]) yields pandas DataFrames, record streams and files
([[writers-and-streaming]]) the user forwards to any queue, lake, database or file; Spark is
supported through the same spec ([[spark-generator]]). Correlated columns and pattern strings
([[generation-methods]]), stateless PK/FK relations between the tables of one dataset document
([[pk-fk-constraints]]) and ready-made specs ([[templates-and-examples]]) sit on a vectorized NumPy
core. A new user starts from a scaffolded example or writes the files of a JSON document from the
command line ([[get-started-cli]]), with the docs site, `llms.txt` and agent skill ([[documentation]]).

## Users

| User | Description |
|------|-------------|
| Data engineers | Learn, stress-test pipeline throughput and bandwidth, and feed pipeline tests with synthetic data — batch or streaming, to any sink. |
| QA engineers | Build reproducible, relation-aware fixtures without hand-written data. |
| Developers and learners | Mock data for apps and demos from prebuilt specs, guided by structured validation records whose fix gives the correct spelling. |

## Feature catalog

### api

| slug | title | tldr |
|------|-------|------|
| `public-api` | Public API | rand_engine exports five names and __version__, is typed and ships the rand-engine CLI and the RandSpec JSON Schema; every other module is internal. |

### content

| slug | title | tldr |
|------|-------|------|
| `templates-and-examples` | Templates and examples | Ready RandSpecs (ten cross-engine, ten pandas-only), a UTC WebServerLogs template, and Faker-pool and Arrow-schema spec builders. |

### generation

| slug | title | tldr |
|------|-------|------|
| `data-generator` | DataGenerator | The pandas generator builds a RandSpec or a dataset table, proves one row per column, seeds each column apart, and returns DataFrames, files or streams. |
| `generation-methods` | Generation methods | Thirteen common methods run on pandas and Spark; pk/fk share one indexed authority; distributions, correlated methods, constants and modifiers are pandas-only. |
| `spark-generator` | SparkGenerator | The Spark generator builds ordinary columns natively and stateless pk/fk columns, fk in a dataset table, through the shared indexed key authority. |

### onboarding

| slug | title | tldr |
|------|-------|------|
| `documentation` | Documentation site, llms.txt and agent skill | Strict-built docs, README, llms.txt and Agent guidance cover the methods, tutorials, recipes, a measured benchmark, migration, support and security routes. |
| `get-started-cli` | The rand-engine CLI | The rand-engine console script lists six starters, scaffolds one without overwriting, generates a JSON dataset's files and times writes under a memory budget. |

### output

| slug | title | tldr |
|------|-------|------|
| `writers-and-streaming` | Writers and streaming | DataGenerator writes CSV, JSON lines, Parquet or an output-only SQLite table through a Spark-style builder; file streams support the three file formats. |

### quality

| slug | title | tldr |
|------|-------|------|
| `agent-eval` | Agent eval | A CI gate on whether rand-engine's shipped docs let a headless agent use each feature: ten offline usage tasks, a sandbox canary, k trials per leg. |
| `benchmarks` | Performance benchmarks | Two measurements in CI: a same-runner gate on rand-engine's own speed, and a public page that times it end to end against DuckDB, NumPy, Faker and Mimesis. |

### relations

| slug | title | tldr |
|------|-------|------|
| `pk-fk-constraints` | PK/FK key columns | Stateless pk columns and fk references in one dataset document give related tables with no non-null orphan on pandas and Spark, with no key store. |

### spec

| slug | title | tldr |
|------|-------|------|
| `rand-spec-grammar` | RandSpec grammar | A RandSpec maps names to flat columns; a dataset groups RandSpecs as tables with rows; one method catalog checks both, one record per defect. |

## Capability map

```mermaid
graph TD
  S[RandSpec dict] --> V[method catalog + check engine]
  DS[dataset document] --> DC[dataset check + compiler]
  DC --> V
  DC --> DG
  DC --> SG
  CLI[rand-engine generate] --> DC
  CLI --> DG
  V --> DG[DataGenerator]
  V --> SG[SparkGenerator]
  DG --> NP[NPCore / PyCore methods]
  SG --> SC[SparkCore expressions]
  DG --> C[shared pk / fk key authority]
  SG --> C
  DG --> W[write / writeStream]
  DG --> SD[stream_dict]
  V --> A[JSON Schema / RandSpec types / docs tables]
  E[RandSpecs / templates] --> S
  B[faker_pool / from_schema] --> S
  DG --> DF[pandas DataFrame]
  SG --> SDF[Spark DataFrame]
  DF --> U[user-forwarded sinks: queues, lakes, databases]
  SD --> U
  W --> F[(csv / json / parquet files)]
  W --> DB[(output-only SQLite table)]
```

## Known limits

- The `exponential`, `lognormal`, `poisson` and `zipf` distributions, constants, null and anomaly modifiers and transformers run on pandas only. Spark runs the thirteen common methods, `date`, `timestamp` and `decimal` among them, and accepts `pk`, and `fk` in a dataset table built with `from_dataset`; it refuses the four correlated methods, the other NumPy-only methods and every column key but `method`, pointing at `DataGenerator`.
- A seed controls pandas values and keys; each pandas column draws from its own streams keyed by its name, and chunked output equals one call for seventeen named methods, `poisson`, `date`, `timestamp` and `decimal` among them, not for `zipf` or the correlated methods. On Spark, ordinary columns remain unseeded and an explicit seed controls only `pk` and `fk`.
- A pandas `fk` may be nullable (`null_rate` in `DataGenerator.from_dataset`); a Spark `fk` is not.
- A `numFiles` or stream overwrite is not atomic: a killed process, or a failure while the earlier parts are removed, leaves old parts beside the new ones; a raised failure while the parts move in is rolled back.
- PK/FK relations are stateless: parent and child link through one dataset document, its definitions and rows, seeds and row indexes, including optional event-time eligibility, with no stored keys or database lookup. A table's rows live in the document, so another scale means editing it; an `fk` exists only inside a dataset, and an int-named `pk` column cannot be referenced from JSON.
- Built-in sinks are CSV, JSON-lines and Parquet files plus an output-only SQLite batch table. Queues, object storage and other databases are reached by forwarding DataFrames or `stream_dict` records.
- pandas generation runs in one process and one thread. `get_df` holds the whole size and refuses it above `max_memory` (default 1 GB); writers and `stream_dict` hold one chunk at a time above it, or one row batch when `maxRowsPerBatch` is set. The budget is an estimate from factors measured on one machine, not a limit.
