# Job 4 — publish the measured page

Wave 2; waits on Jobs 1-3 and the dispatch (PLAN §2). FR102, D100.2-D100.3 for the benchmark page. One agent, `wt-main`. Input `O` (`.dadaia/reports/rand-engine/rc14-dispatch/`): `page/`, `record/`, `run.json`. No figure is typed or edited by hand.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | jr | AC102.1, AC102.5, AC103.3 | `tests/test_endtoend.py`, `tests/test_benchmarks.py`, `tests/test_docs.py` | RED `test(J4.T1)` | — |
| J4.T2 | jr | AC102.1, AC102.3 | `docs/benchmark.md`, `docs/benchmark.json`, `docs/bench-rows-per-us.svg`, `docs/bench-peak-memory.svg`, `docs/bench-chunk-curve.svg` | the artifact's five files, byte for byte | J4.T1 |
| J4.T3 | jr | AC102.5 | `benchmarks/record/BENCHMARKS.md`, `benchmarks/record/benchmarks.json`, `docs/BENCHMARKS.md`, `docs/benchmarks.json` | the new record in; the two old files deleted | J4.T1 |
| J4.T4 | jr | AC102.4, AC100.2, AC100.3 | `mkdocs.yml`, `rand_engine/llms.txt`, `scripts/docs_site.py`, `docs/why.md`, `docs/explanation.md` | nav, redirect, raw names, links | J4.T2, J4.T3 |
| J4.T5 | jr | AC104.1, AC105.3 | `docs/methods.md`, `CHANGELOG.md`, `docs/why.md` | the owed items (D16): the Keys link, the CHANGELOG line of `stream_dict`, plainer sentences (`5c8227a`, `963e476`) | J4.T4 |

The dispatch was run 52043355709 on `e1bc55f`. Reviewed APPROVED at `963e476`.

- Tests: `test_endtoend.py`: `render(json.loads(docs/benchmark.json))` equals the four committed files (`read_text`, UTF-8), and the page holds a link ending `benchmarks/speed.py`. `test_benchmarks.py:408` `TERMINAL_HEAD` = `run.json`'s `headSha` (`TERMINAL_BASE` as the record says), `:414` path `benchmarks/record/benchmarks.json`; no other assert. `test_docs.py`: the Why test's `"BENCHMARKS.md"` becomes `"benchmark.md"`; `SPEED_SCAN` gains `docs/benchmark.md`; AC100.3 gains `/docs/BENCHMARKS.md` = `docs/benchmark.md`, and `benchmarks.json` and `docs/benchmarks.json` of the public output = `docs/benchmark.json`.
- `mkdocs.yml`: `Benchmarks: benchmark.md`; redirect `BENCHMARKS.md: benchmark.md`.
- `docs_site.py`: `"BENCHMARKS": "benchmark"` in `RENAMED`; copy `docs/benchmark.json` to `public/benchmarks.json` and `public/docs/benchmarks.json`.
- `llms.txt`: the Benchmarks line names `/benchmark/`, "measured end to end against DuckDB, NumPy, Faker and Mimesis".
- `why.md`, `explanation.md`: links to `benchmark.md`.
- Checks: `pytest tests/test_endtoend.py tests/test_benchmarks.py tests/test_docs.py tests/integrations/test_eval_tasks.py`; the strict build and `site/BENCHMARKS/index.html`; AC100.4's greps; quoted: `run.json` (id, conclusion, wall time) and `git diff --stat <headSha>..HEAD -- 'rand_engine/**/*.py' benchmarks/endtoend.py` printing nothing. If it prints, or a record test is red, stop and hand back.
