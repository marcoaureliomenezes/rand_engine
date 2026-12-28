
from datetime import date, datetime as dt
from decimal import Decimal
from itertools import islice
import time
from types import SimpleNamespace
import warnings

import numpy as np
import pandas as pd
import pytest

import rand_engine.main.data_generator as data_generator_module
import rand_engine.utils.stream_handler as stream_handler_module
from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import RandEngineError
from tests.fixtures.f1_data_generator_specs_right import rand_spec_with_args

from tests.fixtures.f3_integrations import (
    df_size,
    batch_size,
)


def test_pandas_df_kwargs(df_size, rand_spec_with_args):
  """
  This test checks if the DataGenerator can generate a pandas DataFrame with the specified number of rows
  using keyword arguments.
  """
  df_data = DataGenerator(rand_spec_with_args).size(df_size).get_df()
  assert df_data.shape[0] == df_size




@pytest.mark.parametrize("size", [3, lambda: 3])
def test_create_stream_dict(size, rand_spec_with_args):
  """stream_dict resolves an int size and a callable size."""
  stream = DataGenerator(rand_spec_with_args).size(size).stream_dict(min_throughput=1000, max_throughput=1000)
  records = list(islice(stream, 3))
  assert [set(r) for r in records] == [set(rand_spec_with_args) | {"timestamp_created"}] * 3


def test_stream_dict_normalizes_missing_values_to_none():
  """Stream records expose Python None for missing values and keep ordinary values."""
  def with_missing_values(frame):
    return pd.DataFrame(
      {
        "integer": pd.array([7, pd.NA], dtype="Int64"),
        "boolean": pd.array([True, pd.NA], dtype="boolean"),
        "floating": [1.5, float("nan")],
        "datetime": [pd.Timestamp(dt(2025, 1, 2, 3, 4, 5)), pd.NaT],
        "object": ["kept", None],
        "date": [date(2025, 1, 2), None],
      },
      index=frame.index,
    )

  stream = (
    DataGenerator({"source": {"method": "constant", "value": 1}})
    .size(2)
    .transformers([with_missing_values])
    .stream_dict(min_throughput=1000, max_throughput=1000)
  )
  records = list(islice(stream, 2))
  timestamps = [record.pop("timestamp_created") for record in records]

  assert all(isinstance(timestamp, float) for timestamp in timestamps)
  assert records == [
    {
      "integer": 7,
      "boolean": True,
      "floating": 1.5,
      "datetime": "2025-01-02 03:04:05",
      "object": "kept",
      "date": date(2025, 1, 2),
    },
    {
      "integer": None,
      "boolean": None,
      "floating": None,
      "datetime": None,
      "object": None,
      "date": None,
    },
  ]


def _safe_stream_frame(frame):
  """Return normalized-safe values that pass through a global transformer."""
  return pd.DataFrame(
    {
      "integer": pd.array([7, pd.NA], dtype="Int64"),
      "nullable_integer": pd.array([8, 9], dtype="Int64"),
      "boolean": pd.array([True, pd.NA], dtype="boolean"),
      "floating": [1.5, float("nan")],
      "datetime": [pd.Timestamp(dt(2025, 1, 2, 3, 4, 5)), pd.NaT],
      "text": ["event-a", "event-b" * 8],
      "date": [date(2025, 1, 2), None],
      "transformed": ["safe-7", "safe-8"],
    },
    index=frame.index,
  )


def _stream_for_frame(transformer, size=2):
  return (
    DataGenerator({"source": {"method": "constant", "value": 1}})
    .size(size)
    .transformers([transformer])
    .stream_dict(min_throughput=10**9, max_throughput=10**9)
  )


