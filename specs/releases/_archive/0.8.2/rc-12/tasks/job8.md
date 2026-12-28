# Job 8 — `gen_dates` at the date-only speed class

Wave 3; waits on Jobs 4 and 6 (`speed.py` contract; the `_np_core.py` merge order weights, dates, types). Tasks run in series. B22: the speed is read from the Benchmarks run of this candidate's push; no task runs `benchmarks/speed.py`. Stop rule (B1, B22): after J8.T2 a scratch probe (best of 5, scratch dir, no tracked file) times `date_text` with the default format and with `%Y-%m-%d %H:%M:%S` at 1M and 10M rows on this tree and on the base tree the dispatch names; any ratio above 1.3 stops: hand back to the main thread with the numbers. D82.2's target (about 6x faster at 1M for the time format) is reported beside it, never a gate. Ruling 30 approves `gen_dates` by name.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J8.T1 | sr | AC82.1 | `tests/test_0_np_core.py` | Harden the contract before the rebuild (green before and after, since the property being kept is the values; the speed has no unit test): `test_gen_dates_equals_per_row_utc_strftime` gains the formats `%Y-%m-%d %H:%M:%S`, `%H:%M`, `%d/%m/%Y %H`, `%Y%m%d%H%M%S` over `1901-01-01`..`2300-12-31` and `1969-12-31`..`1970-01-02`, and a size below the distinct count; each equals the per-row UTC `strftime`. `test_golden_seeded_output[date_text]` is untouched. | — |
| J8.T2 | sr | AC82.1 | `rand_engine/core/_np_core.py` | REBUILD `gen_dates` (:240-249) with `_format_dates` (:107-121): render each run of directives once per distinct day or second of day and gather; the date-only shortcut folds into the same function; when the distinct count exceeds the rows, format directly. Literals of every existing date test unchanged. Owner T1 and the golden. | J8.T1 |
| J8.T3 | sr | AC82.2 | `tests/test_benchmarks.py` | RED: a named `VARIANTS` entry (method `date_text`, override `date_format` `%Y-%m-%d %H:%M:%S`): `serve` resolves it to method plus kwarg overrides; `plan_keys` accepts a variant whose method is a head key; `compare` compares it to base when the method is in base; the inventory has the row at 1M and 10M; its two keys join `UNRECORDED` (B22). | J8.T2 |
| J8.T4 | sr | AC82.2 | `benchmarks/speed.py` | `VARIANTS` and the `date_text` time-format row (:40, :59 neighbours). Owner T3. | J8.T3 |

Net-line estimate (source): about -20 in `_np_core.py`, +25 in `speed.py`.

Delivered where it differs from a row (the reconcile, 2026-12-15; reasons: the grill record of the PLAN's Sources, under each ruling id, and SPEC §7; the approved rows above stay as written):

- J8.T2 (B40; the stop rule fired at 5f3741a: default format 1.64x at 1M rows): reworked in the same tree by a second `refactor(J8.T2)` commit, one mechanism for every run, the renderer of the base kept, no path that returned a result on the base may raise above 2 GB of text; no row joined the exempt set. The job file's line estimate (about -20) was the main thread's definition error; the delivered net is +13 (accepted).
