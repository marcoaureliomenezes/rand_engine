# Job 2 — the end-to-end harness

Wave 1. FR101, D102.1-D102.3. One agent, `wt-main`. `benchmarks/speed.py` does not change (AC101.4). The committed page is Job 4's.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J2.T1 | sr | AC101.1-AC101.3, AC102.2 | `tests/test_endtoend.py` | RED `test(J2.T1)` | — |
| J2.T2 | sr | AC101.1-AC101.3, AC102.2 | `benchmarks/endtoend.py` | the harness and renderer | J2.T1 |
| J2.T3 | sr | AC101.5 | `.github/workflows/benchmarks.yml` | the new job; `--out` of the record | J2.T2 |
| J2.T4 | sr | AC101.4 | `benchmarks/comparison.py`, `benchmarks/comparison-requirements.txt`, `.github/workflows/comparison.yml`, `tests/test_comparison.py` | deleted (ruling 57): the test file in a `test(J2.T4)` commit, the three others in the next | — |
| J2.T5 | sr | AC101.2, AC102.2 | `tests/test_endtoend.py`, `benchmarks/endtoend.py`, `.github/workflows/benchmarks.yml` | DuckDB reads a table of row numbers so its threads share the work (D9); Faker 40.83.0 (D12); true gap and stop reasons; a lead under 5 % has no ratio (`7c5751b`, `eae3cf4`, `8e0b000`, `32f99c0`) | J2.T2 |
| J2.T6 | sr | AC101.2 | `tests/test_endtoend.py`, `benchmarks/endtoend.py` | one column recipe for Faker and Mimesis (D13) (`2735df5`, `943655e`) | J2.T5 |
| J2.T8 | sr | AC101.3 | `tests/test_endtoend.py`, `benchmarks/endtoend.py` | the records gap of Faker and Mimesis has a neutral reason (`c96e7f7`, `415b1f5`) | J2.T6 |

J2.T5 to J2.T9 were added after approval (reviews: REJECTED at rounds 1, 2 and 4, APPROVED at rounds 3 and 5, `e1bc55f`); where the text below differs from them, they hold.

- J2.T7 and J2.T9 (sr, AC106.7, D14), left out of the table because their files are Job 1's in the same wave: `rand_engine/main/data_generator.py` and `tests/test_6_stream_objects.py`, written after Job 1 had merged. J2.T7 casts the text columns of a stream to `object` (`d217d46`, `d56669f`, `09a2fe0`); J2.T9 casts each column on its own, from 300 rows only (`2984103`, `e1bc55f`).

## Interface of `benchmarks/endtoend.py`

Imports only the standard library at module level; a tool's library is imported inside its child. `sys.path.insert(0, <its folder>)`, then `from speed import SINK_SPEC`.