def test_stream_dict_preserves_normalized_record_values_and_types():
  """Normalized scalar records retain their exact public values and types."""
  records = list(islice(_stream_for_frame(_safe_stream_frame), 2))
  timestamps = [record.pop("timestamp_created") for record in records]

  assert all(type(timestamp) is float for timestamp in timestamps)
  assert records == [
    {
      "integer": 7,
      "nullable_integer": 8,
      "boolean": True,
      "floating": 1.5,
      "datetime": "2025-01-02 03:04:05",
      "text": "event-a",
      "date": date(2025, 1, 2),
      "transformed": "safe-7",
    },
    {
      "integer": None,
      "nullable_integer": 9,
      "boolean": None,
      "floating": None,
      "datetime": None,
      "text": "event-b" * 8,
      "date": None,
      "transformed": "safe-8",
    },
  ]
  assert {name: type(value) for name, value in records[0].items()} == {
    "integer": int,
    "nullable_integer": int,
    "boolean": bool,
    "floating": float,
    "datetime": str,
    "text": str,
    "date": date,
    "transformed": str,
  }


class _CustomValue:
  def __init__(self, value):
    self.value = value


class _TaggedText(str):
  pass


@pytest.mark.parametrize(
  ("value", "assert_value"),
  [
    ((1, "two"), lambda actual: actual == (1, "two")),
    (np.array([1, 2]), lambda actual: type(actual) is np.ndarray and actual.tolist() == [1, 2]),
    (_TaggedText("kept"), lambda actual: type(actual) is _TaggedText and actual == "kept"),
    (_CustomValue("kept"), lambda actual: type(actual) is _CustomValue and actual.value == "kept"),
  ],
  ids=["tuple", "numpy-array", "string-subclass", "custom-object"],
)
def test_stream_dict_preserves_object_values(value, assert_value):
  """Containers and custom values retain their representation."""
  records = list(islice(_stream_for_frame(lambda frame: pd.DataFrame({"value": pd.Series([value], dtype=object, index=frame.index[:1])}, index=frame.index[:1]), 1), 1))

  assert assert_value(records[0]["value"])


def test_stream_dict_preserves_mixed_object_values():
  """One nested value keeps the complete mixed object column lossless."""
  records = list(islice(
    _stream_for_frame(lambda frame: pd.DataFrame({"value": ["safe", (1, 2)]}, index=frame.index)),
    2,
  ))

  assert records[0]["value"] == "safe"
  assert type(records[1]["value"]) is tuple
  assert records[1]["value"] == (1, 2)


@pytest.mark.parametrize(
  ("frame_factory", "expected_records"),
  [
    (
      lambda index: pd.DataFrame({"value": pd.Series([1, 2.5], dtype="object")}, index=index),
      [{"value": 1}, {"value": 2.5}],
    ),
    (
      lambda index: pd.DataFrame(
        {"value": pd.Series([np.complex128(1 + 2j), np.complex128(3 + 4j)])}, index=index
      ),
      [{"value": 1 + 2j}, {"value": 3 + 4j}],
    ),
    (
      lambda index: pd.DataFrame({"value": pd.Series([date(2025, 1, 2), 1], dtype="object")}, index=index),
      [{"value": date(2025, 1, 2)}, {"value": 1}],
    ),
    (
      lambda index: pd.DataFrame({"value": pd.Series([2**63, 1], dtype="object")}, index=index),
      [{"value": 2**63}, {"value": 1}],
    ),
    (
      lambda index: pd.DataFrame(
        {"value": pd.Series(pd.Categorical(pd.Series([_TaggedText("kept"), _TaggedText("two")], dtype=object)))}, index=index
      ),
      [{"value": _TaggedText("kept")}, {"value": _TaggedText("two")}],
    ),
    (
      lambda index: pd.DataFrame(
        {"value": pd.Series([_TaggedText("kept"), _TaggedText("two")], dtype=pd.StringDtype("python"))}, index=index
      ),
      [{"value": _TaggedText("kept")}, {"value": _TaggedText("two")}],
    ),
    (
      lambda index: pd.DataFrame(
        {"value": pd.Series([pd.Period("2025-01", freq="M"), pd.Period("2025-02", freq="M")])},
        index=index,
      ),
      [{"value": pd.Period("2025-01", freq="M")}, {"value": pd.Period("2025-02", freq="M")}],
    ),
    (
      lambda index: pd.DataFrame(
        {"value": pd.Series([pd.Interval(1, 2), pd.Interval(3, 4)])}, index=index
      ),
      [{"value": pd.Interval(1, 2)}, {"value": pd.Interval(3, 4)}],
    ),
    (
      lambda index: pd.DataFrame([[7], [8]], columns=[1], index=index),
      [{1: 7}, {1: 8}],
    ),
  ],
  ids=[
    "heterogeneous-numbers",
    "complex",
    "date-and-int",
    "large-integer",
    "category-string-subclass",
    "extension-string-subclass",
    "period-extension",
    "interval-extension",
    "non-string-label",
  ],
)
def test_stream_dict_preserves_scalar_and_label_partitions(frame_factory, expected_records):
  """Scalar and label partitions retain their existing records."""
  stream = _stream_for_frame(lambda frame: frame_factory(frame.index))
  records = list(islice(stream, 2))
  for record in records:
    record.pop("timestamp_created")

  assert records == expected_records
  for record, expected in zip(records, expected_records):
    assert {key: type(value) for key, value in record.items()} == {
      key: type(value) for key, value in expected.items()
    }


