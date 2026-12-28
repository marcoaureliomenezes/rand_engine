# Job 1 — the residue, the types, the last names

Wave 1. FR98, FR99. One agent, `wt-main`. Commit order: RED tests (`test(…)`, test paths only), then source, one fix commit per bug (`fix(bugs): <id> — …`, lineage block per `dd-bug-resolution`). `utils/stream_handler.py` is not touched. `bugs.py resolve` lands on `wt-rc` after the merge.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J1.T1 | sr | AC98.1 | `tests/test_6_stream_objects.py` | RED `test(stream-dict-numpy-float-rate-raises-typeerror)` | — |
| J1.T2 | sr | AC98.3, AC98.4 | `tests/test_5_memory_budget.py` | RED, two commits: `test(plan-format-list-raises-raw-typeerror)`, `test(dataset-get-df-refusal-advises-size)` | — |
| J1.T3 | sr | AC98.5 | `tests/test_5_files_write_stream.py`, `tests/test_8_consistency.py` | RED `test(write-stream-timeout-follows-wall-clock)` | — |
| J1.T4 | sr | AC98.2, AC98.6, AC99.1, AC99.2 | `tests/test_9_cli.py`, `tests/test_5_memory_budget.py`, `tests/integrations/test_public_api.py` | RED `test(J1.T4)` | J1.T2 |
| J1.T5 | sr | AC98.1, AC98.3, AC98.4, AC98.5 | `rand_engine/main/data_generator.py`, `rand_engine/file_handlers/_writer_stream.py` | the four `fix(bugs)` commits | J1.T1, J1.T2, J1.T3 |
| J1.T6 | sr | AC98.2, AC98.6 | `rand_engine/cli.py`, `rand_engine/file_handlers/file_handler.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/writer.py` | D98.2, D98.6 | J1.T4 |
| J1.T7 | sr | AC99.1, AC99.3 | `rand_engine/main/data_generator.py`, `rand_engine/main/spark_generator.py`, `rand_engine/file_handlers/_writer_stream.py` | D99.1, D99.2 | J1.T4 |
| J1.T8 | sr | AC99.2, AC99.4 | `rand_engine/file_handlers/writer.py`, `rand_engine/file_handlers/_writer_batch.py`, `rand_engine/file_handlers/_writer_stream.py`, `evals/_check.py` | D99.3-D99.5; and, outside `W:` by D6 (PLAN, DAG), lines 522-528 of the docs test file in its own `test(J1.T8)` commit after the source one | J1.T6, J1.T7 |

## RED tests

- J1.T1, with the `clock` fixture's pattern but a real sleep: replace `stream_handler_module.time` by `SimpleNamespace(monotonic=time.monotonic, sleep=lambda s: (sleeps.append(s), time.sleep(s)))`; parametrize `np.float32(10)`, `np.float16(10)`; under `warnings.simplefilter("error")`, three records of `.size(2).stream_dict(rate)`, `len(sleeps) == 1`. (A fake sleep that only records would pass today.)
- J1.T2 `plan(["csv"])`: `RandEngineError` whose message holds `get_df, parquet, csv, json, sqlite, stream_dict` and `fix is not None`. Refusal: at line 79 `advice = "generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks"` (ruling 60, named in the commit body); add the same ending for a `from_dataset` generator of 200,000 rows.
- J1.T3: fake `_writer_stream.time` with `time=lambda: wall["now"]`, `monotonic=lambda: mono["now"]`, `sleep` adding `s` to mono and 3600 to wall; `option("timeout", 2.5)`, default trigger: 3 files (today 1). Also add `monotonic=` with the same lambda as `time=` to the fakes at `test_5_files_write_stream.py:121` and `test_8_consistency.py:374`: green before and after, no assert touched.
- J1.T4: (a) `monkeypatch` `FileBatchWriter.save` to raise `ValueError("x")`; `pytest.raises(ValueError)` around `main(["benchmark"])`. (b) a chunk refusal and a SQLite batch refusal (existing fixtures of that file that reach each) have `"max_memory=None" in error.value.fix`. (c) the walk:

