# Job 7 — weights, the map and Spark

Wave 3; waits on Job 6 (`_alias_draw`, the oracle, `test_2_data_generator.py`). Tasks run in series. Oracle and preconditions as Job 6; the oracle is imported from `tests/fixtures/f2_seed_oracle.py` (read only here). The `10**9` tests are written only after the rebuild they test and never run on the old expansion. Stop rule (B1, B22, B23): after J7.T3 a scratch probe (best of 5, scratch dir, no tracked file, not `benchmarks/speed.py`) times `weighted_choice_map` at 1M and 10M rows on this tree and on the base tree the dispatch names; a ratio above 1.3 stops: hand back to the main thread with the numbers unless the dispatch states the rows are in the exempt set (the operator's answer to SPEC section 6 item 4); the Benchmarks run of the push judges after.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J7.T1 | sr | AC78.2, AC78.4 | `tests/test_0_py_core.py` | RED `test_weighted_map_frequencies_are_within_four_sigma_of_their_shares`, `test_map_prop_values_equal_the_independent_oracle` (pairs flattened across categories, an oracle draw per row). Table row `:377`, `:415` `map_prop` value pins re-pinned from the oracle. | — |
| J7.T2 | sr | AC78.2 | `tests/test_0_spark_core.py` | RED `test_spark_weighted_frequencies_follow_fractional_weights` (weights `{"a": 0.1, "b": 0.3, "c": 0.0, "d": 0.6}`, 4 sigma, a zero weight never appears). | J7.T1 |
| J7.T3 | sr | AC78.2, AC78.4 | `rand_engine/core/_py_core.py` | REBUILD `PyCore.gen_distincts_map_prop`: `_level_columns(rows, size, rng, weights=None)`, `idx = rng.integers(...)` if `weights is None` else `_alias_draw(...)` (one ternary; the two other `gen_*` bodies unchanged); no per-category expansion. Reach `_alias_draw` as `_py_core.py` already reaches `NPCore` (grep first). Owner T1. | J7.T2, J7.T7 |
| J7.T4 | jr | AC78.3 | `tests/test_0_py_core.py` | `test_a_map_weight_of_1e9_draws_without_a_list` (`tracemalloc` peak below 1 MiB). After T3. | J7.T3 |
| J7.T5 | sr | AC78.2, AC78.3 | `rand_engine/core/_spark_core.py` | REBUILD `SparkCore.gen_distincts_prop` (:80-82): cumulative thresholds `cum / cum[-1]`, one aux `F.rand()` column, `idx = F.size(F.filter(F.array(*thresholds), lambda t: t <= aux))`, `K = 1` is `F.lit(0)`, then the five-line broadcast-pool join duplicated from `gen_distincts`, which stays untouched. Owner T2. | J7.T4 |
| J7.T6 | jr | AC78.3 | `tests/test_0_spark_core.py` | `test_a_weight_of_1e9_collects_ten_rows` (weights `{"a": 10**9, "b": 1}`). After T5. | J7.T5 |
| J7.T7 | sr | AC78.4 | `tests/test_2_data_generator.py` | RED re-pin. Table row `GOLDEN_SHA256["weighted_choice_map"]` (:584) from `alias_oracle` over the documented streams; the correlated methods stay outside the chunk list. Run before T3 lands (it is red then). | J7.T1 |

Net-line estimate (source): about +10.
