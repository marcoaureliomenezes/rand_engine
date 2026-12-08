# Job 4 — seed per column (wave 2)

Waits on: Job 1.

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J4.T1 | sr | AC64.2, AC64.3 | `tests/test_2_data_generator.py`, `tests/fixtures/f2_seed_oracle.py` | RED, named as ADR 0004's `measured_by`: `test_column_values_are_independent_of_other_columns`, `test_chunked_get_df_equals_one_call_for_the_thirteen_methods`, `test_poisson_and_zipf_are_not_chunk_invariant`, `test_max_rows_per_batch_files_equal_get_df`; the oracle drives `NPCore.gen_*` with the documented per-column streams |
| J4.T2 | sr | AC64.6 | `tests/test_2_data_generator.py` | `GOLDEN_SHA256` (19 entries) and the multi-column golden `:565-608` rewritten from the oracle, in a `test(J4.T2)` commit whose body names the `seed-per-column` ruling and its words |
| J4.T3 | sr | AC64.2, AC64.3 | `rand_engine/main/data_generator.py`, `rand_engine/main/_rand_generator.py` | per-column generator pairs, modifier stream, signatures; net lines <= 0 |
| J4.T4 | sr | AC64.6, AC67.5 | `README.md`, `tests/test_1_advanced_validator.py`, `tests/test_1_common_validator.py`, `tests/test_3_advanced_rand_specs.py`, `tests/test_4_advanced_rand_specs.py`, `tests/test_4_common_rand_specs.py`, `tests/test_4_rand_specs_helpers.py`, `tests/test_5_empty_schema.py`, `tests/test_5_file_batches_formats.py`, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`, `tests/test_6_stream_objects.py` | re-pin each test red after J4.T3 from the oracle (a file green after T3 is not touched), the two validator files included (seeded literals at `test_1_common_validator.py:692-696`, `test_1_advanced_validator.py:973,:985,:1021`; J5.T9 deletes or rewrites them later); re-record the three README `text` blocks from a run; each commit names the ruling |
| J4.T5 | jr | AC64.6 | `tests/AGENTS.md` | only on ruling R8, option (a): line 18 of "Golden seeded outputs" reads "the job merge that changes generation output carries the rewritten golden, its body stating why"; a `docs(law)` commit |

`tests/AGENTS.md:18` says the commit that changes generation output rewrites the golden in the same commit; `worktrees/AGENTS.md` §2 step 1 refuses an implementation commit that touches `tests/`, and AC64.6 cannot amend repo law. Job 4 is not dispatched before ruling R8 (PLAN section 5): T1-T4 are option (b), the golden a `test(...)` commit (T2) before the implementation (T3), the job merge the unit that goes green; T5 is option (a), the law amended. A file outside the W: list that is red after T3 stops the job; the main thread amends this PLAN, nothing is edited silently. `tests/test_8_consistency.py` is not in W: (AC64.5).

Done when, per task: `verify:`; `python -m pytest -q -p no:cacheprovider tests/test_2_data_generator.py tests/test_8_consistency.py tests/test_docs.py`; `git diff <base>...HEAD -- tests/test_8_consistency.py` is empty; the four named tests of J4.T1 pass; `git grep -n 'self._rng' -- rand_engine` prints nothing.
