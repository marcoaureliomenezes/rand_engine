import hashlib
import math
import sys
import time
import tracemalloc
import uuid
from datetime import date, datetime
from decimal import Decimal, localcontext

import pytest
import numpy as np
import pyarrow as pa
from rand_engine import DataGenerator
from rand_engine.core._np_core import NPCore, fixed_text
from rand_engine.validators.exceptions import ColumnGenerationError

RNG = np.random.default_rng(0)
from tests.conftest import natural_datetime_unit
from tests.fixtures.f1_data_generator_specs_right import default_size
from tests.fixtures import f2_seed_oracle as oracle
from tests.fixtures.f2_seed_oracle import alias_oracle



# Test for integer generation with various types and ranges
@pytest.mark.parametrize("min, max,int_type", [
    (-1*2**7, (2**7 - 1), 'int8'),
    (-1*2**15, (2**15 - 1), 'int16'),
    (-1*2**31, (2**31 - 1), 'int32'),
    (-1*2**63, (2**63 - 1), 'int64'),
    (0, (2**8 - 1), 'uint8'),
    (0, (2**16 - 1), 'uint16'),
    (0, (2**32 - 1), 'uint32'),
    (0, (2**63 - 1), 'uint64'),
])
def test_gen_ints(min, max, int_type):
  kwargs = dict(size=10, min=min, max=max, int_type=int_type)
  real_result = NPCore.gen_ints(rng=RNG, **kwargs)
  assert len(real_result) == kwargs["size"]
  assert type(real_result) == np.ndarray
  assert str(type(real_result[0])) == f"<class 'numpy.{int_type}'>"
  item_size = real_result.itemsize
  total_size = real_result.nbytes
  assert item_size == np.dtype(int_type).itemsize
  assert total_size == item_size * kwargs["size"]


@pytest.mark.parametrize("min, max, int_type", [(0, 1000, 'int8'), (-1, 10, 'uint8')])
def test_gen_ints_bounds_not_fitting_int_type_are_rejected(min, max, int_type):
  with pytest.raises(ValueError):
    _ = NPCore.gen_ints(rng=RNG, size=10, min=min, max=max, int_type=int_type)


@pytest.mark.parametrize("int_type", ["int8", "uint8", "int16", "uint16", "int32", "int64"])
def test_gen_ints_values_do_not_depend_on_how_the_rows_are_split_into_calls(int_type):
  def split(sizes):
    rng = np.random.default_rng(1)
    return np.concatenate([NPCore.gen_ints(n, 0, 100, int_type, rng=rng) for n in sizes])

  for size, step in [(1000, 100), (20_000, 1001)]:
    whole = NPCore.gen_ints(size, 0, 100, int_type, rng=np.random.default_rng(1))
    np.testing.assert_array_equal(split(min(step, size - at) for at in range(0, size, step)), whole)
    assert (whole.dtype, whole.min(), whole.max()) == (np.dtype(int_type), 0, 100)


# Test for integer generation with size 0
def test_gen_ints_with_size_0(default_size):
  kwargs = dict(size=0, min=0, max=10)
  data = NPCore.gen_ints(rng=RNG, **kwargs)
  assert len(data) == 0


# Test for integer generation with inconsistent parameters
@pytest.mark.parametrize("size, min, max", [
    (10, 10**5, 10**1),
    (10, 0, -10**1),
    (-1, 0, 10**1)
])
def test_gen_ints_with_inconsistent_parameters(size, min, max):
  kwargs = dict(size=size, min=min, max=max)
  with pytest.raises(ValueError):
    _ = NPCore.gen_ints(rng=RNG, **kwargs)


# Test for float generation with various ranges and rounding
@pytest.mark.parametrize("size, min, max, decimals", [
    (10, 0, 10**4, 2),
    (10**4, 0, 10**4, 2),
    (10, 0, 10**4, 10),
    (10, 0, 10**4, 15),
    (10, 0, 10**18, 15),
])
def test_gen_floats(size, min, max, decimals):
  kwargs = dict(size=size, min=min, max=max, decimals=decimals)
  real_result = NPCore.gen_floats(rng=RNG, **kwargs)
  assert len(real_result) == kwargs["size"]
  assert type(real_result) == np.ndarray
  assert real_result.dtype == np.float64
  assert real_result.min() >= min
  assert real_result.max() <= max


def test_gen_floats_stay_within_fractional_bounds():
  values = NPCore.gen_floats(rng=RNG, size=10**4, min=9.99, max=10.5, decimals=2)
  assert values.min() >= 9.99 and values.max() <= 10.5
  assert values.max() > 10
  assert np.array_equal(values, values.round(2))


def test_gen_floats_with_equal_bounds_returns_that_value():
  assert NPCore.gen_floats(rng=RNG, size=10, min=5.25, max=5.25, decimals=2).tolist() == [5.25] * 10


# Test for float generation with inconsistent parameters
@pytest.mark.parametrize("size, min, max", [
    (10, 10**5, 10**1),
    (10, -10**1, -10**5),
    (-1, 0, 10**1)
])
def test_gen_floats_with_inconsistent_parameters(size, min, max):
  kwargs = dict(size=size, min=min, max=max)
  with pytest.raises(ValueError):
    _ = NPCore.gen_floats(rng=RNG, **kwargs)


@pytest.mark.parametrize("size, mean, std, decimals", [
    (100, 0, 1, 2),
    (10**4, 10**3, 10**2, 2),
    (100, 10**3, 10**2, 5),
    (100, 10**6, 10**5, 10),
])
def test_gen_floats_normal(size, mean, std, decimals):
  kwargs = dict(size=size, mean=mean, std=std, decimals=decimals)
  real_result = NPCore.gen_floats_normal(rng=RNG, **kwargs)
  assert len(real_result) == kwargs["size"]
  assert type(real_result) == np.ndarray
  assert real_result.dtype == np.float64
  assert abs(np.mean(real_result) - mean) < std * 3  # within 3 std devs
  assert abs(np.std(real_result) - std) < std * 0.5


def _values(result):
  return result.to_pylist() if isinstance(result, (pa.Array, pa.ChunkedArray)) else result.tolist()