_PK = {"id": {"method": "pk", "style": "sequence", "start": 1, "step": 1}}


@pytest.fixture
def clock(monkeypatch):
  """A frozen clock: ``now`` is what time.monotonic returns and ``sleeps`` what time.sleep received."""
  fake = SimpleNamespace(now=100.0, sleeps=[])
  fake_time = SimpleNamespace(monotonic=lambda: fake.now, sleep=fake.sleeps.append, time=time.time)
  for module in (data_generator_module, stream_handler_module):
    monkeypatch.setattr(module, "time", fake_time)
  return fake


def test_stream_dict_batches_keep_order_and_cadence(clock):
  """Ordered stream microbatches retain continuous keys and sleep once per microbatch."""
  records = list(islice(DataGenerator(_PK).size(2).stream_dict(50, 50), 5))

  assert [record["id"] for record in records] == [1, 2, 3, 4, 5]
  assert all(type(record["timestamp_created"]) is float for record in records)
  assert clock.sleeps == [0.04, 0.04]


def test_stream_dict_draws_each_microbatch_rate_between_the_bounds(clock):
  list(islice(DataGenerator(_PK).size(2).stream_dict(50, 100), 5))
  assert len(clock.sleeps) == 2
  assert all(0 <= duration <= 2 / 50 for duration in clock.sleeps)


def test_stream_dict_without_bounds_never_sleeps(clock):
  records = list(islice(DataGenerator(_PK).size(2).stream_dict(), 5))
  assert [record["id"] for record in records] == [1, 2, 3, 4, 5]
  assert clock.sleeps == []


@pytest.mark.parametrize("bounds", [{"min_throughput": 50}, {"max_throughput": 50}])
def test_stream_dict_one_bound_stands_for_both(bounds, clock):
  list(islice(DataGenerator(_PK).size(2).stream_dict(**bounds), 5))
  assert clock.sleeps == [0.04, 0.04]


def test_stream_dict_of_one_row_sleeps_after_each_record(clock):
  stream = DataGenerator(_PK).size(1).stream_dict(50, 50)
  for sleeps_so_far in range(4):
    next(stream)
    assert clock.sleeps == [0.02] * sleeps_so_far


def test_stream_dict_sleep_shrinks_by_the_consumer_time_and_never_below_zero(clock):
  stream = DataGenerator(_PK).size(2).stream_dict(50, 50)
  next(stream)
  clock.now += 0.03
  next(stream)
  next(stream)
  clock.now += 1
  next(stream)
  next(stream)
  assert clock.sleeps == pytest.approx([0.01, 0])


