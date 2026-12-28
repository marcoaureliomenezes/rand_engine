# Job 4 — the benchmark contract

Wave 1; waits on Job 1. Tasks run in series. B22: this candidate does not re-record `docs/benchmarks.json`; no task runs `benchmarks/speed.py` as an official local run and none requires one; the push's Benchmarks run judges. The two pinned commits and the deciders test do not change. Precondition of J4.T3: the operator's approval of the SPEC carrying its table row.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J4.T1 | sr | AC78.6 | `tests/test_benchmarks.py` | RED `test_a_row_of_the_named_set_passes_at_twice_its_base_and_a_row_outside_it_fails` (`compare`) and `test_render_states_the_exempt_set` (the page names the set and "until the 1.0.0 tag"). Precondition: the set is written from the operator's rulings, the dispatch brief states which of two outcomes holds (ruling 33 only: the `weighted_choice` rows at 1M and 10M; or those plus the `weighted_choice_map` rows, SPEC section 6 item 4); the test pins that literal. | — |
| J4.T2 | sr | AC78.6 | `benchmarks/speed.py` | `EXEMPT` tuple of method names, checked in `compare` through `key(r)[0]`; `render` prints the header line stating the set and "exempt from the base gate until the 1.0.0 tag". The tuple is written from the same outcome as T1; no branch in code holds the answer. Owner `tests/test_benchmarks.py` (T1). | J4.T1 |
| J4.T3 | sr | AC79.8, AC80.7, AC81.5, AC82.2 | `tests/test_benchmarks.py` | Table row `test_committed_benchmark_artifact_has_every_inventory_row_at_1m_and_10m` (B22): compares the committed record with the inventory minus `UNRECORDED`, a named frozenset in the test file of `(method, rows)` keys added since the recorded head, empty now (this job adds no row); a test pins that every key of the set is an inventory key. Each later job that adds a row adds its key there in the same task that adds the row. The two pinned commits and the deciders test are untouched. | J4.T2 |

Net-line estimate: +30.