```python
@pytest.mark.parametrize("cls", [DataGenerator, SparkGenerator, FileBatchWriter, FileStreamWriter])
def test_public_signatures_are_typed(cls):
    names = [n for n, _ in inspect.getmembers(cls) if not n.startswith("_")]
    if cls in (DataGenerator, SparkGenerator):
        names.append("__init__")   # a writer's constructor is not public API
    for name in names:
        member = getattr(cls, name)
        sig = inspect.signature(member.fget if isinstance(member, property) else member, eval_str=True)
        if name != "__init__":
            assert sig.return_annotation is not sig.empty, name
        for p in sig.parameters.values():
            if p.default is None:
                assert p.annotation is Any or type(None) in get_args(p.annotation), (name, p.name)
```
(d) `[k for k in vars(w) if not k.startswith("_")] == []` for `gen.write` and `gen.writeStream`.

## Source

- `data_generator.py` `stream_dict` (:442-451): after `usable`, before the compound condition: `if usable(low) and usable(high): low, high = float(low), float(high)`. Before it, not after: `float16 * TIMEOUT_MAX` overflows with a warning. The message keeps `min_throughput`, `max_throughput` as passed.
- `:391` `if not isinstance(format, str) or format not in FACTORS:` and `:392` gains `fix=f"pass one of {', '.join(FACTORS)}"`.
- `:352` `fix = "generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks"`. No branch.
- `_writer_stream.py:126,130` `time.monotonic()`.
- `cli.py` `main` (:96-107): before the `try`, `user_errors = (RandEngineError, OSError) + ((ValueError, RecursionError) if args.command == "generate" else ())`; `except user_errors as exc:`. The `SpecValidationError` arm stays first.
- `file_handler.py:55` and `:73`, `_writer_batch.py:194`: add `fix=ONE_FRAME_ADVICE`. Messages unchanged.
- `writer.py`: `:4` drop `Callable`; delete `:28` (the parameter `microbatch_def` stays: `:31` uses it).
- Types only. `DataGenerator`: `seed: int | None` (`:99`, `:120`); `from_dataset -> Self`; `get_df -> pd.DataFrame`; `size -> Self`; `transformers -> Self`; `min_throughput`/`max_throughput: float | None`; `write -> FileBatchWriter`; `writeStream -> FileStreamWriter` (`Self` from `typing`). `SparkGenerator`: `seed: int | None` on `__init__` and `from_dataset`; `from_dataset -> Self`; `size -> Self`; `get_df -> Any`; other parameters stay unannotated; no PySpark import. `FileStreamWriter.start(self, path: str) -> None`.
- Renames: in the three writer modules, `self.write_format`, `self.write_mode`, `self.write_options`, `self.max_memory` become `self._…`; `git grep -nE 'self\.(write_format|write_mode|write_options|max_memory)\b' rand_engine` prints nothing. Constructor parameter `max_memory` and option keys do not change.
- `evals/_check.py:85`: `if (getattr(self, "_write_format", None) or self.write_format) == "sqlite":`.
- `tests/test_docs.py:522,526,528`: the three underscore names; asserts unchanged.
- Docstrings that state a changed type or name follow; nothing else in them changes.

## Checks

`pytest tests/test_6_stream_objects.py tests/test_9_cli.py tests/test_5_memory_budget.py tests/test_5_files_write_stream.py tests/test_8_consistency.py tests/integrations/test_public_api.py tests/integrations/test_eval_check.py tests/test_docs.py tests/test_2_data_generator.py`; the `ruff check --select D` part of `verify:`.

AC99.4, quoted in the hand-back (scratch `S`): `python3 -m venv S/old && S/old/bin/pip install rand-engine==0.8.1`; `poetry build -f wheel -o S/dist` and install it in `S/new`. In `S/w1` a script writing `DataGenerator({"a": {"method": "integers", "kwargs": {"min": 0, "max": 9}}}, seed=1).size(10).write.format("csv").save("o.csv")`, in `S/w2` the same with `{"method": "integer", "min": 0, "max": 9}`; for each, with `PYTHONPATH` unset: `python -c "import sys; sys.path.insert(0, 'evals'); import _check; print(_check.provenance('S/w1', 'S/w1/s.py', ['o.csv'], python='S/old/bin/python'))"`. Expected: `(None, [...])` with entry `save`.
