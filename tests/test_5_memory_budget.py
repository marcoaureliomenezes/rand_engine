"""Memory budget: ``max_memory`` decides the rows per frame of a write or a stream, ``get_df`` refuses above it, ``plan`` reports it."""
from contextlib import closing
from datetime import datetime
import itertools
import os
import sqlite3
import time
from types import SimpleNamespace
import tracemalloc

import pandas as pd
import pyarrow.parquet as pq
import pytest

from rand_engine.main import data_generator
from rand_engine.main.data_generator import DataGenerator
from rand_engine.utils import stream_handler
from rand_engine.validators.exceptions import RandEngineError

# 8 bytes per row; above 100000 rows and at 151MB every format chunks it
INT64 = {"x": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}
MIXED = {
  "i": {"method": "integer", "min": 0, "max": 10**6, "null_rate": 0.2},
  "f": {"method": "normal", "mean": 0, "std": 10**6, "decimals": 2},
  "c": {"method": "choice", "values": ["A", "B", "C"], "anomaly_rate": 0.1, "anomaly_values": ["ZZ"]},
  "u": {"method": "uuid4"},
}


WIDE = {f"c{i:02d}": {"method": "uuid4"} for i in range(20)}  # 800 bytes per row


def _generator(spec=INT64, rows=200_000, **kwargs):
  return DataGenerator(spec, seed=1, **kwargs).size(rows)


@pytest.mark.parametrize("value, expected", [
  (None, None), (10**9, 10**9), ("1GB", 10**9), ("512MB", 512 * 10**6), ("64KB", 64_000),
])
def test_parse_max_memory_accepts(value, expected):
  from rand_engine.file_handlers._memory import parse_max_memory
  assert parse_max_memory(value) == expected


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "0GB", "1 GiB", "1.5GB", "abc", "9" * 400 + "GB", "9" * 5000 + "GB"],
                         ids=["zero", "negative", "bool", "float", "0GB", "GiB", "1.5GB", "abc", "400_digits", "5000_digits"])
def test_max_memory_is_refused_by_name_on_both_constructors(value):
  dataset = {"tables": {"t": {"rows": 3, "columns": {"id": {"method": "pk"}}}}}
  for build in (lambda: DataGenerator(INT64, max_memory=value),
                lambda: DataGenerator.from_dataset(dataset, "t", max_memory=value)):
    with pytest.raises(RandEngineError, match="max_memory") as error:
      build()
    assert error.value.fix == "pass max_memory as bytes, '<n>KB', '<n>MB', '<n>GB' or None"


@pytest.mark.parametrize("rows, sink, max_memory, expected", [
  (200_000, "parquet", 10**9, 200_000),
  (200_000, "parquet", 151_000_000, 40_000),
  (200_000, "parquet", 150_000_001, 10_000),
  (200_000, "parquet", 1, 10_000),
  (10**8, "parquet", 10**9, 1_000_000),
  (200_000, "parquet", None, 200_000),
])
def test_chunk_rows_bounds(rows, sink, max_memory, expected):
  from rand_engine.file_handlers._memory import chunk_rows
  assert chunk_rows(rows, lambda: 8.0, sink, max_memory) == expected


@pytest.mark.parametrize("fmt, chunk, chunks", [
  ("parquet", 8_000, 25), ("csv", 5_000, 40), ("json", 1_653, 121), ("sqlite", 1_770, 113), ("stream_dict", 2_062, 97),
])
def test_below_the_baseline_a_wide_row_takes_chunks_under_10000_rows(fmt, chunk, chunks):
  plan = _generator(WIDE).plan(fmt, max_memory="100MB")
  assert (plan["row_bytes"], plan["chunk_rows"], plan["chunks"]) == (800.0, chunk, chunks)


def test_the_smallest_chunk_is_never_under_1000_rows():
  from rand_engine.file_handlers._memory import chunk_rows
  assert chunk_rows(200_000, lambda: 80_000.0, "json", 1) == 1_000