@pytest.mark.parametrize("rate", [np.float32(10), np.float16(10)], ids=["float32", "float16"])
def test_stream_dict_takes_a_numpy_float_rate(rate, monkeypatch):
  sleeps = []
  fake_time = SimpleNamespace(monotonic=time.monotonic, sleep=lambda s: (sleeps.append(s), time.sleep(s)))
  monkeypatch.setattr(stream_handler_module, "time", fake_time)
  with warnings.catch_warnings():
    warnings.simplefilter("error")
    records = list(islice(DataGenerator(_PK).size(2).stream_dict(rate), 3))
  assert [record["id"] for record in records] == [1, 2, 3]
  assert len(sleeps) == 1


@pytest.mark.parametrize("low, high", [(0, 10), (-1, 1), (10, 5)])
def test_stream_dict_refuses_bounds_on_the_first_next(low, high):
  stream = DataGenerator(_PK).size(2).stream_dict(low, high)
  with pytest.raises(RandEngineError) as error:
    next(stream)
  assert str(error.value) == f"min_throughput and max_throughput must be positive records per second with min <= max, got {low} and {high}"
  assert error.value.fix == "give min_throughput and max_throughput as positive numbers with min <= max"


@pytest.mark.parametrize("low, high", [
  ("fast", None), ([1], [2]), (True, None), (Decimal("5"), Decimal("6")), (float("nan"), float("nan")), (1e-300, 10),
], ids=["text", "list", "bool", "decimal", "nan", "pause_overflows"])
def test_stream_dict_refuses_a_rate_that_is_not_a_usable_number(low, high, clock):
  stream = DataGenerator(_PK).size(2).stream_dict(low, high)
  with pytest.raises(RandEngineError) as error:
    next(stream)
  assert str(error.value) == f"min_throughput and max_throughput must be positive records per second with min <= max, got {low!r} and {high!r}"
  assert error.value.fix == "give min_throughput and max_throughput as positive numbers with min <= max"


def _timestamp_transformer_spec():
  return {"d": {"method": "date_text", "start": "2024-01-01", "end": "2024-01-31",
                "apply": [pd.Timestamp]}}


def test_timestamp_transformer_column_has_datetime_dtype_and_streams_text():
  """A transformer's pd.Timestamp output keeps pandas' own datetime dtype and streams as text."""
  df = DataGenerator(_timestamp_transformer_spec(), seed=3).size(4).get_df()
  assert pd.api.types.is_datetime64_any_dtype(df["d"].dtype)
  assert not isinstance(df["d"].dtype, pd.ArrowDtype)

  record = next(DataGenerator(_timestamp_transformer_spec(), seed=3).size(4)
                .stream_dict(min_throughput=10**9, max_throughput=10**9))
  assert isinstance(record["d"], str)
  assert record["d"].startswith("2024-01-")


def _first_record(frame_step):
  stream = DataGenerator(_PK).size(2).transformers([frame_step]).stream_dict(min_throughput=10**9, max_throughput=10**9)
  return list(islice(stream, 2))


def _native_frame(df):
  import pyarrow as pa
  from decimal import Decimal
  us = pa.timestamp("us", tz="UTC")
  return pd.DataFrame({
    "d": pd.array(pa.array([date(2024, 1, 2), None], pa.date32()), dtype=pd.ArrowDtype(pa.date32())),
    "t": pd.array(pa.array([1704164645 * 10 ** 6, None], us), dtype=pd.ArrowDtype(us)),
    "n": pd.array(pa.array([Decimal("12.30"), None], pa.decimal128(10, 2)), dtype=pd.ArrowDtype(pa.decimal128(10, 2))),
  })


def test_stream_dict_native_columns_hold_the_text_form_and_none_for_null():
  records = _first_record(_native_frame)
  assert [(r["d"], r["t"], r["n"]) for r in records] == [
    ("2024-01-02", "2024-01-02T03:04:05Z", "12.30"), (None, None, None)]


