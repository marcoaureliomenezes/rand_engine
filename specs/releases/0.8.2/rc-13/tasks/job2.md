# Job 2 — small integer types are chunk-invariant

Wave 1. FR90. Test tree (T1), then source tree (T2). Operator ruling 45 approves `NPCore.gen_ints` by name; keep its style (2-space indentation, one-line guards).

Cause: `rand_engine/core/_np_core.py:205` draws with `dtype=int_type`; for `int8`, `uint8`, `int16`, `uint16` NumPy buffers 32-bit words and drops the rest at the end of each call. A draw in `int32` keeps them in the generator state.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J2.T1 | sr | AC90.1, AC90.2 | `tests/test_0_np_core.py` | RED, subject `test(integer-small-int-values-depend-on-batch-size): …`. Two asserts per type with seed 1: ten calls of 100 rows on one generator equal one call of 1000 (AC90.1; green today for `int16` and `uint16`), and the 20_000-row form below, which is red for all four. Also: dtype and `[min, max]` (AC90.2). Parametrized over `int8`, `uint8`, `int16`, `uint16`, `int32`, `int64`: with `min=0, max=100`, `gen_ints(20_000, ...)` on `np.random.default_rng(1)` equals the concatenation of calls of `min(1001, 20_000 - offset)` rows, offsets `range(0, 20_000, 1001)`, on a second `default_rng(1)`; dtype is `int_type`. The four small types are red today, `int32` and `int64` green. | — |
| J2.T2 | sr | AC90.1, AC90.2 | `rand_engine/core/_np_core.py` | `gen_ints` draws `int8/uint8/int16/uint16` with `dtype="int32"` and returns `.astype(int_type, copy=False)`; `int32`, `uint32`, `int64`, `uint64` keep their draw (do not use `np.promote_types`: `uint64` becomes float). Bounds outside a small type must still raise `ValueError` (`test_gen_ints_bounds_not_fitting_int_type_are_rejected`, :48): NumPy no longer checks them, and a zero-size draw does not either, so compare with `np.iinfo(int_type)` and `raise ValueError(f"min {min} and max {max} do not fit {int_type}")`. The values of the four types change once; no other method moves. Lineage first; the subject is `fix(bugs): integer-small-int-values-depend-on-batch-size — …` or the REBUILD shape of `gen_ints` it decides. | J2.T1 |

A seeded literal of a small-int column outside the SPEC's assert table stops the job; the main thread asks.

C5: the four seeded small-int literals (`tests/test_0_py_core.py:388`, `:389`, the pair renamed without "080"; `tests/test_1_spec_validator.py:562`, `:563`) are re-pinned in `f8b2456`, a `test(integer-small-int-values-depend-on-batch-size)` commit after the source commit (ruling 45).

## After the merge (on the `wt-rc`, not a job task)

`bugs.py resolve integer-small-int-values-depend-on-batch-size`; commit shape 4.
