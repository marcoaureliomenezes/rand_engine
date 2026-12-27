---
description: Measured rows per microsecond and peak memory of rand-engine, DuckDB, NumPy, Faker and Mimesis, with hardware, settings, losses and gaps.
---

# Benchmark

## What was run

Each tool builds a table with the same six columns, then writes it to a file or hands it to Python one record at a time:

- `customer_id`: a random UUID (version 4), as text
- `age`: a whole number from 18 to 80
- `city`: one of seven Brazilian city names
- `total_spent`: a normally distributed number (mean 1500, standard deviation 500) with two decimals
- `is_premium`: true or false, true about 15% of the time
- `registration_date`: a date between 2020-01-01 and 2025-10-30, as `YYYY-MM-DD` text

The tools are rand-engine (this library), DuckDB SQL (one `SELECT`), hand-written NumPy + pyarrow (code written for this test, with no data generator library), and Faker and Mimesis (Python libraries of realistic fake data, which make every value in Python). Faker and Mimesis are asked for a column at a time: their own methods give the ids, ages and cities, and their own choice method picks days and true/false values from a prepared list (the NumPy code takes its days from such a list too). `total_spent` comes from each library's random generator.

Each tool draws its own random values, so the files differ in content but not in columns or ranges. Parquet files are Snappy-compressed. In CSV, rand-engine and the NumPy code put quotes around text; the others do not, so their files are a little smaller.

Every measurement runs in a new Python process. The clock starts after the libraries are imported and stops when the file is closed or the last record has been read. Peak memory is the most memory that process held, imports included (every process imports NumPy). Seconds are the mean of the runs; `100,000,000` rows are run once. rows/µs is rows per microsecond (millionths of a second): higher is quicker. 1 MB is 1,000,000 bytes.

In the records test, each row is a Python dict that is read and dropped. rand-engine's records carry one key more than the others, `timestamp_created`, so it does a little more work there.

To repeat the run, clone the repository, install it with DuckDB, Mimesis and Faker, and run `python benchmarks/endtoend.py --out out/`. For a run of minutes, `python benchmarks/endtoend.py --small --out out/` times only rand-engine and the NumPy code at 1,000,000 rows, without the chunk size curve, and needs no DuckDB, Faker or Mimesis. To time rand-engine on your own machine, run `rand-engine benchmark`.

## Machine and versions

| item | value |
|---|---|
| commit | `e1bc55f103d4bc58b5afb006a4e06fcbec096c1d` |
| CPU | AMD EPYC 9V45 96-Core Processor |
| cores | 4 |
| memory | 16.8 GB |
| operating system | Linux-7.0.0-1024-azure-x86_64-with-glibc2.43 |
| runner | GitHub Actions 1000043730 |
| python | 3.12.16 |
| rand-engine | 0.8.2 |
| numpy | 2.1.1 |
| pandas | 3.1.2 |
| pyarrow | 23.0.1 |
| duckdb | 2.0.1 |
| mimesis | 23.0.0 |
| faker | 40.83.0 |

## Settings

| tool | threads | memory limit |
|---|--:|--:|
| rand-engine | 1 | 1GB |
| DuckDB SQL | 4 | 1GB |
| hand-written NumPy + pyarrow | 1 | — |
| Faker | 1 | — |
| Mimesis | 1 | — |

DuckDB may use every thread of the runner; rand-engine uses one. To write a file, DuckDB first creates a table of row numbers, inside the timed part, and runs with `preserve_insertion_order` off: the query then spreads over its threads. In the records test one Python thread reads the rows, so more threads help little.

`—` means no limit was set. rand-engine's 1GB is its default: it writes a larger table in chunks.

The two charts compare the tools at 10,000,000 rows. Their figures are in the tables below.

![Rows per microsecond of each tool at 10,000,000 rows, by output](bench-rows-per-us.svg)

![Peak memory in MB of each tool at 10,000,000 rows, by output](bench-peak-memory.svg)

## Parquet

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 0.31 | 3.190 | 280 |
| DuckDB SQL | 1,000,000 | 3 | 0.27 | 3.671 | 258 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 0.30 | 3.306 | 259 |
| Faker | 1,000,000 | 3 | 3.29 | 0.304 | 430 |
| Mimesis | 1,000,000 | 3 | 3.20 | 0.312 | 431 |
| rand-engine | 10,000,000 | 3 | 2.70 | 3.700 | 331 |
| DuckDB SQL | 10,000,000 | 3 | 3.11 | 3.212 | 348 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 2.85 | 3.509 | 1018 |
| rand-engine | 100,000,000 | 1 | 27.43 | 3.646 | 331 |
| DuckDB SQL | 100,000,000 | 1 | 26.09 | 3.833 | 1090 |

- DuckDB SQL was 1.2× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was quicker than rand-engine by less than 5% at 1,000,000 rows.
- DuckDB SQL and rand-engine were close at 100,000,000 rows (one run each).

