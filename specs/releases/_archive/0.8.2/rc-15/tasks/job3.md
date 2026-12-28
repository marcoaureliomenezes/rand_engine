# Job 3 — booleans, the chunk floor, dead code, the benchmark harness

Wave 1. FR110, D111.1, FR115. One agent, `wt-main`. Tests first.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J3.T1 | sr | AC110.1 | `tests/test_0_np_core.py` | pin of the seeded booleans, green before and after | — |
| J3.T2 | sr | AC110.2 | `tests/test_5_memory_budget.py` | RED floor test; asserts of rows 7, 8, 9 | — |
| J3.T3 | sr | AC110.1, AC111.1 | `rand_engine/core/_np_core.py`, `rand_engine/core/_py_core.py` | D110.1, D111.1 | J3.T1 |
| J3.T4 | sr | AC110.2, AC110.3 | `rand_engine/file_handlers/_memory.py` | `MIN_CHUNK = 10_000` | J3.T2 |
| J3.T5 | sr | AC115.1 | `tests/test_endtoend.py` | RED grid, two sentences, small mode; row 10 | — |
| J3.T6 | sr | AC115.1, AC115.2 | `benchmarks/endtoend.py`, `docs/benchmark.md` | D115.1 to D115.4 | J3.T5 |

## Booleans, floor, dead code

- `NPCore.gen_booleans` (`_np_core.py:197`) is protected and approved by name (ruling 66): change its one body line to `return rng.random(size) < true_prob`, operator style, nothing else in any `gen_*` body. `test_0_np_core.py:939` already pins rate 0.3 by hash; add rates 0, 0.5, 1 with literals taken from the unchanged code.
- D111.1: `poisson_lam_supported` (`_np_core.py:59`, no caller) and the `__main__` blocks (`_np_core.py:323`, `_py_core.py:103`).
- Rows: 7, `(200_000, "parquet", 150_000_001, 10_000)` and `(…, 1, 10_000)`; 8, json and sqlite `(10_000, 20)`; 9, json `[10_000] * 20`, sqlite `[10_000] * 20`.
- AC110.2: 200,000 rows or more (at 100,000 nothing is sampled or cut) with `max_memory="100MB"` against `None`; Parquet by values and types (row groups differ, so bytes differ), CSV and JSON by bytes. No `zipf` or `compose` (values may differ above the budget).
- AC110.3, measured at `65b88fc` (as-is §4), 3M rows of `speed.SINK_SPEC`, 100MB: Parquet 7.60 s / 153 MB peak at floor 1,000, 2.28 s / 125 MB at 10,000; CSV 7.09 s to 1.72 s. Booleans: 0.129 s to 0.039 s for 10M.

## Harness

- Grid: drop the `records` gap at 100M, and let NumPy's in-memory reason cover its file outputs only; NumPy records are generated 10,000 at a time, so they fit. Row 10: `PLANNED` gains `("records",)` for NumPy and `records` for rand-engine and DuckDB at 10**8; the parametrized row `("numpy", "records", 10**8, …)` leaves.
- D115.2: the existing test of "less than 5%" uses single-sample cells and must not move. So: below 1.05 as today; from 1.05 to 1.10 with one sample on either side, "- DuckDB SQL and rand-engine were close at 100,000,000 rows (one run each)."; else the ratio. Today's one case is Parquet at 100M (1.051, printed "1.1×"). The line of the internal record in `render` says it compares only the methods the previous release can run.
- D115.3: `--small` runs rand-engine and NumPy at 1,000,000 rows, no curve, no DuckDB, Faker or Mimesis needed; the page's "To repeat the run" paragraph names it. Test: fake `run_cell`, call `main(["--small", "--out", …])`, assert the cells and that the page renders (no 10M cell, empty curve).
- D115.4: render with `python benchmarks/endtoend.py --render docs/benchmark.json --out <scratch>` and copy `benchmark.md` only; `docs/benchmark.json` and the three SVGs do not change. `benchmarks.yml` does not change.

## Checks

`pytest tests/test_0_np_core.py tests/test_1_catalog.py tests/test_2_data_generator.py tests/test_5_*.py tests/test_endtoend.py tests/test_benchmarks.py tests/test_docs.py`; `git grep -nE "poisson_lam_supported|__main__" -- rand_engine/core` (AC111.1). Quote net lines per directory and the AC110.3 medians of three with `uptime`.
