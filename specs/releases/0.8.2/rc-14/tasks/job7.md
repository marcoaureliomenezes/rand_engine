# Job 7 — the stream tests on a coarse clock

Wave 4, beside Job 4; waited on Jobs 2 and 5. FR106 (D15; intake 522, 524). Added after the push of `e1bc55f` was red on Windows 3.11 and 3.12. Tests only. Reviewed APPROVED at `395e812`, then with J7.T2. The tasks are the commits that landed.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J7.T1 | sr | AC106.6 | `tests/test_5_files_write_stream.py`, `tests/test_5_memory_budget.py`, `specs/bugs/BUGS.jsonl` | bug `stream-tests-count-one-pass-from-a-zero-timeout` (`b5bdcdf`, `814d3cd`, `a1108b0`) | — |
| J7.T2 | sr | AC106.6 | `tests/test_5_files_write_stream.py` | the tests read the clock the writer uses (`50e7220`) | J7.T1 |