def test_chunk_rows_samples_nothing_at_or_below_100000_rows():
  from rand_engine.file_handlers._memory import chunk_rows

  def never():
    raise AssertionError("sampled")

  assert chunk_rows(100_000, never, "parquet", 1) == 100_000
  assert chunk_rows(10**7, never, "parquet", None) == 10**7


def test_get_df_above_the_budget_raises_with_the_estimate_and_the_advice():
  with pytest.raises(RandEngineError) as error:
    _generator(max_memory="151MB").get_df()
  advice = "generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks"
  assert str(error.value) == f"get_df of 200,000 rows needs about 153 MB, above max_memory 151 MB; {advice}"
  assert error.value.fix == advice
  dataset = {"tables": {"t": {"rows": 200_000, "columns": {"id": {"method": "pk"}}}}}
  with pytest.raises(RandEngineError) as error:
    DataGenerator.from_dataset(dataset, "t", seed=1, max_memory="151MB").get_df()
  assert str(error.value).endswith(f"above max_memory 151 MB; {advice}")


def test_a_refused_get_df_samples_the_row_size_once():
  seen = []
  generator = _generator({"x": {**INT64["x"], "apply": [lambda value: seen.append(value) or value]}}, max_memory="151MB")
  seen.clear()
  with pytest.raises(RandEngineError, match="above max_memory"):
    generator.get_df()
  assert len(seen) == 100


def test_get_df_refuses_before_allocating_and_none_disables_the_budget():
  generator = _generator(rows=10**7, max_memory="200MB")
  tracemalloc.start()
  try:
    with pytest.raises(RandEngineError, match="above max_memory 200 MB"):
      generator.get_df()
    peak = tracemalloc.get_traced_memory()[1]
  finally:
    tracemalloc.stop()
  assert peak < 10 * 2**20
  assert len(_generator(rows=10**6, max_memory="200MB").get_df()) == 10**6
  assert len(_generator(rows=10**7, max_memory=None).get_df()) == 10**7


def test_get_df_within_the_budget_equals_no_budget():
  assert _generator(MIXED).get_df().equals(_generator(MIXED, max_memory=None).get_df())


@pytest.mark.parametrize("fmt", ["csv", "json", "parquet"])
def test_files_within_the_budget_have_the_bytes_of_no_budget(fmt, tmp_path):
  _generator(MIXED).write.format(fmt).save(str(tmp_path / f"budget.{fmt}"))
  _generator(MIXED, max_memory=None).write.format(fmt).save(str(tmp_path / f"none.{fmt}"))
  assert (tmp_path / f"budget.{fmt}").read_bytes() == (tmp_path / f"none.{fmt}").read_bytes()


def test_plan_reports_rows_bytes_chunk_and_peak():
  generator = _generator(max_memory="151MB")
  assert generator.plan() == {"rows": 200000, "row_bytes": 8.0, "chunk_rows": 40000, "chunks": 5, "peak_bytes": 150960000}
  assert generator.plan("get_df") == {"rows": 200000, "row_bytes": 8.0, "chunk_rows": 200000, "chunks": 1, "peak_bytes": 153200000}


@pytest.mark.parametrize("fmt, chunk, chunks", [
  ("get_df", 200_000, 1), ("parquet", 40_000, 5), ("csv", 25_000, 8), ("json", 10_000, 20), ("sqlite", 10_000, 20), ("stream_dict", 10_000, 20),
])
def test_plan_takes_every_format_and_its_own_budget(fmt, chunk, chunks):
  plan = _generator().plan(fmt, max_memory="151MB")
  assert (plan["chunk_rows"], plan["chunks"]) == (chunk, chunks)


def test_plan_of_no_rows_and_of_an_unknown_format():
  assert _generator(rows=0).plan()["chunks"] == 0
  with pytest.raises(RandEngineError) as error:
    _generator().plan("xml")
  assert str(error.value) == "plan format must be one of get_df, parquet, csv, json, sqlite, stream_dict, got 'xml'"
  with pytest.raises(RandEngineError) as error:
    _generator().plan(["csv"])
  assert "get_df, parquet, csv, json, sqlite, stream_dict" in str(error.value)
  assert error.value.fix is not None


