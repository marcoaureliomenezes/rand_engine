"""Memory budget: ``max_memory`` decides the rows per frame of a write or a stream, ``get_df`` refuses above it, ``plan`` reports it."""
import tracemalloc

import pytest

from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import RandEngineError

# 8 bytes per row; above 100000 rows and at 151MB every format chunks it
INT64 = {"x": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}
MIXED = {
  "i": {"method": "integer", "min": 0, "max": 10**6, "null_rate": 0.2},
  "f": {"method": "normal", "mean": 0, "std": 10**6, "decimals": 2},
  "c": {"method": "choice", "values": ["A", "B", "C"], "anomaly_rate": 0.1, "anomaly_values": ["ZZ"]},
  "u": {"method": "uuid4"},
}


def _generator(spec=INT64, rows=200_000, **kwargs):
  return DataGenerator(spec, seed=1, **kwargs).size(rows)


@pytest.mark.parametrize("value, expected", [
  (None, None), (10**9, 10**9), ("1GB", 10**9), ("512MB", 512 * 10**6), ("64KB", 64_000),
])
def test_parse_max_memory_accepts(value, expected):
  from rand_engine.file_handlers._memory import parse_max_memory
  assert parse_max_memory(value) == expected


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "0GB", "1 GiB", "1.5GB", "abc"])
def test_max_memory_is_refused_by_name_on_both_constructors(value):
  dataset = {"tables": {"t": {"rows": 3, "columns": {"id": {"method": "pk"}}}}}
  for build in (lambda: DataGenerator(INT64, max_memory=value),
                lambda: DataGenerator.from_dataset(dataset, "t", max_memory=value)):
    with pytest.raises(RandEngineError, match="max_memory") as error:
      build()
    assert error.value.fix == "pass max_memory as bytes, '<n>KB', '<n>MB', '<n>GB' or None"


@pytest.mark.parametrize("rows, sink, max_memory, expected", [
  (200_000, "parquet", 10**9, 200_000),
  (200_000, "parquet", 151_000_000, 41_666),
  (200_000, "parquet", 150_000_001, 1_000),
  (200_000, "parquet", 1, 1_000),
  (10**8, "parquet", 10**9, 1_000_000),
  (200_000, "parquet", None, 200_000),
])
def test_chunk_rows_bounds(rows, sink, max_memory, expected):
  from rand_engine.file_handlers._memory import chunk_rows
  assert chunk_rows(rows, lambda: 8.0, sink, max_memory) == expected


def test_chunk_rows_samples_nothing_at_or_below_100000_rows():
  from rand_engine.file_handlers._memory import chunk_rows

  def never():
    raise AssertionError("sampled")

  assert chunk_rows(100_000, never, "parquet", 1) == 100_000
  assert chunk_rows(10**7, never, "parquet", None) == 10**7


def test_get_df_above_the_budget_raises_with_the_estimate_and_the_advice():
  with pytest.raises(RandEngineError) as error:
    _generator(max_memory="151MB").get_df()
  advice = "lower size(), pass a larger max_memory or None, or use write.save(), which generates in chunks"
  assert str(error.value) == f"get_df of 200,000 rows needs about 153 MB, above max_memory 151 MB; {advice}"
  assert error.value.fix == advice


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
  assert generator.plan() == {"rows": 200000, "row_bytes": 8.0, "chunk_rows": 41666, "chunks": 5, "peak_bytes": 150999984}
  assert generator.plan("get_df") == {"rows": 200000, "row_bytes": 8.0, "chunk_rows": 200000, "chunks": 1, "peak_bytes": 153200000}


@pytest.mark.parametrize("fmt, chunk, chunks", [
  ("get_df", 200_000, 1), ("parquet", 41_666, 5), ("csv", 25_000, 8), ("json", 8_333, 25), ("sqlite", 8_928, 23), ("stream_dict", 10_416, 20),
])
def test_plan_takes_every_format_and_its_own_budget(fmt, chunk, chunks):
  plan = _generator().plan(fmt, max_memory="151MB")
  assert (plan["chunk_rows"], plan["chunks"]) == (chunk, chunks)


def test_plan_of_no_rows_and_of_an_unknown_format():
  assert _generator(rows=0).plan()["chunks"] == 0
  with pytest.raises(RandEngineError) as error:
    _generator().plan("xml")
  assert str(error.value) == "plan format must be one of get_df, parquet, csv, json, sqlite, stream_dict, got 'xml'"


def test_plan_runs_no_transformer_and_moves_no_seeded_value():
  seen = []
  generator = _generator(MIXED, rows=200).transformers([lambda df: seen.append(len(df)) or df])
  generator.plan()
  assert seen == []
  assert generator.get_df().equals(_generator(MIXED, rows=200).get_df())