- `TOOLS = ("rand-engine", "duckdb", "numpy", "faker", "mimesis")`; `OUTPUTS = ("parquet", "csv", "json", "records")`; `SIZES = (10**6, 10**7, 10**8)`; `CHUNKS = (10_000, 100_000, 1_000_000, None)`.
- `grid() -> list[tuple[str, str, int, str | None]]`: 60 entries `(tool, output, rows, reason)`; reason `None` = run. Planned (36): rand-engine and duckdb: all outputs at 1M and 10M, `parquet`, `csv` at 100M; numpy: all at 1M and 10M; faker, mimesis: all at 1M. Reasons, verbatim: numpy 100M `builds the whole table in memory; not run at this size`; faker and mimesis above 1M `builds one row per Python call; not run above 1,000,000 rows`; rand-engine and duckdb 100M `json` `the file does not fit the runner's disk`, `records` `not run: it would take most of the run's time`.
- `run_cell(tool, output, rows, chunk=None, runs=1) -> dict`: `{"tool","output","rows","chunk_rows","samples":[{"seconds","peak_bytes","rows"}],"reason"}`. Each sample is one child: `[sys.executable, __file__, "--cell", tool, output, str(rows), "--dir", <new temporary folder>]` plus `--chunk N`; env adds the repo root first in `PYTHONPATH` (and `PYTHONIOENCODING=utf-8`); timeout 1800 s; the folder is removed after. A non-zero exit or timeout ends the cell: `samples` `[]`, `reason` the last stderr line, or `killed (exit <code>)`.
- Child: imports, then `start = time.perf_counter()`, then generate and write (or consume), stop; then `peak_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024` (kB on Linux, the job's runner); then count rows from the file (parquet: `metadata.num_rows`; csv: newlines minus 1; json: newlines; read in 1 MB blocks). One JSON line on stdout: `{"seconds","peak_bytes","rows","threads"}` (`threads` only for duckdb). At module level `try: import resource` / `except ImportError: resource = None`, and then `peak_bytes` is `None`.
- `run(cells, chunks, out, budget_minutes) -> dict`: `cells` as `grid()`'s, `chunks` a list of chunk values for the curve (rand-engine, parquet, `10**7` rows). Order: 1M cells, curve, 10M, 100M. Three samples below 100M and for the curve, one at 100M. A cell not started when the budget is spent gets reason `not run: the run's time budget was spent`. After every cell it writes `out/benchmark.json`; at the end it writes `render(data)`.
- `render(data) -> dict[str, str]`: `benchmark.md`, `bench-rows-per-us.svg`, `bench-peak-memory.svg`, `bench-chunk-curve.svg`. No clock, no environment read. Written with `encoding="utf-8", newline="\n"`.
- `main(argv=None)`: `--out DIR` (default `out/`), `--budget-minutes` (90); `--render FILE` renders that JSON into `--out`; `--cell` is the child.

## JSON

```json
{"commit": "<GITHUB_SHA, else git rev-parse HEAD>",
 "machine": {"cpu": "...", "cores": 4, "memory_bytes": 0, "os": "platform.platform()", "runner": "<RUNNER_NAME, else local>"},
 "versions": {"python": "", "rand-engine": "", "numpy": "", "pandas": "", "pyarrow": "", "duckdb": "", "mimesis": "", "faker": ""},
 "tools": {"rand-engine": {"threads": 1, "memory_limit": "1GB"}, "duckdb": {"threads": 4, "memory_limit": "1GB"},
           "numpy": {"threads": 1, "memory_limit": null}, "faker": {"threads": 1, "memory_limit": null}, "mimesis": {"threads": 1, "memory_limit": null}},
 "cells": [], "curve": []}
```
`cells` holds all 60 (absent ones: `samples` `[]`, their reason); `curve` one `run_cell` result per chunk. A missing package is `"not installed"`; `cpu` from `/proc/cpuinfo` `model name`, else `platform.processor()`; `memory_bytes` from `os.sysconf` where it exists, else `null`. No host name is read. rand-engine's one thread was measured (CPU/wall 1.00 writing each format, load 2).

## The tools (the six columns of `SINK_SPEC`; seed 42)

- rand-engine: `DataGenerator(SINK_SPEC, seed=42)`; files `.size(rows).write.format(f).save(path)`, with `.option("maxRowsPerBatch", chunk)` for the curve; records `islice(.size(10_000).stream_dict(), rows)`.
- duckdb: `set memory_limit='1GB'`, `set temp_directory` to the cell's folder, `select setseed(0.42)`; `select uuid()::varchar customer_id, (18+floor(random()*63))::int age, <cities>[1+floor(random()*7)::int] city, round(1500+500*sqrt(-2*ln(1-random()))*cos(2*pi()*random()),2) total_spent, random()<0.15 is_premium, strftime(date '2020-01-01'+floor(random()*2130)::int,'%Y-%m-%d') registration_date from range(N)`; files `copy (…) to '<path>' (format parquet|csv|json)`; records `fetchmany(10000)` and one `dict(zip(names, row))` per row; `threads` from `select current_setting('threads')`.
- numpy (the hand-written code): `default_rng(42)`; `uuid4` text from random bytes written into a `(n, 36)` `uint8` array of hex digits and dashes, version and variant bits set; `integers(18, 81, dtype=int32)`; city indexes into a `pa.DictionaryArray` cast to string; `round(normal(1500, 500), 2)`; `random(n) < 0.15`; days `datetime64` cast to string. Files: `pq.write_table`, `pyarrow.csv.write_csv`, `to_pandas().to_json(orient="records", lines=True)`; one frame. Records: 10,000 rows at a time, `to_pylist()`.
- faker: `Faker()`, `Faker.seed(42)`; `uuid4`, `random_int(18, 80)`, `random_element`, `random.gauss` rounded to 2, `pybool(truth_probability=15)`, `date_between(date(2020,1,1), date(2025,10,30)).isoformat()`. mimesis: `Field(Locale.EN, seed=42)` for uuid, `integer_number`, `choice`; `m.get_random_instance()` for gauss, the boolean and the day offset. Both: files `pd.DataFrame(rows)` then `to_parquet`, `to_csv(index=False)`, `to_json(orient="records", lines=True)`; records: one dict per row.

## Page

Front matter `description: Measured rows per microsecond and peak memory of rand-engine, DuckDB, NumPy, Faker and Mimesis, with hardware, settings, losses and gaps.`, then `# Benchmark`, then:

1. `## What was run`: the six columns; end to end, clock after imports; mean of the samples, `100,000,000` rows once; repeat with `python benchmarks/endtoend.py --out out/`, and time your own machine with `rand-engine benchmark`.
2. `## Machine and versions`: commit, CPU, cores, memory, OS, runner, every version.
3. `## Settings`: table `tool | threads | memory limit`; one sentence: DuckDB uses every thread of the runner, rand-engine one.
4. `## Parquet`, `## CSV`, `## JSON Lines`, `## Records (Python dicts)`: table `tool | rows | runs | seconds | rows/µs | peak MB` (`.2f`, `.3f`, `.0f`; MB = 1e6 bytes; peak = largest sample; `—` when null). Under it, for each size, each tool with a lower mean than rand-engine: `<Tool> was <r:.1f>× quicker than rand-engine at <rows:,> rows.` (`r` = rand-engine seconds / its seconds), or `No other tool was quicker than rand-engine.`; then `- <Tool>, <rows:,> rows: <reason>` for each cell without samples.
5. `## Chunk size`: table of the curve (`maxRowsPerBatch`, `one frame` for null) and the two charts' data.
6. `## Raw data`: `[benchmark.json](benchmark.json)`, `…/blob/master/benchmarks/record/BENCHMARKS.md`, `…/blob/master/benchmarks/speed.py` (absolute GitHub URLs).

Tool labels: `rand-engine`, `DuckDB SQL`, `hand-written NumPy + pyarrow`, `Faker`, `Mimesis`. Never `fast`, `slow`, `fastest`, `ceiling`. No figure that is not in the JSON. Charts: one `_bars(title, [(label, value)]) -> str` of horizontal `<rect>` and `<text>`; rows/µs and peak MB at 10,000,000 rows per output and tool; the curve's rows/µs. Each is shown with `![<what it shows>](name.svg)` above the table that holds its figures.

## Workflow

Existing job: `--out benchmarks/record/` on the `speed.py` line; `docs/BENCHMARKS.md`, `docs/benchmarks.json` in the summary, comment and upload steps become `benchmarks/record/…`. Nothing else. New job:

```yaml
  endtoend:
    name: Public benchmark
    if: github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    timeout-minutes: 120
    steps:
      # checkout (persist-credentials: false), setup-python 3.12, pip install poetry==2.5.1
      - run: poetry install --no-interaction
      - run: poetry run pip install duckdb==2.0.1 mimesis==23.0.0 faker==28.4.1
      - run: poetry run python benchmarks/endtoend.py --out out/
      - uses: actions/upload-artifact@v4
        if: ${{ !cancelled() }}
        with: {name: benchmark-page, path: out/}
```

## Tests (`tests/test_endtoend.py`)

- AC101.1: parametrize rand-engine and numpy by the four outputs, `run_cell(…, 1000)`: `reason is None`, one sample, `seconds > 0`, `rows == 1000`, and `peak_bytes > 0 if harness.resource else peak_bytes is None` (no skip).
- AC101.2: `run([("nope", "csv", 10, None)], [], tmp_path, 5)`: the cell has a reason and no sample; `benchmark.json` exists.
- AC101.3: `grid()` against a literal built from D101.2's table; every absent entry has a non-empty reason.
- AC102.2: a literal data dict (rand-engine 3.0 s and DuckDB 1.0 s on one output, one absent cell): the page holds DuckDB's row, `3.0×`, the reason, the threads and memory limits, CPU, memory and versions.

## Checks

`pytest tests/test_endtoend.py tests/test_benchmarks.py`; `git diff --stat <base>..HEAD -- benchmarks/speed.py` prints nothing; `git grep -nE 'comparison(\.py|\.yml|-requirements)' -- . ':!specs' ':!CHANGELOG.md' ':!docs'` prints nothing (`docs/comparison.md` leaves in Job 3, so AC101.4's full grep holds after Job 3 merges).