def test_plan_runs_no_transformer_and_moves_no_seeded_value():
  seen = []
  generator = _generator(MIXED, rows=200).transformers([lambda df: seen.append(len(df)) or df])
  generator.plan()
  assert seen == []
  assert generator.get_df().equals(_generator(MIXED, rows=200).get_df())


DATES = {"start": "2020-01-01", "end": "2025-12-31", "date_format": "%Y-%m-%d"}
# every catalog method but zipf and compose, whose values depend on the chunk size
EVERY_METHOD = {"tables": {
  "parent": {"rows": 1000, "columns": {"id": {"method": "pk"}}},
  "t": {"rows": 200_000, "columns": {
    "pk": {"method": "pk"},
    "fk": {"method": "fk", "references": "parent.id", "null_rate": 0.1},
    "integer": {"method": "integer", "min": 0, "max": 10**6, "null_rate": 0.2, "anomaly_rate": 0.1, "anomaly_values": [-1]},
    "float": {"method": "float", "min": 0, "max": 10**6, "decimals": 2},
    "normal": {"method": "normal", "mean": 0, "std": 10**6, "decimals": 2},
    "boolean": {"method": "boolean", "true_rate": 0.3},
    "digit_string": {"method": "digit_string", "length": 10},
    "epoch_seconds": {"method": "epoch_seconds", **DATES},
    "exponential": {"method": "exponential"},
    "lognormal": {"method": "lognormal"},
    "poisson": {"method": "poisson", "mean": 3.5},
    "constant": {"method": "constant", "value": "fixed"},
    "uuid4": {"method": "uuid4"},
    "choice": {"method": "choice", "values": ["A", "B"], "null_rate": 0.2, "anomaly_rate": 0.1, "anomaly_values": ["ZZ"]},
    "weighted_choice": {"method": "weighted_choice", "weights": {"gold": 1, "bronze": 6}},
    "date_text": {"method": "date_text", **DATES},
    "date": {"method": "date", **DATES, "null_rate": 0.2},
    "timestamp": {"method": "timestamp", **DATES},
    "decimal": {"method": "decimal", "min": 0, "max": 10**6, "scale": 2},
    "choice_map": {"method": "choice_map", "map": {"phone": ["android", "ios"], "pc": ["linux"]}, "cols": ["m1", "m2"]},
    "weighted_choice_map": {"method": "weighted_choice_map", "map": {"a": [["b", 1], ["c", 2]]}, "cols": ["w1", "w2"]},
    "choice_levels": {"method": "choice_levels", "map": {"a": [["b", "c"], ["d"]]}, "cols": ["l1", "l2", "l3"]},
  }},
}}


def _every_method(rows=200_000, **kwargs):
  tables = EVERY_METHOD["tables"]
  return DataGenerator.from_dataset({"tables": {**tables, "t": {**tables["t"], "rows": rows}}}, "t", seed=1, **kwargs)


def _recording(generator):
  sizes = []
  return generator.transformers([lambda df: sizes.append(len(df)) or df]), sizes


def _row_groups(path):
  metadata = pq.ParquetFile(path).metadata
  return [metadata.row_group(index).num_rows for index in range(metadata.num_row_groups)]


def _sql(path, query="SELECT * FROM t"):
  with closing(sqlite3.connect(path)) as database:
    return database.execute(query).fetchall()


def _records(generator, count):
  stream = generator.stream_dict()
  records = [next(stream) for _ in range(count)]
  for record in records:
    del record["timestamp_created"]
  return records


@pytest.mark.parametrize("fmt, chunks", [
  ("parquet", [40_000] * 5),
  ("csv", [25_000] * 8),
  ("json", [10_000] * 20),
])
def test_save_above_the_budget_generates_in_chunks(fmt, chunks, tmp_path):
  generator, sizes = _recording(_generator(max_memory="151MB"))
  generator.write.format(fmt).save(str(tmp_path / f"out.{fmt}"))
  assert sizes == chunks
  if fmt == "parquet":
    assert _row_groups(tmp_path / "out.parquet") == chunks


