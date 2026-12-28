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
| commit | `4128e8eb944b4b5263cd917d996fcae16f50b28f` |
| CPU | AMD EPYC 7763 64-Core Processor |
| cores | 4 |
| memory | 16.8 GB |
| operating system | Linux-7.0.0-1024-azure-x86_64-with-glibc2.43 |
| runner | GitHub Actions 1000043970 |
| python | 3.12.16 |
| rand-engine | 1.0.0 |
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
| rand-engine | 1,000,000 | 3 | 0.45 | 2.236 | 280 |
| DuckDB SQL | 1,000,000 | 3 | 0.26 | 3.910 | 263 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 0.44 | 2.257 | 259 |
| Faker | 1,000,000 | 3 | 5.15 | 0.194 | 430 |
| Mimesis | 1,000,000 | 3 | 4.74 | 0.211 | 430 |
| rand-engine | 10,000,000 | 3 | 4.02 | 2.489 | 326 |
| DuckDB SQL | 10,000,000 | 3 | 2.38 | 4.206 | 346 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 4.43 | 2.257 | 1018 |
| rand-engine | 100,000,000 | 1 | 39.25 | 2.548 | 326 |
| DuckDB SQL | 100,000,000 | 1 | 28.27 | 3.537 | 1085 |

- DuckDB SQL was 1.7× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was quicker than rand-engine by less than 5% at 1,000,000 rows.
- DuckDB SQL was 1.7× quicker than rand-engine at 10,000,000 rows.
- DuckDB SQL was 1.4× quicker than rand-engine at 100,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- hand-written NumPy + pyarrow, 100,000,000 rows: builds the whole table in memory; not run at this size
- Faker, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows

## CSV

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 0.36 | 2.785 | 227 |
| DuckDB SQL | 1,000,000 | 3 | 0.27 | 3.717 | 119 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 0.34 | 2.900 | 218 |
| Faker | 1,000,000 | 3 | 7.08 | 0.141 | 430 |
| Mimesis | 1,000,000 | 3 | 6.82 | 0.147 | 430 |
| rand-engine | 10,000,000 | 3 | 3.22 | 3.106 | 268 |
| DuckDB SQL | 10,000,000 | 3 | 3.43 | 2.917 | 198 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 3.53 | 2.835 | 1018 |
| rand-engine | 100,000,000 | 1 | 31.68 | 3.156 | 268 |
| DuckDB SQL | 100,000,000 | 1 | 25.94 | 3.856 | 972 |

- DuckDB SQL was 1.3× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was quicker than rand-engine by less than 5% at 1,000,000 rows.
- DuckDB SQL was 1.2× quicker than rand-engine at 100,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 10,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- hand-written NumPy + pyarrow, 100,000,000 rows: builds the whole table in memory; not run at this size
- Faker, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows
- Mimesis, 100,000,000 rows: makes every value in Python, so it takes much longer; not run above 1,000,000 rows

## JSON Lines

| tool | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| rand-engine | 1,000,000 | 3 | 2.54 | 0.394 | 605 |
| DuckDB SQL | 1,000,000 | 3 | 0.33 | 3.044 | 134 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 2.53 | 0.395 | 1089 |
| Faker | 1,000,000 | 3 | 7.14 | 0.140 | 1076 |
| Mimesis | 1,000,000 | 3 | 6.70 | 0.149 | 1075 |
| rand-engine | 10,000,000 | 3 | 25.14 | 0.398 | 776 |
| DuckDB SQL | 10,000,000 | 3 | 5.86 | 1.706 | 212 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 26.69 | 0.375 | 9288 |

- DuckDB SQL was 7.7× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was quicker than rand-engine by less than 5% at 1,000,000 rows.
- DuckDB SQL was 4.3× quicker than rand-engine at 10,000,000 rows.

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
| rand-engine | 1,000,000 | 3 | 4.07 | 0.245 | 136 |
| DuckDB SQL | 1,000,000 | 3 | 1.29 | 0.776 | 145 |
| hand-written NumPy + pyarrow | 1,000,000 | 3 | 3.70 | 0.270 | 128 |
| Faker | 1,000,000 | 3 | 4.87 | 0.205 | 124 |
| Mimesis | 1,000,000 | 3 | 4.51 | 0.222 | 124 |
| rand-engine | 10,000,000 | 3 | 40.16 | 0.249 | 136 |
| DuckDB SQL | 10,000,000 | 3 | 12.22 | 0.818 | 145 |
| hand-written NumPy + pyarrow | 10,000,000 | 3 | 36.24 | 0.276 | 128 |
| rand-engine | 100,000,000 | 1 | 413.10 | 0.242 | 136 |
| DuckDB SQL | 100,000,000 | 1 | 121.08 | 0.826 | 148 |
| hand-written NumPy + pyarrow | 100,000,000 | 1 | 365.86 | 0.273 | 128 |

- DuckDB SQL was 3.2× quicker than rand-engine at 1,000,000 rows.
- hand-written NumPy + pyarrow was 1.1× quicker than rand-engine at 1,000,000 rows.
- DuckDB SQL was 3.3× quicker than rand-engine at 10,000,000 rows.
- hand-written NumPy + pyarrow was 1.1× quicker than rand-engine at 10,000,000 rows.
- DuckDB SQL was 3.4× quicker than rand-engine at 100,000,000 rows.
- hand-written NumPy + pyarrow was 1.1× quicker than rand-engine at 100,000,000 rows.

Not measured:

- Faker, 10,000,000 rows: measured at 1,000,000 rows only
- Mimesis, 10,000,000 rows: measured at 1,000,000 rows only
- Faker, 100,000,000 rows: measured at 1,000,000 rows only
- Mimesis, 100,000,000 rows: measured at 1,000,000 rows only

## Chunk size

`maxRowsPerBatch` is how many rows rand-engine generates and writes at a time; `one frame` is the whole table at once. Here rand-engine writes 10,000,000 rows to Parquet. The tables above set no chunk size: rand-engine picks one from its memory limit.

![Rows per microsecond of rand-engine by chunk size](bench-chunk-curve.svg)

| maxRowsPerBatch | rows | runs | seconds | rows/µs | peak MB |
|---|--:|--:|--:|--:|--:|
| 10,000 | 10,000,000 | 3 | 8.09 | 1.236 | 146 |
| 100,000 | 10,000,000 | 3 | 5.09 | 1.963 | 156 |
| 1,000,000 | 10,000,000 | 3 | 4.15 | 2.408 | 322 |
| one frame | 10,000,000 | 3 | 4.50 | 2.223 | 1140 |


## Raw data

- [benchmark.json](benchmark.json): every run of every cell on this page.
- [Internal speed record](https://github.com/marcoaureliomenezes/rand_engine/blob/master/benchmarks/record/BENCHMARKS.md): rand-engine against its own previous release, on the methods that release can run.
- [speed.py](https://github.com/marcoaureliomenezes/rand_engine/blob/master/benchmarks/speed.py): the program that writes that record.
