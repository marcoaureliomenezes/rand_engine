# Job 6 — `rand-engine benchmark`

Wave 2; waits on Jobs 1 and 4. FR94. Test tree (T1), then source tree (T2).

Contract (`rand_engine/cli.py`): subcommand `benchmark`, help `time parquet, csv and json writes on this machine under a memory budget`; one option `--max-memory` (default `"1GB"`, the text `DataGenerator(max_memory=)` takes). Module constant `BENCHMARK_ROWS = {"parquet": 2_000_000, "csv": 2_000_000, "json": 500_000}`. In a `tempfile.TemporaryDirectory()`, per format: `gen = DataGenerator(RandSpecs.customers(), seed=42, max_memory=args.max_memory).size(rows)`, `plan = gen.plan(fmt)`, time `gen.write.format(fmt).save(<folder>/benchmark.<fmt>)` with `time.perf_counter`, print one line of five fields, no header line: `f"{fmt} rows={rows} chunk_rows={plan['chunk_rows']} rows_per_us={rows / seconds / 1e6:.2f} est_peak_mb={plan['peak_bytes'] // 10**6}"`. No memory reading, no file left. `RandEngineError` and `OSError` print `error: …` on stderr and exit 1, as `generate` does.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J6.T1 | sr | AC94.1, AC94.2 | `tests/test_9_cli.py` | RED, `test(J6.T1)`: with `cli.BENCHMARK_ROWS` patched to 200_000 rows per format and `--max-memory 151MB`, exit 0; exactly three lines of five fields, in the order parquet, csv, json, each with `rows=200000`, `chunk_rows` equal to `plan(format)["chunk_rows"]` of the same spec and budget, and a positive rate; no file left in the working directory. The same at `--max-memory 256MB`. `--max-memory abc` exits 1 with one `error: max_memory must be …` line. | — |
| J6.T2 | sr | AC94.1-AC94.3 | `rand_engine/cli.py` | The contract above, about 30 lines. | J6.T1 |

Hand-back quotes the wall time of one default run (under 60 s, AC94.3).