def test_each_file_of_num_files_is_chunked(tmp_path):
  generator, sizes = _recording(_generator(rows=400_000, max_memory="151MB"))
  generator.write.format("parquet").option("numFiles", 2).save(str(tmp_path / "parts"))
  assert sizes == [40_000] * 10


def test_max_rows_per_batch_wins_and_none_writes_one_frame(tmp_path):
  generator, sizes = _recording(_generator(max_memory="151MB"))
  generator.write.format("parquet").option("maxRowsPerBatch", 150_000).save(str(tmp_path / "explicit.parquet"))
  assert sizes == [150_000, 50_000]
  _generator(max_memory=None).write.format("parquet").save(str(tmp_path / "none.parquet"))
  assert _row_groups(tmp_path / "none.parquet") == [200_000]


def test_sqlite_above_the_budget_writes_its_chunks(tmp_path):
  generator, sizes = _recording(_generator(max_memory="151MB"))
  generator.write.format("sqlite").option("table", "t").save(str(tmp_path / "chunked.db"))
  assert sizes == [10_000] * 20
  _generator(max_memory=None).write.format("sqlite").option("table", "t").save(str(tmp_path / "none.db"))
  assert _sql(tmp_path / "chunked.db") == _sql(tmp_path / "none.db")


@pytest.mark.parametrize("mode", ["overwrite", "append"])
@pytest.mark.parametrize("later, message", [
  (lambda df: 1 / 0, "division by zero"),
  (lambda df: df.assign(x="text"), "sqlite batches differ in schema; max_memory=None judges the whole column in one frame"),
])
def test_sqlite_failure_in_a_later_chunk_leaves_the_existing_table(mode, later, message, tmp_path):
  path = str(tmp_path / "out.db")
  _generator(rows=3).write.format("sqlite").option("table", "t").save(path)
  before = _sql(path)
  sizes = []
  generator = _generator(max_memory="151MB").transformers([lambda df: later(df) if sizes else sizes.append(len(df)) or df])
  with pytest.raises((ZeroDivisionError, RandEngineError), match=message):
    generator.write.format("sqlite").option("table", "t").mode(mode).save(path)
  assert _sql(path) == before


@pytest.mark.parametrize("mode", ["overwrite", "append"])
def test_a_failed_sqlite_save_to_a_new_path_leaves_no_file(mode, tmp_path):
  sizes = []
  generator = _generator(max_memory="151MB").transformers([lambda df: 1 / 0 if sizes else sizes.append(len(df)) or df])
  with pytest.raises(ZeroDivisionError):
    generator.write.format("sqlite").option("table", "t").mode(mode).save(str(tmp_path / "new.db"))
  assert list(tmp_path.iterdir()) == []


def test_a_stream_pass_above_the_budget_is_one_file_of_chunks(tmp_path):
  generator, sizes = _recording(_generator(max_memory="151MB"))
  generator.writeStream.format("parquet").trigger(0.05).option("timeout", 0).start(str(tmp_path / "out"))
  [part] = list((tmp_path / "out").iterdir())
  assert sizes == [40_000] * 5
  assert _row_groups(part) == sizes
  assert pq.read_table(part).column("x").to_pylist() == _generator(max_memory=None).get_df()["x"].tolist()


def test_a_failed_stream_pass_leaves_no_file(tmp_path):
  sizes = []
  generator = _generator(max_memory="151MB").transformers([lambda df: 1 / 0 if sizes else sizes.append(len(df)) or df])
  with pytest.raises(ZeroDivisionError):
    generator.writeStream.format("parquet").trigger(0.01).option("timeout", 0).start(str(tmp_path / "out"))
  assert list((tmp_path / "out").iterdir()) == []


def test_stream_dict_above_the_budget_yields_the_records_of_no_budget():
  generator, sizes = _recording(_generator(max_memory="151MB"))
  records = _records(generator, 200_000)
  assert sizes == [10_000] * 20
  assert records == _records(_generator(max_memory=None), 200_000)