@pytest.mark.parametrize("size, distincts", [
    (10, ["A", "B", "C"]),
    (10, [1, 2, 3, 4, 5]),
    (10, [True, False]),
    (10**4, ["value1", "value2", "value3"]),
])
def test_gen_distincts_low_cardinality(size, distincts):
  result = NPCore.gen_distincts(rng=RNG, size=size, distincts=distincts)
  assert len(result) == size
  assert all(item in distincts for item in _values(result))
  if isinstance(distincts[0], str):
    assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()




def test_gen_ints_fails_1(default_size):
  kwargs = dict(size=default_size, min=10**1, max=0)
  with pytest.raises(ValueError):
    _ = NPCore.gen_ints(rng=RNG, **kwargs)


def test_gen_ints_fails_2(default_size):
  kwargs = dict(size=-default_size, min=10**1, max=0)
  with pytest.raises(ValueError):
    _ = NPCore.gen_ints(rng=RNG, **kwargs)


def test_gen_distincts_high_cardinality(default_size):
  distincts = [f"value{i}" for i in range(default_size)]
  result = NPCore.gen_distincts(rng=RNG, size=default_size, distincts=distincts)
  assert len(result) == default_size
  assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()
  assert all(isinstance(item, str) for item in result.to_pylist())


def test_gen_unix_timestamps(default_size):
  result = NPCore.gen_unix_timestamps(default_size, '2024-07-05', '2024-07-06', date_format="%Y-%m-%d", rng=RNG)
  assert len(result) == default_size


@pytest.mark.parametrize("start, end, lo, hi", [
  ("1950-01-01", "1960-01-01", -631152000, -315619200),
  ("1969-12-31", "1970-01-02", -86400, 86400),
])
def test_gen_unix_timestamps_before_1970_stay_in_range(start, end, lo, hi):
  ts = NPCore.gen_unix_timestamps(10**4, start, end, rng=np.random.default_rng(3))
  assert lo <= ts.min() and ts.max() < hi and (ts < 0).any()


