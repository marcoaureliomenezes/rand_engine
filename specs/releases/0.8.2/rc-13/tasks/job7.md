# Job 7 — the names 1.0 freezes

Wave 2; waits on Job 4. FR95 (ruling 47; the fourth rename, `wrapped_df_generator` to `_batch_def`, is J4.T7). Test tree (T1, T2), then source tree (T3-T5). No alias and no deprecation shim.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J7.T1 | sr | AC95.1, AC95.2 | `tests/test_5_files_write_stream.py`, `tests/integrations/test_public_api.py`, `tests/integrations/test_eval_check.py` | RED, `test(J7.T1)` naming ruling 47: `test_trigger_frequency_is_annotated_float` (:175) becomes `test_trigger_interval_is_annotated_float`; `.trigger(frequency=` becomes `.trigger(interval=` (stream test :65, :107; eval check :150, :504); `trigger(**{"frequency": 0.1})` raises `TypeError` (spelled so, or AC95.4's grep hits the test); the other `frequency=` calls of the stream test (:203, :217, :230, :315) move too; new signature pin: `list(inspect.signature(SparkGenerator.__init__).parameters) == ["self", "spark", "F", "random_spec", "seed"]`. | — |
| J7.T2 | jr | AC95.3 | `tests/test_docs.py` | RED, `test(J7.T2)` naming ruling 47: `FileWriterError` leaves `_EXCEPTIONS` (:686) and the expected list of `test_error_reference_resolves_the_caller_facing_family` (:789); new pin (AC95.3, green for the method after J4): `DataGenerator` has no `wrapped_df_generator`, `exceptions` no `FileWriterError`, `docs/errors.md` names neither. These absence pins are the only hits AC95.4's grep may leave in `tests/`. | J7.T1 |
| J7.T3 | jr | AC95.1, AC95.4 | `rand_engine/file_handlers/_writer_stream.py`, `evals/tasks/writers-and-streaming/tests/solution/solve.py`, `docs/3_WRITING_FILES.md`, `skills/rand-engine/SKILL.md` | `trigger(self, interval: float)`; the attribute `freq` keeps its name (`tests/test_docs.py:526` reads it). Every `trigger(frequency` in these files becomes `interval`, the doctests of `_writer_stream.py` (:23, :51, :95) included. | J7.T2 |
| J7.T4 | jr | AC95.2 | `rand_engine/main/spark_generator.py` | The constructor parameter `metadata` becomes `random_spec` (docstring and examples too); the attribute `self.metadata` keeps its name. | J7.T3 |
| J7.T5 | jr | AC95.3, AC95.4 | `rand_engine/validators/exceptions.py`, `docs/errors.md` | Delete `FileWriterError` and its two mentions (`errors.md:18`, `:153`). `git grep FileWriterError -- . ':!specs' ':!CHANGELOG.md'` finds nothing. | J7.T4 |

The memory atom `specs/memory/product/api/public-api.md` names the class; the closure's memory pass removes it.