def test_a_chunked_microbatch_sleeps_once_for_its_full_size(monkeypatch):
  sleeps = []
  fake_time = SimpleNamespace(monotonic=lambda: 0.0, sleep=sleeps.append, time=time.time)
  for module in (data_generator, stream_handler):
    monkeypatch.setattr(module, "time", fake_time)
  generator, sizes = _recording(_generator(rows=100_001, max_memory="151MB"))
  stream = generator.stream_dict(100_001, 100_001)
  for _ in range(100_002):
    next(stream)
  assert len(sizes) > 2 and sleeps == [1.0]


def test_every_method_in_chunks_equals_one_frame(tmp_path):
  for fmt in ("csv", "json", "parquet"):
    generator, sizes = _recording(_every_method(100_001, max_memory="151MB"))
    generator.write.format(fmt).save(str(tmp_path / f"chunked.{fmt}"))
    assert len(sizes) > 1 and sum(sizes) == 100_001
    _every_method(100_001, max_memory=None).write.format(fmt).save(str(tmp_path / f"none.{fmt}"))
  for fmt in ("csv", "json"):
    assert (tmp_path / f"chunked.{fmt}").read_bytes() == (tmp_path / f"none.{fmt}").read_bytes()
  assert _row_groups(tmp_path / "chunked.parquet") == sizes
  assert pq.read_table(tmp_path / "chunked.parquet").equals(pq.read_table(tmp_path / "none.parquet"))


@pytest.mark.parametrize("fmt", ["csv", "json", "parquet"])
@pytest.mark.parametrize("build, expected", [
  (_every_method, {"csv": [10_000] * 20, "json": [5_556] * 35 + [5_540], "parquet": [10_000] * 20}),
  (lambda **kwargs: _generator(WIDE, **kwargs), {"csv": [5_000] * 40, "json": [1_653] * 120 + [1_640], "parquet": [8_000] * 25}),
], ids=["every_method", "wide"])
def test_a_budget_below_the_baseline_writes_small_chunks_with_the_values_of_no_budget(build, expected, fmt, tmp_path):
  generator, sizes = _recording(build(max_memory="100MB"))
  generator.write.format(fmt).save(str(tmp_path / f"chunked.{fmt}"))
  assert sizes == expected[fmt]
  build(max_memory=None).write.format(fmt).save(str(tmp_path / f"none.{fmt}"))
  if fmt == "parquet":  # row groups follow the chunks, so the bytes differ
    assert pq.read_table(tmp_path / "chunked.parquet").equals(pq.read_table(tmp_path / "none.parquet"))
  else:
    assert (tmp_path / f"chunked.{fmt}").read_bytes() == (tmp_path / f"none.{fmt}").read_bytes()


def test_every_method_at_the_default_budget_equals_no_budget():
  assert _every_method().get_df().equals(_every_method(max_memory=None).get_df())


@pytest.mark.parametrize("files", [1, 2])
@pytest.mark.parametrize("value", [
  lambda v: v if v % 2 else str(v),
  lambda v: {"a": v} if v % 2 else [v],
], ids=["int_str", "dict_list"])
def test_a_json_column_of_mixed_object_types_saves_in_chunks_the_bytes_of_no_budget(value, files, tmp_path):
  spec = {"x": {**INT64["x"], "apply": [value]}}
  generator, sizes = _recording(_generator(spec, rows=100_001 * files, max_memory="151MB"))
  generator.write.format("json").option("numFiles", files).save(str(tmp_path / "chunked"))
  assert len(sizes) > files
  _generator(spec, rows=100_001 * files, max_memory=None).write.format("json").option("numFiles", files).save(str(tmp_path / "none"))

  def contents(name):
    parts = (tmp_path / name).iterdir() if files > 1 else [tmp_path / f"{name}.json"]
    return sorted(part.read_bytes() for part in parts)

  assert contents("chunked") == contents("none")