def test_stream_dict_pandas_datetime64_column_text_is_unchanged():
  records = _first_record(lambda df: pd.DataFrame({"w": pd.to_datetime(["2024-01-02 03:04:05", None])}))
  assert [r["w"] for r in records] == ["2024-01-02 03:04:05", None]


def test_stream_dict_holds_the_one_text_form_of_the_native_columns():
  spec = {
    "d": {"method": "date", "start": "1901-01-01", "end": "1969-12-31", "null_rate": 0.5},
    "t": {"method": "timestamp", "start": "2020-01-01", "end": "2025-12-31", "null_rate": 0.5},
    "n": {"method": "decimal", "min": -5, "max": 5, "scale": 2, "null_rate": 0.5},
  }
  records = list(islice(DataGenerator(spec, seed=7).size(3).stream_dict(min_throughput=10**9, max_throughput=10**9), 3))
  assert [(r["d"], r["t"], r["n"]) for r in records] == [
    (None, None, None), ("1904-06-04", "2024-07-25T09:46:09Z", "1.57"), ("1939-10-05", "2020-10-13T03:12:04Z", None)]


def test_stream_dict_gives_a_transformer_made_column_one_value_type_across_microbatches():
  import pyarrow as pa
  from decimal import Decimal
  us, wide, calls = pa.timestamp("us", tz="UTC"), pa.decimal128(38, 18), []

  def frame_step(df):
    calls.append(1)
    micro = 0 if len(calls) == 1 else 7
    amount = Decimal("1.5") if len(calls) == 1 else Decimal("10")
    return pd.DataFrame({
      "t": pd.array(pa.array([1704164645 * 10 ** 6 + micro] * 2, us), dtype=pd.ArrowDtype(us)),
      "n": pd.array(pa.array([amount] * 2, wide), dtype=pd.ArrowDtype(wide)),
    })

  stream = DataGenerator(_PK).size(2).transformers([frame_step]).stream_dict(min_throughput=10**9, max_throughput=10**9)
  records = list(islice(stream, 4))
  assert [type(r["t"]) for r in records] == [str] * 4
  assert len({type(r["n"]) for r in records}) == 1


def test_stream_dict_arrow_text_is_str_or_none_and_arrow_lists_stay_python_lists():
  """In a microbatch large enough for the text cast; a view of text streams too."""
  import pyarrow as pa

  def arrow(values, kind):
    return pd.array(pa.array(values * 250, kind), dtype=pd.ArrowDtype(kind))

  stream = _stream_for_frame(lambda df: pd.DataFrame({
    "text": arrow(["a", None], pa.string()),
    "view": arrow(["v", "w"], pa.string_view()),
    "tags": arrow([["x", None], []], pa.list_(pa.string())),
    "seen": arrow([[1704164645000000], []], pa.list_(pa.timestamp("us"))),
  }, index=df.index), size=500)
  records = list(islice(stream, 2))

  values = [(r["text"], r["view"], r["tags"], r["seen"]) for r in records]
  assert values == [("a", "v", ["x", None], [dt(2024, 1, 2, 3, 4, 5)]), (None, "w", [], [])]
  assert [type(value) for value in values[0]] == [str, str, list, list]


def _budget_records(value, count, max_memory):
  """Return ``count`` values of ``stream_dict`` in microbatches of 100001 rows, row ``i`` of the stream holding ``value(i)``."""
  seen = [0]

  def fill(df):
    start, seen[0] = seen[0], seen[0] + len(df)
    return df.assign(x=pd.Series([value(i) for i in range(start, seen[0])], index=df.index))

  spec = {"x": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}
  stream = DataGenerator(spec, seed=1, max_memory=max_memory).size(100_001).transformers([fill]).stream_dict()
  return [(type(record["x"]), record["x"]) for record in islice(stream, count)]