# 2020-01-01 and 2021-01-01, 1901-01-01 and 1970-01-01 as epoch seconds
@pytest.mark.parametrize("start, end, lo, hi", [("2020-01-01", "2021-01-01", 1577836800, 1609459200), ("1901-01-01", "1970-01-01", -2177452800, 0)])
def test_gen_date_and_gen_timestamp_are_the_arrow_form_of_the_epoch_seconds_draw(start, end, lo, hi):
  secs = np.random.default_rng(7).integers(lo, hi, 1000, dtype=np.int64)
  days = NPCore.gen_date(1000, start, end, rng=np.random.default_rng(7))
  micros = NPCore.gen_timestamp(1000, start, end, rng=np.random.default_rng(7))
  assert isinstance(days, pa.Array) and days.type == pa.date32()
  assert isinstance(micros, pa.Array) and micros.type == pa.timestamp("us", tz="UTC")
  assert days.cast(pa.int32()).to_pylist() == (secs // 86400).tolist()
  assert micros.cast(pa.int64()).to_pylist() == (secs * 10**6).tolist()


@pytest.mark.parametrize("gen, type", [("gen_date", pa.date32()), ("gen_timestamp", pa.timestamp("us", tz="UTC"))])
def test_gen_date_and_gen_timestamp_of_size_zero_keep_their_type(gen, type):
  result = getattr(NPCore, gen)(0, "2020-01-01", "2021-01-01", rng=np.random.default_rng(0))
  assert len(result) == 0 and result.type == type


def _decimals(size, min, max, scale=2, seed=7):
  return NPCore.gen_decimal(size, min, max, scale, rng=np.random.default_rng(seed))


@pytest.mark.parametrize("min, max, precision", [(0, 1000, 6), (-0.05, 0.09, 2), (-1000, 5, 6), (-10**15, 1, 18)])
def test_gen_decimal_type_is_decimal128_of_the_derived_precision_and_values_are_the_oracle_lattice(min, max, precision):
  result = _decimals(1000, min, max)
  assert isinstance(result, pa.Array) and result.type == pa.decimal128(precision, 2)
  values = result.to_pylist()
  assert values == oracle.decimal_values(np.random.default_rng(7), 1000, min, max, 2)
  assert all(isinstance(v, Decimal) and v.as_tuple().exponent == -2 and Decimal(str(min)) <= v <= Decimal(str(max)) for v in values)


def test_gen_decimal_reaches_both_inclusive_ends_and_no_other_value():
  assert set(_decimals(10**4, 0, 0.03).to_pylist()) == {Decimal("0.00"), Decimal("0.01"), Decimal("0.02"), Decimal("0.03")}


def test_gen_decimal_beyond_float64_spacing_is_the_oracle_lattice_at_precision_18():
  result = _decimals(10**4, 0, 10**15)
  assert result.type == pa.decimal128(18, 2)
  assert result.to_pylist() == oracle.decimal_values(np.random.default_rng(7), 10**4, 0, 10**15, 2)


def test_gen_decimal_of_size_zero_keeps_its_type():
  result = _decimals(0, 0, 1000)
  assert len(result) == 0 and result.type == pa.decimal128(6, 2)


def test_gen_dates(default_size):
  result = NPCore.gen_dates(default_size, '2020-01-01', '2024-12-31', date_format="%Y-%m-%d", rng=RNG)
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  assert len(result) == default_size


# ============================================================================
# ADDITIONAL TESTS FOR COMPLETE COVERAGE
# ============================================================================

# Tests for gen_uuid4
def test_gen_uuid4_basic(default_size):
  """Test UUID generation returns correct size and format."""
  result = NPCore.gen_uuid4(rng=RNG, size=default_size)
  assert len(result) == default_size
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  # Check UUID format (36 characters with dashes)
  for uuid_str in result.to_pylist():
    assert isinstance(uuid_str, str)
    assert len(uuid_str) == 36
    assert uuid_str.count('-') == 4


def test_gen_uuid4_uniqueness():
  """Test that generated UUIDs are unique."""
  size = 1000
  result = NPCore.gen_uuid4(rng=RNG, size=size)
  unique_uuids = set(result.to_pylist())
  assert len(unique_uuids) == size  # All should be unique


def test_gen_uuid4_zero_size_is_an_empty_arrow_string_array():
  result = NPCore.gen_uuid4(0, rng=np.random.default_rng(0))
  assert isinstance(result, pa.Array)
  assert result.type == pa.string()
  assert result.to_pylist() == []


# Tests for gen_booleans
def test_gen_booleans_default_probability(default_size):
  """Test boolean generation with default 50% probability."""
  result = NPCore.gen_booleans(rng=RNG, size=default_size, true_prob=0.5)
  assert len(result) == default_size
  assert type(result) == np.ndarray
  assert result.dtype == bool
  # Should have mix of True and False
  assert True in result
  assert False in result


@pytest.mark.parametrize("true_prob", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_gen_booleans_various_probabilities(true_prob):
  """Test boolean generation with various probabilities."""
  size = 10000
  result = NPCore.gen_booleans(rng=RNG, size=size, true_prob=true_prob)
  true_ratio = np.sum(result) / size
  
  # Allow 5% tolerance
  if true_prob == 0.0:
    assert true_ratio == 0.0
  elif true_prob == 1.0:
    assert true_ratio == 1.0
  else:
    assert abs(true_ratio - true_prob) < 0.05


# Tests for gen_ints_zfilled
@pytest.mark.parametrize("length", [4, 6, 8, 10, 12])
def test_gen_ints_zfilled_various_lengths(length, default_size):
  """Test zero-filled integer generation with various lengths."""
  result = NPCore.gen_ints_zfilled(rng=RNG, size=default_size, length=length)
  assert len(result) == default_size
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  
  # Check all are strings of correct length
  for item in result.to_pylist():
    assert isinstance(item, str)
    assert len(item) == length
    assert item.isdigit()


def test_gen_ints_zfilled_padding():
  """Test that zero-filling correctly pads numbers."""
  size = 100
  length = 8
  result = NPCore.gen_ints_zfilled(rng=RNG, size=size, length=length)
  
  # All should be 8 characters
  for item in result.to_pylist():
    assert len(item) == length
    # Should be valid integers when converted
    int_val = int(item)
    assert 0 <= int_val <= 10**length - 1


def test_gen_ints_zfilled_zero_size_is_an_empty_arrow_string_array():
  result = NPCore.gen_ints_zfilled(0, 5, rng=np.random.default_rng(0))
  assert isinstance(result, pa.Array)
  assert result.type == pa.string()
  assert result.to_pylist() == []


# Tests for gen_distincts_prop
def test_gen_distincts_prop_basic():
  """Test proportional distinct generation."""
  size = 1000
  distincts = {"A": 70, "B": 20, "C": 10}
  result = NPCore.gen_distincts_prop(rng=RNG, size=size, distincts=distincts)
  
  assert len(result) == size
  assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()
  assert all(item in distincts.keys() for item in _values(result))


def test_gen_distincts_prop_distribution():
  """Test that proportional distribution is approximately correct."""
  size = 10000
  distincts = {"Junior": 60, "Pleno": 30, "Senior": 10}
  result = NPCore.gen_distincts_prop(rng=RNG, size=size, distincts=distincts)
  
  # Count occurrences
  from collections import Counter
  counts = Counter(_values(result))
  
  total_weight = sum(distincts.values())
  
  # Check proportions (allow 5% tolerance)
  for key, weight in distincts.items():
    expected_ratio = weight / total_weight
    actual_ratio = counts[key] / size
    assert abs(actual_ratio - expected_ratio) < 0.05


def test_gen_distincts_prop_types_the_column_by_the_values_it_can_draw():
  result = NPCore.gen_distincts_prop(3, {1: 3, "a": 0}, rng=np.random.default_rng(1))
  assert _values(result) == [1, 1, 1]
  df = DataGenerator({"c": {"method": "weighted_choice", "weights": {1: 3, "a": 0}}}, seed=1).size(3).get_df()
  assert df["c"].tolist() == [1, 1, 1]


@pytest.mark.parametrize("distincts", [
    {"X": 1},
    {"A": 50, "B": 50},
    {"low": 10, "medium": 30, "high": 60}
])
def test_gen_distincts_prop_various_distributions(distincts):
  """Test proportional generation with various weight distributions."""
  size = 1000
  result = NPCore.gen_distincts_prop(rng=RNG, size=size, distincts=distincts)
  assert len(result) == size
  assert all(item in distincts.keys() for item in _values(result))


def test_a_weight_of_1e9_draws_without_a_list():
  tracemalloc.start()
  try:
    values = NPCore.gen_distincts_prop(1000, {"a": 10**9, "b": 1}, rng=np.random.default_rng(42))
    _, peak = tracemalloc.get_traced_memory()
  finally:
    tracemalloc.stop()
  assert peak < 2**20
  assert len(values) == 1000 and set(values.to_pylist()) <= {"a", "b"}


# Pinned from 0.8.0 (rng.choice over np.asarray(pool)), default_rng(1), size 8
def _draw(method, pool):
  return getattr(NPCore, method)(rng=np.random.default_rng(1), size=8, distincts=pool)


def test_gen_distincts_str_pool_is_arrow_text_with_the_080_values():
  result = _draw("gen_distincts", ["A", "B", "C"])
  assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()
  assert result.to_pylist() == ["B", "B", "C", "C", "A", "A", "C", "C"]


@pytest.mark.parametrize("pool, dtype, expected", [
  ([1, 2, 3, 4, 5], np.int64, [3, 3, 4, 5, 1, 1, 5, 5]),
  ([0.5, 1.5, 2.5], np.float64, [1.5, 1.5, 2.5, 2.5, 0.5, 0.5, 2.5, 2.5]),
  ([True, False], np.bool_, [True, False, False, False, True, True, False, False]),
])
def test_gen_distincts_numeric_pool_keeps_the_080_dtype_and_values(pool, dtype, expected):
  result = _draw("gen_distincts", pool)
  assert isinstance(result, np.ndarray) and result.dtype == dtype
  assert result.tolist() == expected


@pytest.mark.parametrize("weights, expected", [
  ({"A": 3, "B": 1}, ["B", "A", "A", "A", "A", "A", "A", "A"]),
  ({1: 2, "a": 3}, ["a", "a", "1", "a", "1", "a", "a", "a"]),
])
def test_gen_distincts_prop_text_keys_are_arrow_text_with_the_oracle_values(weights, expected):
  result = _draw("gen_distincts_prop", weights)
  assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()
  assert result.to_pylist() == expected


def test_gen_distincts_prop_int_keys_keep_the_dtype_and_oracle_values():
  result = _draw("gen_distincts_prop", {1: 2, 2: 3})
  assert isinstance(result, np.ndarray) and result.dtype == np.int64
  assert result.tolist() == [2, 2, 1, 2, 1, 2, 2, 2]


def test_gen_distincts_prop_none_key_stays_an_object_array():
  result = _draw("gen_distincts_prop", {None: 2, "a": 3})
  assert isinstance(result, np.ndarray) and result.dtype == object
  assert result.tolist() == ["a", "a", None, "a", None, "a", "a", "a"]


# Additional edge case tests
def test_gen_ints_zfilled_edge_case_small():
  """Test zero-filled integers with very small length."""
  size = 10
  length = 2
  result = NPCore.gen_ints_zfilled(rng=RNG, size=size, length=length)
  assert len(result) == size
  for item in result.to_pylist():
    assert len(item) == length
    assert 0 <= int(item) <= 99


def test_gen_booleans_edge_case_all_true():
  """Test boolean generation with 100% true probability."""
  size = 100
  result = NPCore.gen_booleans(rng=RNG, size=size, true_prob=1.0)
  assert all(result)


def test_gen_booleans_edge_case_all_false():
  """Test boolean generation with 0% true probability."""
  size = 100
  result = NPCore.gen_booleans(rng=RNG, size=size, true_prob=0.0)
  assert not any(result)

@pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset is Unix-only")
@pytest.mark.parametrize("tz", ["UTC", "America/Sao_Paulo", "Asia/Tokyo"])
def test_gen_unix_timestamps_and_dates_ignore_process_timezone(tz, monkeypatch):
  monkeypatch.setenv("TZ", tz)
  time.tzset()
  try:
    args = (3, "2024-01-01 00:00:00", "2024-01-01 00:00:01", "%Y-%m-%d %H:%M:%S")
    assert NPCore.gen_unix_timestamps(*args, rng=RNG).tolist() == [1704067200] * 3
    assert NPCore.gen_dates(*args, rng=RNG).to_pylist() == ["2024-01-01 00:00:00"] * 3
  finally:
    monkeypatch.undo()
    time.tzset()


def test_gen_uuid4_values_are_rfc4122_version_4():
  """gen_uuid4 yields unique RFC 4122 version-4 UUID strings."""
  values = NPCore.gen_uuid4(1000, rng=np.random.default_rng(0))
  texts = values.to_pylist()
  parsed = [uuid.UUID(v) for v in texts]
  assert {(u.version, u.variant) for u in parsed} == {(4, uuid.RFC_4122)}
  assert [str(u) for u in parsed] == texts
  assert len(set(texts)) == 1000


@pytest.mark.parametrize("seed, expected", [
  (0, ['5f82c2d9-cfeb-4fa3-a1d7-d982f8bd1045', 'b8e8cd4e-a93d-4d0a-9df0-4213b6273b04', '3b51de2c-787a-42d0-8e1c-40a67959aae9']),
  (42, ['8826d916-cdfb-41c6-81ff-91a761565a70', '2416da6e-c212-4ddb-8d88-00160eb686b2', 'eb819333-b501-4c18-8c53-c786ed62c2f9']),
])
def test_gen_uuid4_is_arrow_text_with_the_same_values_as_before(seed, expected):
  result = NPCore.gen_uuid4(3, rng=np.random.default_rng(seed))
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  assert result.to_pylist() == expected


def test_gen_ints_and_zfilled_reach_the_inclusive_max():
  assert set(NPCore.gen_ints(1000, 0, 1, rng=RNG).tolist()) == {0, 1}
  assert set(NPCore.gen_ints_zfilled(1000, 1, rng=RNG).to_pylist()) == set("0123456789")


@pytest.mark.parametrize("fmt, start, end", [
  ("%Y-%m-%d %H:%M:%S", "1999-12-31 23:00:00", "2000-01-01 01:00:00"),
  ("%Y-%m-%d", "1970-01-01", "9999-12-31"),
  ("%d/%m/%Y", "01/01/1970", "31/12/9999"),
  ("%Y-%m-%dT%H:%M:%S", "1970-01-01T00:00:00", "9999-12-31T23:59:59"),
  ("%Y%m%d %H%M%S.%f", "19700101 000000.000000", "99991231 235959.000000"),
  ("%Y-%m-%d", "2024-01-01", "2024-12-31"),
  ("%d·%m·%Y", "01·01·2024", "31·12·2024"),
  ("%Y-%m-%d", "1900-01-01", "1960-12-31"),
  ("%Y-%m-%d %H:%M:%S", "1969-12-31 23:00:00", "1970-01-01 01:00:00"),
  ("%Y-%m-%d %H:%M:%S", "1901-01-01", "2300-12-31"),
  ("%Y-%m-%d %H:%M:%S", "1969-12-31", "1970-01-02"),
  ("%H:%M", "1901-01-01", "2300-12-31"),
  ("%H:%M", "1969-12-31", "1970-01-02"),
  ("%d/%m/%Y %H", "1901-01-01", "2300-12-31"),
  ("%d/%m/%Y %H", "1969-12-31", "1970-01-02"),
  ("%Y%m%d%H%M%S", "1901-01-01", "2300-12-31"),
  ("%Y%m%d%H%M%S", "1969-12-31", "1970-01-02"),
])
@pytest.mark.parametrize("size", [10**4, 50])
def test_gen_dates_equals_per_row_utc_strftime(fmt, start, end, size):
  """gen_dates equals the per-row UTC strftime of its unix timestamps, for each documented date_format and a size below the distinct count."""
  from datetime import datetime, timedelta, timezone
  ts = NPCore.gen_unix_timestamps(size, start, end, fmt, rng=np.random.default_rng(7))
  expected = [(datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=int(t))).strftime(fmt) for t in ts]
  assert NPCore.gen_dates(size, start, end, fmt, rng=np.random.default_rng(7)).to_pylist() == expected


def test_gen_dates_zero_rows_returns_empty():
  result = NPCore.gen_dates(0, "2020-01-01", "2024-12-31", "%Y-%m-%d", rng=RNG)
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  assert result.to_pylist() == []


@pytest.mark.parametrize("fmt, start, end, expected", [
  ("%Y-%m-%d", "2020-01-01", "2024-12-31", ['2020-06-11', '2023-11-14', '2023-04-10']),
  ("%d/%m/%Y", "01/01/2020", "31/12/2024", ['11/06/2020', '14/11/2023', '10/04/2023']),
  ("%Y-%m-%d %H:%M:%S", "2020-01-01 00:00:00", "2020-01-02 00:00:00",
   ['2020-01-01 02:08:31', '2020-01-01 18:34:29', '2020-01-01 15:42:34']),
  ("%Y%m%d %H%M%S.%f", "20200101 000000.000000", "20200102 000000.000000",
   ['20200101 020831.000000', '20200101 183429.000000', '20200101 154234.000000']),
  ("%Y年%m月%d日", "2020年01月01日", "2024年12月31日", ['2020年06月11日', '2023年11月14日', '2023年04月10日']),
  ("%d·%m·%Y", "01·01·2020", "31·12·2024", ['11·06·2020', '14·11·2023', '10·04·2023']),
])
def test_gen_dates_is_arrow_text_with_the_same_values_as_before(fmt, start, end, expected):
  result = NPCore.gen_dates(3, start, end, fmt, rng=np.random.default_rng(42))
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  assert result.to_pylist() == expected


@pytest.mark.parametrize("fmt", ["", "abc"])
def test_gen_dates_of_a_format_without_directives_is_that_literal_for_every_row(fmt):
  assert NPCore.gen_dates(3, "2020-01-01", "2021-01-01", fmt, rng=np.random.default_rng(42)).to_pylist() == [fmt] * 3


def test_date_only_iso_bounds_are_independent_from_timestamp_output_format():
  try:
    actual = NPCore.gen_dates(
      6,
      "2026-02-03",
      "2026-02-05",
      "%Y-%m-%d %H:%M:%S",
      rng=np.random.default_rng(704),
    ).to_pylist()
  except ValueError as error:
    actual = error

  custom_timestamps = NPCore.gen_unix_timestamps(
    4,
    "03/02/2026 00:00:00",
    "04/02/2026 00:00:00",
    "%d/%m/%Y %H:%M:%S",
    rng=np.random.default_rng(704),
  )
  assert custom_timestamps.tolist() == [1770133933, 1770109790, 1770108215, 1770151804]
  assert (custom_timestamps < 1770163200).all()
  assert NPCore.gen_dates(
    4,
    "03/02/2026 00:00:00",
    "04/02/2026 00:00:00",
    "%d/%m/%Y %H:%M:%S",
    rng=np.random.default_rng(704),
  ).to_pylist() == [
    "03/02/2026 15:52:13",
    "03/02/2026 09:09:50",
    "03/02/2026 08:43:35",
    "03/02/2026 20:50:04",
  ]
  with pytest.raises(ValueError):
    NPCore.gen_unix_timestamps(
      1,
      "04/02/2026 00:00:00",
      "03/02/2026 00:00:00",
      "%d/%m/%Y %H:%M:%S",
      rng=np.random.default_rng(704),
    )

  assert actual == [
    "2026-02-04 07:44:26",
    "2026-02-03 18:19:41",
    "2026-02-03 17:27:11",
    "2026-02-04 17:40:08",
    "2026-02-03 12:28:56",
    "2026-02-04 08:48:48",
  ]


@pytest.mark.parametrize(("method", "kwargs", "expected_dtype", "expected_hash"), [
  ("exponential", {"scale": 2.5, "decimals": 3}, np.dtype("float64"),
   "e1cd3981cbfdd9fe1ec70f4431508c75202dfe752403bf4e45d3ef9ec1760fba"),
  ("lognormal", {"mean": 0.5, "std": 1.25, "decimals": 4}, np.dtype("float64"),
   "af947324566baea876ff400c6fba7ec72a08f01e03361e4e0a3071c5368fa869"),
])
def test_new_distribution_seeded_outputs_match_numpy_family(method, kwargs, expected_dtype, expected_hash):
  seed, size = 20261008, 1000
  oracle_kwargs = dict(kwargs)
  decimals = oracle_kwargs.pop("decimals", None)
  if method == "lognormal":
    oracle_kwargs["sigma"] = oracle_kwargs.pop("std")
  expected = getattr(np.random.default_rng(seed), method)(size=size, **oracle_kwargs)
  if decimals is not None:
    expected = np.round(expected, decimals)

  generator = getattr(NPCore, f"gen_{method}", None)
  assert generator is not None
  actual = generator(size=size, rng=np.random.default_rng(seed), **kwargs)
  assert np.array_equal(actual, expected)
  assert actual.dtype == expected_dtype
  assert hashlib.sha256(actual.tobytes()).hexdigest() == expected_hash


SAMPLER_SEED, SAMPLER_ROWS = 20261010, 10**4


def _poisson_weights(lam):
  width = 12 * lam ** 0.5 + 20
  low = max(0, int(lam - width))
  k = np.arange(low, int(lam + width) + 1)
  log_pmf = -lam + k * np.log(lam) - np.array([math.lgamma(x + 1) for x in k])
  return low, np.exp(log_pmf - log_pmf.max())


def _zipf_weights(a, n=1001):
  tail = n ** (1 - a) / (a - 1) + n ** -a / 2 + a * n ** (-a - 1) / 12 - a * (a + 1) * (a + 2) * n ** (-a - 3) / 720
  return np.append(np.arange(1, n, dtype=float) ** -a, tail)


def test_alias_sampler_values_equal_the_independent_oracle():
  u = lambda: np.random.default_rng(42).random(1000)
  keys, weights = ["a", "b", "c"], [3, 1, 6]
  prop = NPCore.gen_distincts_prop(1000, dict(zip(keys, weights)), rng=np.random.default_rng(42))
  assert prop.to_pylist() == [keys[i] for i in alias_oracle(weights, u())]
  low, pmf = _poisson_weights(3.5)
  assert NPCore.gen_poisson(1000, 3.5, rng=np.random.default_rng(42)).tolist() == (low + alias_oracle(pmf, u())).tolist()
  expected = alias_oracle(_zipf_weights(2.25), u()) + 1
  assert (expected == 1001).sum() == 0  # no tail draw at this seed, so the table draw is the whole stream
  assert NPCore.gen_zipf(1000, 2.25, rng=np.random.default_rng(42)).tolist() == expected.tolist()


def test_weighted_frequencies_are_within_four_sigma_of_their_shares():
  shares = {"a": 0.1, "b": 0.3, "c": 0.6, "never": 0}
  values = NPCore.gen_distincts_prop(10**4, shares, rng=np.random.default_rng(42)).to_pylist()
  assert "never" not in values
  for key, share in shares.items():
    assert abs(values.count(key) - 10**4 * share) <= 4 * (10**4 * share * (1 - share)) ** 0.5


def _four_sigma(draws, k, probability):
  sigma = (SAMPLER_ROWS * probability * (1 - probability)) ** 0.5
  return abs(int((draws == k).sum()) - SAMPLER_ROWS * probability) <= 4 * sigma


@pytest.mark.parametrize(("method", "kwargs", "expected_hash"), [
  ("poisson", {"lam": 3.5}, "61a39fc8990ca85ca79adba53731e95cbe0ca5a9afe6ba3c40a593e64af0e275"),
  ("zipf", {"a": 2.25}, "24c345ca6e89d73502b1699b0e858cef319df5ea88e920ae50a552a58b750406"),
])
def test_alias_samplers_seeded_output_hash(method, kwargs, expected_hash):
  actual = getattr(NPCore, f"gen_{method}")(size=1000, rng=np.random.default_rng(20261008), **kwargs)
  assert actual.dtype == np.dtype("int64")
  assert hashlib.sha256(actual.tobytes()).hexdigest() == expected_hash


@pytest.mark.parametrize(("method", "kwargs"), [("poisson", {"lam": 3.5}), ("zipf", {"a": 2.25})])
def test_alias_samplers_do_not_replay_the_numpy_stream(method, kwargs):
  actual = getattr(NPCore, f"gen_{method}")(size=1000, rng=np.random.default_rng(SAMPLER_SEED), **kwargs)
  numpy_stream = getattr(np.random.default_rng(SAMPLER_SEED), method)(size=1000, **kwargs)
  assert actual.dtype == np.dtype("int64")
  assert not np.array_equal(actual, numpy_stream)


@pytest.mark.parametrize("lam", [1, 3])
def test_poisson_support_and_pmf_within_four_sigma(lam):
  draws = NPCore.gen_poisson(size=SAMPLER_ROWS, lam=lam, rng=np.random.default_rng(SAMPLER_SEED))
  assert draws.dtype == np.dtype("int64") and draws.min() >= 0
  pmf = {1: {0: 0.36787944117144233, 1: 0.36787944117144233, 2: 0.18393972058572117},
         3: {0: 0.049787068367863944, 2: 0.22404180765538775, 3: 0.22404180765538775, 5: 0.10081881344492448}}[lam]
  assert all(_four_sigma(draws, k, p) for k, p in pmf.items())


def test_zipf_support_and_pmf_within_four_sigma():
  draws = NPCore.gen_zipf(size=SAMPLER_ROWS, a=2, rng=np.random.default_rng(SAMPLER_SEED))
  assert draws.dtype == np.dtype("int64") and draws.min() >= 1
  zeta2 = 1.6449340668482264
  assert all(_four_sigma(draws, k, k ** -2 / zeta2) for k in (1, 2, 3, 4))


def test_zipf_heavy_tail_is_exact_beyond_any_table():
  # a=1.05: P(X > 10**7) ~ 0.43 per row, so a missing value above 10**7 in 10**4 rows
  # means the tail is truncated at a table size.
  draws = NPCore.gen_zipf(size=SAMPLER_ROWS, a=1.05, rng=np.random.default_rng(SAMPLER_SEED))
  assert draws.dtype == np.dtype("int64") and draws.min() >= 1
  assert draws.max() > 10**7


def test_poisson_lam_zero_is_all_zeros_and_ceiling_generates():
  rng = np.random.default_rng(SAMPLER_SEED)
  assert NPCore.gen_poisson(size=50, lam=0, rng=rng).tolist() == [0] * 50
  at_ceiling = NPCore.gen_poisson(size=10, lam=10**6, rng=rng)
  assert at_ceiling.dtype == np.dtype("int64") and len(at_ceiling) == 10 and at_ceiling.min() > 0


def test_uniform_float_lattice_has_seeded_literal_golden():
  actual = NPCore.gen_floats(
    size=1000, min=-12.34, max=56.78, decimals=2,
    rng=np.random.default_rng(20261008),
  )
  expected = np.random.default_rng(20261008).integers(
    -1234, 5679, size=1000, dtype=np.int64,
  ) / 100
  assert np.array_equal(actual, expected)
  assert hashlib.sha256(actual.tobytes()).hexdigest() == "6b7225c0dab242709fa6172d3b658f431793822cf0a62d7b0805d4acb7990a07"


def test_uniform_float_lattice_reaches_exact_fractional_endpoints():
  values = NPCore.gen_floats(
    size=10**4, min=9.991, max=10.011, decimals=2,
    rng=np.random.default_rng(11),
  )
  assert set(values) == {10.0, 10.01}


def test_uniform_float_lattice_supports_signed_decimals():
  values = NPCore.gen_floats(
    size=100, min=91, max=109, decimals=-1,
    rng=np.random.default_rng(12),
  )
  assert values.tolist() == [100.0] * 100


def test_uniform_float_lattice_converts_finite_singletons_at_extreme_scales():
  value, decimals = 1e308, -308
  try:
    actual = NPCore.gen_floats(
      size=1, min=value, max=value, decimals=decimals,
      rng=np.random.default_rng(14),
    )
  except OverflowError as error:
    actual = error
  assert isinstance(actual, np.ndarray)
  assert actual.dtype == np.float64
  assert actual.tolist() == [value]


def test_uniform_float_lattice_preserves_negative_extreme_decimals_without_context_or_global_changes():
  value, decimals = 1e308, -308
  digit_limit = sys.get_int_max_str_digits()
  with localcontext() as context:
    context.prec = 2
    actual = NPCore.gen_floats(
      size=1, min=value, max=value, decimals=decimals,
      rng=np.random.default_rng(16),
    )
  assert sys.get_int_max_str_digits() == digit_limit
  assert actual.dtype == np.float64
  assert actual.tolist() == [value]


@pytest.mark.parametrize(("minimum", "maximum", "decimals"), [
  (1, 1, 309),
  (1, 1, -309),
])
def test_uniform_float_decimals_beyond_308_is_refused(minimum, maximum, decimals):
  with pytest.raises(ValueError):
    NPCore.gen_floats(
      size=10, min=minimum, max=maximum, decimals=decimals,
      rng=np.random.default_rng(17),
    )


@pytest.mark.parametrize(("minimum", "maximum", "decimals"), [
  (0, 1e19, 0),
  (0, 10**4, 15),
  (1e19, 1e19 + 1e5, 0),
  (-1e19, -1e19 + 10, 0),
])
def test_uniform_float_grid_beyond_2_pow_53_steps_draws_uniform_within_bounds(minimum, maximum, decimals):
  first = NPCore.gen_floats(size=10_000, min=minimum, max=maximum, decimals=decimals, rng=np.random.default_rng(18))
  again = NPCore.gen_floats(size=10_000, min=minimum, max=maximum, decimals=decimals, rng=np.random.default_rng(18))
  assert first.dtype == np.float64
  assert len(first) == 10_000
  assert first.min() >= minimum
  assert first.max() <= maximum
  assert np.array_equal(first, again)


def test_legacy_normal_seeded_golden_is_unchanged():
  values = NPCore.gen_floats_normal(
    size=1000, mean=12.5, std=3.25, decimals=4,
    rng=np.random.default_rng(20261008),
  )
  assert hashlib.sha256(values.tobytes()).hexdigest() == "9930878da3e03580439114bb2b98d83ccc30718fecc1e87aa894871d7b83fb66"


@pytest.mark.parametrize(("method", "kwargs"), [
  pytest.param("gen_floats_normal", {"mean": 1e300, "std": 1, "decimals": 10}, id="normal-huge-mean"),
  pytest.param("gen_floats_normal", {"mean": 0, "std": 10, "decimals": 308}, id="normal-decimals-308"),
  pytest.param("gen_exponential", {"scale": 1, "decimals": 308}, id="exponential-decimals-308"),
  pytest.param("gen_lognormal", {"mean": 0, "std": 1, "decimals": 308}, id="lognormal-decimals-308"),
])
def test_rounding_never_turns_a_finite_draw_into_inf(method, kwargs):
  values = getattr(NPCore, method)(size=1000, rng=np.random.default_rng(7), **kwargs)
  assert np.isfinite(values).all()


@pytest.mark.parametrize(("value", "expected_dtype"), [
  (None, "object"),
  (True, "bool"),
  (7, "int64"),
  (1.5, "float64"),
  ("fixed", "string[pyarrow]"),
  (b"fixed", "object"),
  (date(2026, 10, 8), "object"),
  (datetime(2026, 10, 8, 12, 30), f"datetime64[{natural_datetime_unit()}]"),
  (Decimal("1.25"), "object"),
])
def test_constant_repeats_declared_scalars_with_natural_pandas_dtype(value, expected_dtype):
  try:
    result = DataGenerator({
      "constant": {"method": "constant", "value": value}
    }, seed=14).size(3).get_df()["constant"]
  except (ColumnGenerationError, KeyError) as error:
    result = error

  assert not isinstance(result, (ColumnGenerationError, KeyError))
  assert result.tolist() == [value, value, value]
  assert str(result.dtype) == expected_dtype


def test_constant_consumes_no_rng_and_does_not_change_seeded_columns():
  random_column = {"method": "integer", "min": 0, "max": 10}
  without_constant = DataGenerator({"random": random_column}, seed=15).size(100).get_df()
  try:
    with_constant = DataGenerator({
      "constant": {"method": "constant", "value": "fixed"},
      "random": random_column,
    }, seed=15).size(100).get_df()
  except (ColumnGenerationError, KeyError) as error:
    with_constant = error

  assert not isinstance(with_constant, (ColumnGenerationError, KeyError))
  assert with_constant["constant"].tolist() == ["fixed"] * 100
  assert np.array_equal(with_constant["random"].to_numpy(), without_constant["random"].to_numpy())


@pytest.mark.parametrize("length, expected", [
  (1, ["0", "7", "6"]),
  (7, ["0892509", "7739560", "6545715"]),
  (10, ["7739560485", "4388784397", "8585979199"]),
  (18, ["773956048555963429", "438878439752052425", "858597919911382541"]),
])
def test_gen_ints_zfilled_is_arrow_text_with_the_same_values_as_before(length, expected):
  result = NPCore.gen_ints_zfilled(3, length, rng=np.random.default_rng(42))
  assert isinstance(result, (pa.Array, pa.ChunkedArray))
  assert result.type == pa.string()
  assert result.to_pylist() == expected


def test_fixed_text_splits_into_chunks_without_changing_the_values():
  rows = np.frombuffer(b"0123456789abcdefghij", np.uint8).reshape(4, 5).copy()
  whole = fixed_text(rows)
  chunked = fixed_text(rows, max_chunk_bytes=10)
  assert isinstance(chunked, pa.ChunkedArray) and chunked.num_chunks == 2
  assert chunked.type == pa.string()
  assert chunked.to_pylist() == whole.to_pylist() == ["01234", "56789", "abcde", "fghij"]


@pytest.mark.parametrize("size", [3, 0])
def test_gen_constant_text_is_arrow_text(size):
  result = NPCore.gen_constant(size, "fixed", rng=np.random.default_rng(1))
  assert isinstance(result, (pa.Array, pa.ChunkedArray)) and result.type == pa.string()
  assert result.to_pylist() == ["fixed"] * size


@pytest.mark.parametrize("value, dtype", [
  (7, np.dtype(np.int64)),
  (1.5, np.dtype(np.float64)),
  (True, np.dtype(np.bool_)),
  (None, np.dtype(object)),
])
def test_gen_constant_non_text_stays_ndarray(value, dtype):
  result = NPCore.gen_constant(3, value, rng=np.random.default_rng(1))
  assert isinstance(result, np.ndarray) and result.dtype == dtype
  assert result.tolist() == [value] * 3


@pytest.mark.parametrize("value", ["fixed", 7])
def test_gen_constant_draws_nothing(value):
  rng = np.random.default_rng(1)
  before = rng.bit_generator.state
  NPCore.gen_constant(5, value, rng=rng)
  assert rng.bit_generator.state == before


def _sha(values):
  return hashlib.sha256(np.asarray(values).tobytes()).hexdigest()


@pytest.mark.parametrize("call, expected_hash", [
  (lambda rng: NPCore.gen_ints(1000, 0, 1000, "int32", rng=rng), "c18f905e36ef6fcebce39e102fc2035681704e01007c56c922801e02a33bc60c"),
  (lambda rng: NPCore.gen_booleans(1000, 0.3, rng=rng), "99ff144e3a7a708ad72749bf7e187ede1b00a4321bafd324fc02abdb48a23c3f"),
  (lambda rng: NPCore.gen_booleans(1000, 0, rng=rng), "541b3e9daa09b20bf85fa273e5cbd3e80185aa4ec298e765db87742b70138a53"),
  (lambda rng: NPCore.gen_booleans(1000, 0.5, rng=rng), "cb4363ab12b3c5188c7f7d4dc74828fef54e952be2d2c69570bf256aab1701a0"),
  (lambda rng: NPCore.gen_booleans(1000, 1, rng=rng), "353c38352a855c80f4ecb0793a76493228541b5fab5ef7af26effac91e77ec46"),
  (lambda rng: NPCore.gen_unix_timestamps(1000, "2020-01-01", "2021-01-01", rng=rng), "b20d427300ad15f14136a2987d088f9c15329f488ab364d6d4017ac19f9b76ad"),
])
def test_gen_numeric_injected_rng_golden(call, expected_hash):
  assert _sha(call(np.random.default_rng(42))) == expected_hash


def test_gen_distincts_prop_injected_rng_golden():
  values = NPCore.gen_distincts_prop(1000, {"a": 3, "b": 1, "c": 6}, rng=np.random.default_rng(42))
  joined = ",".join(values.to_pylist())
  assert hashlib.sha256(joined.encode()).hexdigest() == "4f8a67544f4e88474046959b8f099eff87225039d794fe39a7e880d3513b78ef"


def test_gen_constant_injected_rng_values():
  assert NPCore.gen_constant(3, "x", rng=np.random.default_rng(42)).to_pylist() == ["x", "x", "x"]
  assert NPCore.gen_constant(3, 7, rng=np.random.default_rng(42)).tolist() == [7, 7, 7]


def _native_text_cases():
  utc = pa.timestamp("us", tz="UTC")
  return [
    (pa.array([date(2024, 1, 2), date(1, 1, 1), date(9999, 12, 31), None], pa.date32()),
     ["2024-01-02", "0001-01-01", "9999-12-31", None]),
    (pa.array([v * 10 ** 6 if v is not None else None for v in (1704164645, -1, -62135596800, 253402300799, None)], utc),
     ["2024-01-02T03:04:05Z", "1969-12-31T23:59:59Z", "0001-01-01T00:00:00Z", "9999-12-31T23:59:59Z", None]),
    (pa.array([Decimal("12"), Decimal("-5"), None], pa.decimal128(10, 0)), ["12", "-5", None]),
    (pa.array([Decimal("12.30"), Decimal("0.05"), Decimal("-0.05"), Decimal("0"), None], pa.decimal128(10, 2)),
     ["12.30", "0.05", "-0.05", "0.00", None]),
    (pa.array([Decimal("0.000000000000000005"), Decimal("-0.5")], pa.decimal128(18, 18)),
     ["0.000000000000000005", "-0.500000000000000000"]),
    (pa.array([1704164645 * 10 ** 6, 1704164645 * 10 ** 6 + 2], pa.timestamp("us", tz="UTC")),
     ["2024-01-02T03:04:05.000000Z", "2024-01-02T03:04:05.000002Z"]),
    (pa.array([Decimal("999999999999999999"), Decimal("-999999999999999999")], pa.decimal128(18, 0)),
     ["999999999999999999", "-999999999999999999"]),
  ]


@pytest.mark.parametrize("array,expected", _native_text_cases())
def test_native_text_forms(array, expected):
  from rand_engine.core._np_core import native_text
  out = native_text(array)
  assert out.type == pa.string()
  assert out.to_pylist() == expected


@pytest.mark.parametrize("array", [pa.array([1, None, 3], pa.int64()), pa.array(["a", None], pa.string()),
                                   pa.array([1, 2], pa.timestamp("ms", tz="UTC")), pa.array([1, 2], pa.timestamp("s", tz="UTC")),
                                   pa.array([1, 2], pa.timestamp("us")),
                                   pa.array([Decimal("1.5"), Decimal("10")], pa.decimal128(38, 18)),
                                   pa.array([Decimal("1.5")], pa.decimal128(38, 18)),
                                   pa.array([Decimal("1E+2"), None], pa.decimal128(3, -2))])
def test_native_text_passes_other_types_through(array):
  from rand_engine.core._np_core import native_text
  assert native_text(array).equals(array)


def test_native_text_gives_one_type_to_a_whole_second_and_a_sub_second_timestamp_batch():
  from rand_engine.core._np_core import native_text
  us = pa.timestamp("us", tz="UTC")
  whole, fraction = (native_text(pa.array([1704164645 * 10 ** 6 + extra], us)) for extra in (0, 2))
  assert whole.type == fraction.type == pa.string()
  assert (whole.to_pylist(), fraction.to_pylist()) == (["2024-01-02T03:04:05Z"], ["2024-01-02T03:04:05.000002Z"])


@pytest.mark.parametrize("fmt, same", [("%Y %Y", lambda t: t[:4] == t[5:]), ("%d/%m/%d", lambda t: t[:2] == t[6:])])
def test_gen_dates_renders_a_repeated_directive_with_the_same_value_each_time(fmt, same):
  out = NPCore.gen_dates(50, "2020-01-01", "2024-12-31", fmt, rng=np.random.default_rng(3)).to_pylist()
  assert len(set(out)) > 1 and all(same(t) for t in out)