def test_above_the_budget_a_type_that_differs_between_chunks_raises(tmp_path):
  def spec():
    calls = itertools.count()
    text_after = lambda value: None if next(calls) < 100_000 else "x"
    return {"x": {"method": "integer", "min": 0, "max": 9, "apply": [text_after]}}

  with pytest.raises(RandEngineError, match="schema drift") as error:
    DataGenerator(spec, seed=1, max_memory="151MB").size(200_000).write.format("parquet").save(str(tmp_path / "chunked.parquet"))
  assert str(error.value).endswith("; max_memory=None judges the whole column in one frame")
  assert "max_memory=None" in error.value.fix
  with pytest.raises(RandEngineError, match="schema drift") as error:
    DataGenerator(spec, seed=1).size(200_000).write.format("parquet").option("maxRowsPerBatch", 100_000).save(str(tmp_path / "explicit.parquet"))
  assert "max_memory" not in str(error.value)
  DataGenerator(spec, seed=1, max_memory=None).size(200_000).write.format("parquet").save(str(tmp_path / "none.parquet"))
  assert pq.read_table(tmp_path / "none.parquet").column("x").to_pylist()[99_999:100_001] == [None, "x"]


LARGE = 2**60


def _by_row(head, tail):
  """A spec and transformer giving row ``i`` of one save ``head(i)`` below 55000 and ``tail(i)`` from there on."""
  seen = [0]

  def values(df):
    start, seen[0] = seen[0], seen[0] + len(df)
    return df.assign(x=pd.Series([head(i) if i < 55_000 else tail(i) for i in range(start, seen[0])], index=df.index))

  return [values]


def _mixed_rows(i):
  return "s" if i % 50 == 0 else None if i % 3 == 0 else LARGE + i


def _save(fmt, head, tail, path, **kwargs):
  generator = _generator(rows=100_001, **kwargs).transformers(_by_row(head, tail))
  if fmt == "stream":
    generator.writeStream.format("json").trigger(0.01).option("timeout", 0).start(path)
    return
  writer = generator.write.format(fmt)
  (writer.option("table", "t") if fmt == "sqlite" else writer).save(path)


ALL_NULL_THEN_INT = (lambda i: None, lambda i: LARGE + i)
MIXED_THEN_LARGE = (_mixed_rows, lambda i: None if i % 3 == 0 else LARGE + i)
# csv and parquet take no mixed column with or without a budget
CHANGING = [(fmt, *ALL_NULL_THEN_INT) for fmt in ("csv", "json", "parquet", "sqlite", "stream")] + [
  (fmt, *MIXED_THEN_LARGE) for fmt in ("json", "sqlite", "stream")
] + [("sqlite", lambda i: None, lambda i: "t")]  # the first chunk cannot know the declared type


@pytest.mark.parametrize("fmt, head, tail", CHANGING, ids=[
  f"{fmt}-{'mixed_then_large' if head is _mixed_rows else 'all_null_then_text' if tail(0) == 't' else 'all_null_then_int'}" for fmt, head, tail in CHANGING
])
def test_a_chunk_that_would_change_a_value_is_refused_and_the_destination_stays(fmt, head, tail, tmp_path):
  path = str(tmp_path / {"sqlite": "out.db", "stream": "out"}.get(fmt, f"out.{fmt}"))
  if fmt != "stream":
    _save(fmt, lambda i: 1, lambda i: 1, path, max_memory=None)
  before = None if fmt == "stream" else (tmp_path / os.path.basename(path)).read_bytes()
  with pytest.raises(RandEngineError) as error:
    _save(fmt, head, tail, path, max_memory="151MB")
  assert str(error.value).endswith("max_memory=None judges the whole column in one frame")
  assert "max_memory=None" in error.value.fix
  if fmt == "stream":
    assert list((tmp_path / "out").iterdir()) == []
  else:
    assert (tmp_path / os.path.basename(path)).read_bytes() == before
    assert list(tmp_path.iterdir()) == [tmp_path / os.path.basename(path)]