@pytest.mark.parametrize("value", [
  lambda i: None if i < 55_000 else 2**60 + i,
  lambda i: None if i % 3 == 0 else 2**60 + i if i >= 55_000 or i % 50 else "s",
], ids=["all_null_then_int", "mixed_then_large"])
def test_stream_dict_refuses_the_chunk_that_would_change_a_value(value):
  with pytest.raises(RandEngineError) as error:
    _budget_records(value, 100_001, "151MB")
  assert str(error.value) == "column 'x' changes type between chunks; max_memory=None judges the whole column in one frame"


@pytest.mark.parametrize("value, count", [
  (lambda i: None if i % 3 == 0 else 2**60 + i if i % 50 else "s", 100_001),
  (lambda i: None if i < 100_001 else 2**60 + i, 200_002),
], ids=["mixed_in_every_chunk", "one_type_per_microbatch"])
def test_stream_dict_above_the_budget_gives_the_values_and_types_of_no_budget(value, count):
  assert _budget_records(value, count, "151MB") == _budget_records(value, count, None)


@pytest.mark.parametrize("size", [0, lambda: 0], ids=["value", "callable"])
def test_stream_dict_refuses_a_size_of_0_on_the_first_next_and_get_df_keeps_it(size, monkeypatch):
  generator = DataGenerator({"a": {"method": "integer", "min": 0, "max": 9}}).size(size)
  stream = generator.stream_dict()
  calls = []

  def seam():
    calls.append(1)
    assert len(calls) == 1, "a stream of size 0 loops for ever"
    return DataGenerator._file_seam(generator)

  monkeypatch.setattr(generator, "_file_seam", seam)
  with pytest.raises(RandEngineError) as error:
    next(stream)

  assert error.value.fix
  assert generator.get_df().shape == (0, 1)


def test_stream_dict_of_a_transformer_that_drops_every_column_yields_the_timestamp_alone(monkeypatch):
  generator = DataGenerator({"a": {"method": "integer", "min": 0, "max": 9}}).size(2).transformers([lambda df: df[[]]])
  calls = []

  def seam():
    calls.append(1)
    assert len(calls) <= 2, "no record left the stream"
    return DataGenerator._file_seam(generator)

  monkeypatch.setattr(generator, "_file_seam", seam)
  records = list(islice(generator.stream_dict(), 3))

  assert [list(record) for record in records] == [["timestamp_created"]] * 3


@pytest.mark.parametrize("size", [5, 500])
@pytest.mark.parametrize("kind", ["list", "large_list", "fixed_size_list"])
def test_stream_dict_gives_a_list_column_with_a_null_as_lists_and_none(kind, size):
  import json
  import pyarrow as pa
  dtype = {"list": pa.list_(pa.int64()), "large_list": pa.large_list(pa.int64()), "fixed_size_list": pa.list_(pa.int64(), 1)}[kind]
  column = lambda df: pd.arrays.ArrowExtensionArray(pa.array(([[1], None, [2]] * size)[:size], dtype))
  stream = _stream_for_frame(lambda df: df.assign(tags=column(df)), size=size)

  values = [record["tags"] for record in islice(stream, 3)]

  assert values == [[1], None, [2]]
  assert [type(value) for value in values] == [list, type(None), list]
  assert json.dumps(values) == "[[1], null, [2]]"


@pytest.mark.parametrize("size", [5, 500])
def test_stream_dict_gives_a_struct_that_holds_a_list_with_a_null_as_dicts_of_lists(size):
  import json
  import pyarrow as pa
  dtype = pa.struct([("x", pa.list_(pa.int64()))])
  column = lambda df: pd.arrays.ArrowExtensionArray(pa.array(([{"x": [1]}, None, {"x": [2]}] * size)[:size], dtype))
  stream = _stream_for_frame(lambda df: df.assign(tags=column(df)), size=size)

  values = [record["tags"] for record in islice(stream, 3)]

  assert json.dumps(values) == '[{"x": [1]}, null, {"x": [2]}]'