Not measured:

- Faker, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- hand-written NumPy + pyarrow, 100,000,000 rows: builds the whole table in memory; not run at this size
- Faker, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows

## CSV

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 0.23 | 4.260 | 227 |
| DuckDB SQL | 1,000,000 | 3 | 0.46 | 2.181 | 120 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 0.23 | 4.408 | 218 |
| Faker | 1,000,000 | 3 | 4.42 | 0.226 | 430 |
| Mimesis | 1,000,000 | 3 | 4.23 | 0.237 | 431 |
| rand-engine | 10,000,000 | 3 | 2.08 | 4.799 | 273 |
| DuckDB SQL | 10,000,000 | 3 | 4.91 | 2.037 | 200 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 2.25 | 4.439 | 1018 |
| rand-engine | 100,000,000 | 1 | 24.25 | 4.124 | 273 |
| DuckDB SQL | 100,000,000 | 1 | 39.70 | 2.519 | 1081 |

- hand-written NumPy + pyarrow was quicker than rand-engine by less than 5% at 1,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- hand-written NumPy + pyarrow, 100,000,000 rows: builds the whole table in memory; not run at this size
- Faker, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows

## JSON Lines

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 1.59 | 0.627 | 604 |
| DuckDB SQL | 1,000,000 | 3 | 0.88 | 1.135 | 134 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 1.60 | 0.625 | 1090 |
| Faker | 1,000,000 | 3 | 4.49 | 0.223 | 1076 |
| Mimesis | 1,000,000 | 3 | 4.33 | 0.231 | 1074 |
| rand-engine | 10,000,000 | 3 | 15.11 | 0.662 | 783 |
| DuckDB SQL | 10,000,000 | 3 | 8.95 | 1.117 | 213 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 15.90 | 0.629 | 9288 |

- DuckDB SQL was 1.8× quicker than rand-engine at 1,000,000 rows.
- DuckDB SQL was 1.7× quicker than rand-engine at 10,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- rand-engine, 100,000,000 rows: the file does not fit the runner's disk
- DuckDB SQL, 100,000,000 rows: the file does not fit the runner's disk
- hand-written NumPy + pyarrow, 100,000,000 rows: builds the whole table in memory; not run at this size
- Faker, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows

## Records (Python dicts)

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 2.39 | 0.418 | 136 |
| DuckDB SQL | 1,000,000 | 3 | 0.77 | 1.298 | 148 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 2.26 | 0.443 | 128 |
| Faker | 1,000,000 | 3 | 3.03 | 0.330 | 124 |
| Mimesis | 1,000,000 | 3 | 2.81 | 0.356 | 124 |
| rand-engine | 10,000,000 | 3 | 24.32 | 0.411 | 137 |
| DuckDB SQL | 10,000,000 | 3 | 6.94 | 1.441 | 148 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 22.37 | 0.447 | 127 |

- DuckDB SQL was 3.1× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was 1.1× quicker than rand-engine at 1,000,000 rows.
- DuckDB SQL was 3.5× quicker than rand-engine at 10,000,000 rows.
- hand-written NumPy + pyarrow was 1.1× quicker than rand-engine at 10,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: measured at 1,000,000 rows only
- Mimesis, 10,000,000 rows: measured at 1,000,000 rows only
- rand-engine, 100,000,000 rows: not run: it would take most of the run's time
- DuckDB SQL, 100,000,000 rows: not run: it would take most of the run's time
- hand-written NumPy + pyarrow, 100,000,000 rows: not run: it would take most of the run's time
- Faker, 100,000,000 rows: measured at 1,000,000 rows only
- Mimesis, 100,000,000 rows: measured at 1,000,000 rows only

## Chunk size

`maxRowsPerBatch` is how many rows rand-engine generates and writes at a time; `one frame` is the whole table at once. Here rand-engine writes 10,000,000 rows to Parquet. The tables above set no chunk size: rand-engine picks one from its memory limit.

![Rows per microsecond of rand-engine by chunk size](bench-chunk-curve.svg)

| maxRowsPerBatch | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| 10,000 | 10,000,000 | 3 | 5.23 | 1.913 | 146 |
| 100,000 | 10,000,000 | 3 | 3.15 | 3.174 | 156 |
| 1,000,000 | 10,000,000 | 3 | 2.68 | 3.730 | 330 |
| one frame | 10,000,000 | 3 | 2.97 | 3.371 | 1140 |


## Raw data

- [benchmark.json](benchmark.json): every run of every cell on this page.
- [Internal speed record](https://github.com/marcoaureliomenezes/rand_engine/blob/master/benchmarks/record/BENCHMARKS.md): rand-engine against its own previous release, on the methods that release can run.
- [speed.py](https://github.com/marcoaureliomenezes/rand_engine/blob/master/benchmarks/speed.py): the program that writes that record.
