# Job 6 — `rand-engine benchmark`

Wave 2; waits on Jobs 1 and 4. FR94. Test tree (T1), then source tree (T2).

Contract (`rand_engine/cli.py`): subcommand `benchmark`, help `time parquet, csv and json writes on this machine under a memory budget`; one option `--max-memory` (default `"1GB"`, the text `DataGenerator(max_memory=)` takes). Module constant `BENCHMARK_ROWS = {"parquet": 2_000_000, "csv": 2_000_000, "json": 500_000}`. In a `tempfile.TemporaryDirectory()`, per format: `gen = DataGenerator(RandSpecs.customers(), seed=42, max_memory=args.max_memory).size(rows)`, `plan = gen.plan(fmt)`, time `gen.write.format(fmt).save(<folder>/benchmark.<fmt>)` with `time.perf_counter`, print one line. First line, the header `format rows chunk_rows rows/us est_peak`; a row is `f"{fmt:<8} {rows:>9} {plan['chunk_rows']:>11} {rows / seconds / 1e6:>8.2f} {plan['peak_bytes'] // 10**6:>6} MB"`. No memory reading, no file left. `RandEngineError` and `OSError` print `error: …` on stderr and exit 1, as `generate` does.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J6.T1 | sr | AC94.x | `tests/test_9_cli.py` | RED, `test(J6.T1)`: with `cli.BENCHMARK_ROWS` patched to 200_000 rows per format and `--max-memory 151MB`, exit 0; the header tokens are literal; three rows in the order parquet, csv, json, each with `rows` 200000, `chunk_rows` below 200000 and a positive rate; the working directory stays empty. `--max-memory lots` exits 1 with one `error: max_memory must be …` line. | — |
| J6.T2 | sr | AC94.x | `rand_engine/cli.py` | The contract above, about 30 lines. | J6.T1 |