def test_an_append_to_a_sqlite_table_takes_an_all_null_first_chunk(tmp_path):
  for name, budget in (("chunked.db", "151MB"), ("none.db", None)):
    _save("sqlite", lambda i: "t", lambda i: "t", str(tmp_path / name), max_memory=None)
    generator = _generator(rows=100_001, max_memory=budget).transformers(_by_row(lambda i: None, lambda i: "t"))
    generator.write.format("sqlite").option("table", "t").mode("append").save(str(tmp_path / name))
  assert _sql(tmp_path / "chunked.db") == _sql(tmp_path / "none.db")


@pytest.mark.parametrize("tail", [
  lambda i: "s",
  lambda i: i % 2 == 0,
  lambda i: LARGE + i,
  lambda i: None,
], ids=["text", "bool", "int", "null"])
def test_a_mixed_json_column_with_a_tail_of_one_kind_saves_the_bytes_of_no_budget(tail, tmp_path):
  _save("json", _mixed_rows, tail, str(tmp_path / "chunked.json"), max_memory="151MB")
  _save("json", _mixed_rows, tail, str(tmp_path / "none.json"), max_memory=None)
  assert (tmp_path / "chunked.json").read_bytes() == (tmp_path / "none.json").read_bytes()


def test_a_failed_sqlite_append_to_a_symlink_loop_raises_rand_engine_error(tmp_path):
  (tmp_path / "a.db").symlink_to(tmp_path / "b.db")
  (tmp_path / "b.db").symlink_to(tmp_path / "a.db")
  with pytest.raises(RandEngineError, match="sqlite write failed"):
    _generator(rows=3).write.format("sqlite").option("table", "t").mode("append").save(str(tmp_path / "a.db"))
  assert (tmp_path / "a.db").is_symlink()


# each column x draws from a plain pool, no transformer
PLAIN_POOLS = {
  "text_and_none": {"method": "weighted_choice", "weights": {None: 1, "a": 99}},
  "text_and_rare_none": {"method": "weighted_choice", "weights": {None: 1, "a": 9_999}},
  "int_and_none": {"method": "choice_map", "map": {"a": [1] * 99 + [None]}, "cols": ["k", "x"]},
  "midnight_and_three": {"method": "choice", "values": [datetime(2020, 1, 1), datetime(2020, 1, 1, 3)]},
}


def _written(sink, spec, rows, max_memory, root):
  """Return what ``rows`` rows of ``spec`` leave in ``sink``."""
  generator = DataGenerator(spec, seed=1, max_memory=max_memory).size(rows)
  if sink == "stream_dict":
    return [(type(record["x"]), record["x"]) for record in _records(generator, rows)]
  writer = generator.write.format(sink)
  (writer.option("table", "t") if sink == "sqlite" else writer).save(str(root / f"out.{sink}"))
  if sink == "parquet":
    return pq.read_table(root / "out.parquet")
  return _sql(root / "out.sqlite", "SELECT x, typeof(x) FROM t") if sink == "sqlite" else (root / f"out.{sink}").read_bytes()


@pytest.mark.parametrize("sink", ["csv", "json", "parquet", "sqlite", "stream_dict"])
@pytest.mark.parametrize("pool", PLAIN_POOLS)
def test_a_plain_pool_saves_above_the_budget_what_no_budget_saves(pool, sink, tmp_path):
  spec = {"x": PLAIN_POOLS[pool]}
  plan = DataGenerator(spec, seed=1).size(200_000).plan(sink, max_memory="151MB")
  limit = int(1_000_000 // (plan["row_bytes"] * {"csv": 5, "json": 15, "parquet": 3, "sqlite": 14, "stream_dict": 12}[sink]))
  rows = (100_000 // limit + 1) * limit + 1  # one row more than a whole number of the chunks that fit the budget
  for name in ("chunked", "none"):
    (tmp_path / name).mkdir()
  chunked = _written(sink, spec, rows, "151MB", tmp_path / "chunked")
  whole = _written(sink, spec, rows, None, tmp_path / "none")
  assert chunked.equals(whole) if sink == "parquet" else chunked == whole
