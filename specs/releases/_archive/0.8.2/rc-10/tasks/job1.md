# Job 1 — pins (wave 1)

Waits on: —.

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J1.T1 | sr | AC64.1 | `tests/test_0_np_core.py` | rng-injected `default_rng(seed)` hashes for `gen_ints`, `gen_booleans`, `gen_unix_timestamps`, `gen_distincts_prop`, and the value of `gen_constant`; ~25 lines |
| J1.T2 | sr | AC64.1 | `tests/test_0_py_core.py` | the same for `gen_distincts_map`, `gen_distincts_multi_map`, `gen_distincts_map_prop`, `gen_complex_distincts`; ~25 lines (these four are `PyCore`, tested in this file; the as-is put all nine in `test_0_np_core.py`) |

Done when, per task: `verify:`; `python -m pytest -q -p no:cacheprovider tests/test_0_np_core.py tests/test_0_py_core.py`; the new pins pass on today's code and no existing assert in either file changes.
