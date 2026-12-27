import copy
import inspect
from random import randint
import pickle
import numpy as np
import pandas as pd
import pyarrow as pa
import pytest
from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from tests.conftest import natural_datetime_unit
from tests.fixtures.f1_right_specs import (
    rand_spec_with_kwargs,
    rand_spec_with_args,
    rand_spec_with_related_columns,
    rand_spec_with_transformers,
    rand_spec_lambda_with_kwargs,
    rand_spec_all_methods
)

from tests.fixtures.f3_integrations import (
    df_size,
    microbatch_size,
    batch_size,
)




@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_with_kwargs_spec(rand_spec_with_kwargs, size):
  df_data = DataGenerator(rand_spec_with_kwargs).size(size).get_df()
  assert df_data.shape[0] == size
  assert rand_spec_with_kwargs.keys() == set(df_data.columns)


def test_create_df_simple_with_kwargs_spec_lambda_size(rand_spec_with_kwargs):
  min_size = 10**2
  max_size = 10**3
  df_data = DataGenerator(rand_spec_with_kwargs).size(lambda: randint(min_size, max_size)).get_df()
  assert min_size <= df_data.shape[0] <= max_size
  assert rand_spec_with_kwargs.keys() == set(df_data.columns)



@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_with_lazy_spec(rand_spec_lambda_with_kwargs, size):
  df_data = DataGenerator(rand_spec_lambda_with_kwargs()).size(size).get_df()
  assert df_data.shape[0] == size
  assert rand_spec_lambda_with_kwargs().keys() == set(df_data.columns)


@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_with_related_columns(rand_spec_with_related_columns, size):
  df_data = DataGenerator(rand_spec_with_related_columns).size(size).get_df()
  assert df_data.shape[0] == size
  columns = []
  for k, v in rand_spec_with_related_columns.items():
    columns.append(k) if "cols" not in v else columns.extend(v["cols"])
  assert set(columns) == set(df_data.columns)



@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_with_inline_transformer(rand_spec_with_transformers, size):
  df_data = DataGenerator(rand_spec_with_transformers).size(size).get_df()
  assert df_data.shape[0] == size
  # Check transformed columns exist
  assert "timestamp" in df_data.columns
  assert "email" in df_data.columns
  assert "price" in df_data.columns
  # Verify transformers were applied
  assert all("@example.com" in email for email in df_data["email"])
  assert all("/" in ts for ts in df_data["timestamp"])  # Date format check



@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_pandas_df_transformer(size, rand_spec_with_args):
  df_data_1 = DataGenerator(rand_spec_with_args).size(size).get_df()
  # Transform temperature column
  transformers = [
    lambda df: df.assign(temp_fahrenheit=(df["temperature"] * 9/5) + 32),
  ]
  df_data_2 = DataGenerator(rand_spec_with_args).transformers(transformers).size(size).get_df()
  assert df_data_1.shape[0] == size
  assert df_data_2.shape[0] == size
  assert "temp_fahrenheit" in df_data_2.columns
  # Verify transformation is correct
  assert all(df_data_2["temp_fahrenheit"] > df_data_2["temperature"])



@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_with_seed(rand_spec_with_args, size):
  df_data_1 = DataGenerator(rand_spec_with_args, seed=1).size(size).get_df()
  df_data_2 = DataGenerator(rand_spec_with_args, seed=1).size(size).get_df()
  assert df_data_1.equals(df_data_2)
  assert df_data_1.shape == df_data_2.shape



@pytest.mark.parametrize("size", [10**1, 10**2, 10**3])
def test_create_df_simple_without_seed(rand_spec_with_args, size):
  """
  This test checks if the DataGenerator can generate a pandas DataFrame with the specified number of rows
  using a variable seed.
  """
  df_data_1 = DataGenerator(rand_spec_with_args).size(size).get_df()
  df_data_2 = DataGenerator(rand_spec_with_args).size(size).get_df()
  assert df_data_1.shape == df_data_2.shape
  assert  not df_data_1.equals(df_data_2)


@pytest.mark.parametrize("size", [10**2, 10**3])
def test_create_df_with_all_methods(rand_spec_all_methods, size):
  """
  Test spec that uses ALL available DataGenerator methods.
  Validates complete method coverage.
  """
  df_data = DataGenerator(rand_spec_all_methods).size(size).get_df()
  assert df_data.shape[0] == size
  
  # Check NPCore methods
  assert "id" in df_data.columns  # integer
  assert "code" in df_data.columns  # digit_string
  assert "price" in df_data.columns  # float
  assert "rating" in df_data.columns  # normal
  assert "category" in df_data.columns  # choice
  assert "tier" in df_data.columns  # weighted_choice
  assert "created_at" in df_data.columns  # epoch_seconds
  assert "uuid" in df_data.columns  # uuid4
  assert "is_verified" in df_data.columns  # boolean
  
  # Check PyCore correlated columns
  assert "device" in df_data.columns  # choice_map
  assert "os" in df_data.columns  # choice_map
  assert "trade_type" in df_data.columns  # weighted_choice_map
  assert "trade_side" in df_data.columns  # weighted_choice_map
  assert "industry" in df_data.columns  # choice_levels
  assert "sub_industry" in df_data.columns  # choice_levels
  assert "company_size" in df_data.columns  # choice_levels
  assert "ip_address" in df_data.columns  # compose
  
  # Validate data types and ranges
  assert df_data["id"].between(1, 1000000).all()
  assert df_data["is_verified"].isin([True, False]).all()
  assert df_data["category"].isin(["A", "B", "C"]).all()
  assert df_data["tier"].isin(["gold", "silver", "bronze"]).all()


def test_create_df_with_multiple_transformers(rand_spec_with_transformers):
  """
  Test that multiple transformers on same column are applied in sequence.
  """
  size = 10**2
  df_data = DataGenerator(rand_spec_with_transformers).size(size).get_df()
  
  # Price has 2 transformers: multiply by 1.1, then round
  assert all(isinstance(price, float) for price in df_data["price"])
  # All prices should be > 11.0 (min 10.0 * 1.1) and < 110.0 (max 100.0 * 1.1)
  assert df_data["price"].min() >= 11.0
  assert df_data["price"].max() <= 110.0


def test_correlated_columns_distinct_map(rand_spec_with_related_columns):
  """
  Test choice_map creates valid parent-child relationships.
  """
  size = 10**2
  df_data = DataGenerator(rand_spec_with_related_columns).size(size).get_df()
  
  # Check device_type and os_type correlation
  for _, row in df_data.iterrows():
    device = row["device_type"]
    os = row["os_type"]
    if device == "smartphone":
      assert os in ["android", "iOS"]
    elif device == "desktop":
      assert os in ["linux", "windows", "macos"]


def test_complex_distincts_ip_address(rand_spec_all_methods):
  """
  Test compose generates valid IP addresses.
  """
  size = 10**2
  df_data = DataGenerator(rand_spec_all_methods).size(size).get_df()
  
  # Validate IP format: x.x.x.x
  for ip in df_data["ip_address"]:
    parts = ip.split(".")
    assert len(parts) == 4
    # First octet should be from ["192", "172", "10"]
    assert parts[0] in ["192", "172", "10"]
    # Other octets should be numbers
    for part in parts[1:]:
      assert 0 <= int(part) <= 255



def test_checkpoint_surface_is_gone():
  """DataGenerator exposes no db_checkpoint and no option attribute."""
  g = DataGenerator({"id": {"method": "pk"}})
  assert not hasattr(g, "db_checkpoint")
  assert not hasattr(g, "option")


@pytest.fixture
def every_np_method(rand_spec_all_methods):
  dates = dict(method="date_text", start="2024-01-01", end="2024-12-31", date_format="%Y-%m-%d")
  return {**rand_spec_all_methods, "day": dates}


def test_generator_leaves_global_numpy_state_untouched(every_np_method, tmp_path):
  """Construction, get_df, one stream_dict microbatch and one batch write leave numpy's global RNG state unchanged."""
  before = pickle.dumps(np.random.get_state())
  gen = DataGenerator(every_np_method, seed=1).size(10)
  gen.get_df()
  next(gen.stream_dict())
  gen.write.format("csv").save(str(tmp_path / "out"))
  assert pickle.dumps(np.random.get_state()) == before


def test_same_seed_generators_return_identical_frames(every_np_method):
  """Same seed gives identical frames, uuid4 included; a second get_df on one generator differs."""
  gen = DataGenerator(every_np_method, seed=5).size(200)
  one = gen.get_df()
  assert one.equals(DataGenerator(every_np_method, seed=5).size(200).get_df())
  assert not gen.get_df().equals(one)
  assert not one.equals(DataGenerator(every_np_method, seed=6).size(200).get_df())


def test_another_generator_running_in_between_does_not_change_a(every_np_method):
  """Another generator running in between does not change a seeded generator's output."""
  expected = DataGenerator(every_np_method, seed=5).size(200).get_df()
  a = DataGenerator(every_np_method, seed=5).size(200)
  DataGenerator(every_np_method, seed=6).size(200).get_df()
  assert a.get_df().equals(expected)


def test_callable_spec_is_evaluated_once_per_get_df_and_per_microbatch():
  """Lazy-spec guard (PLAN §3): validation evaluates it once, then once per batch."""
  calls = []
  def spec():
    calls.append(1)
    return {"n": dict(method="integer", min=0, max=9)}
  gen = DataGenerator(spec, seed=1).size(2)
  gen.get_df()
  assert len(calls) == 2
  stream = gen.stream_dict(min_throughput=10**4, max_throughput=10**4)
  for _ in range(4): next(stream)
  assert len(calls) == 4


@pytest.mark.parametrize("method, expected", [
  ("date_text", {"2024-01-01"}),
  ("epoch_seconds", set(range(1704067200, 1704153600))),
])
def test_documented_date_spec_without_date_format_generates(method, expected):
  spec = {"d": {"method": method, "start": "2024-01-01", "end": "2024-01-02"}}
  df = DataGenerator(spec, seed=1).size(1000).get_df()
  assert len(df) == 1000
  assert set(df["d"].tolist()) <= expected


def test_modifier_zero_rates_are_bit_identical_and_consume_no_rng():
  plain = {
    "fixed": {"method": "constant", "value": 1},
    "draw": {"method": "integer", "min": 0, "max": 100},
  }
  modified = {
    "fixed": {
      "method": "constant",
      "value": 1,
      "anomaly_rate": 0,
      "anomaly_values": [99],
      "null_rate": 0,
    },
    "draw": {"method": "integer", "min": 0, "max": 100},
  }

  expected = DataGenerator(plain, seed=2026).size(12).get_df()
  actual = DataGenerator(modified, seed=2026).size(12).get_df()

  assert actual.equals(expected)


def test_modifier_active_rates_leave_global_numpy_state_untouched():
  spec = {
    "value": {
      "method": "constant",
      "value": 1,
      "anomaly_rate": 0.5,
      "anomaly_values": [90, 91],
      "null_rate": 0.5,
    }
  }
  before = pickle.dumps(np.random.get_state())

  DataGenerator(spec, seed=2026).size(12).get_df()

  assert pickle.dumps(np.random.get_state()) == before


def test_modifier_seeded_anomaly_mask_and_values_match_literal():
  spec = {
    "value": {
      "method": "constant",
      "value": 1,
      "anomaly_rate": 0.5,
      "anomaly_values": [90, 91],
    }
  }

  actual = DataGenerator(spec, seed=2026).size(12).get_df()["value"].tolist()

  assert [value != 1 for value in actual] == [
    True, False, False, False, True, False, True, False, False, True, False, True,
  ]
  assert [value for value in actual if value != 1] == [90, 91, 90, 91, 90]
  assert actual == [90, 1, 1, 1, 91, 1, 90, 1, 1, 91, 1, 90]


def test_modifier_anomaly_rate_one_replaces_every_non_null_row_without_widening():
  spec = {
    "value": {
      "method": "integer",
      "min": 1, "max": 2, "int_type": "int8",
      "anomaly_rate": 1,
      "anomaly_values": [7],
    }
  }

  series = DataGenerator(spec, seed=2026).size(5).get_df()["value"]

  assert series.tolist() == [7, 7, 7, 7, 7]
  assert series.isna().tolist() == [False, False, False, False, False]
  assert str(series.dtype) == "int8"


def test_modifier_anomaly_write_never_touches_caller_array_or_sibling_column():
  caller = np.arange(5, dtype=np.int64)
  spec = {
    "value": {
      "method": "constant", "value": 0,
      "anomaly_rate": 1, "anomaly_values": [-1],
    }
  }

  df = DataGenerator(spec, seed=2026).transformers([
    lambda frame: pd.DataFrame({"value": caller, "sibling": caller}, copy=False)
  ]).size(5).get_df()

  assert df["value"].tolist() == [-1, -1, -1, -1, -1]
  assert caller.tolist() == [0, 1, 2, 3, 4]
  assert df["sibling"].tolist() == [0, 1, 2, 3, 4]


@pytest.mark.parametrize("source, anomaly, expected_dtype", [
  ("base", "replacement", "string[pyarrow]"),
  (None, "replacement", "object"),
])
def test_modifier_anomaly_accepts_compatible_object_scalars(source, anomaly, expected_dtype):
  spec = {
    "value": {
      "method": "constant",
      "value": source,
      "anomaly_rate": 1,
      "anomaly_values": [anomaly],
    }
  }

  series = DataGenerator(spec, seed=2026).size(4).get_df()["value"]

  assert series.tolist() == ["replacement", "replacement", "replacement", "replacement"]
  assert str(series.dtype) == expected_dtype


def test_modifier_null_mask_runs_last_and_wins_on_overlap():
  spec = {
    "value": {
      "method": "constant",
      "value": 1,
      "anomaly_rate": 0.5,
      "anomaly_values": [90, 91],
      "null_rate": 0.5,
    }
  }

  series = DataGenerator(spec, seed=2026).size(12).get_df()["value"]
  actual = series.astype("object").where(series.notna(), None).tolist()

  assert series.isna().tolist() == [
    True, True, True, False, False, True, False, True, True, True, True, False,
  ]
  assert actual == [None, None, None, 1, 91, None, 90, None, None, None, None, 90]


def test_modifier_single_column_alias_uses_generated_name_for_anomaly_and_null():
  spec = {
    "source": {
      "method": "constant",
      "value": 1,
      "cols": ["target"],
      "anomaly_rate": 0.5,
      "anomaly_values": [90, 91],
      "null_rate": 0.5,
    }
  }
  result = None
  try:
    result = DataGenerator(spec, seed=2026).size(12).get_df()
  except RandEngineError as error:
    result = error

  assert not isinstance(result, RandEngineError)
  assert result.columns.tolist() == ["target"]
  series = result["target"]
  actual = series.astype("object").where(series.notna(), None).tolist()
  assert actual == [91, None, 1, 1, None, 1, 1, 90, 1, 90, None, None]
  assert str(series.dtype) == "Int64"


def test_modifier_default_text_nulls_are_pd_na_in_arrow_string():
  spec = {
    "value": {
      "method": "constant",
      "value": "fixed",
      "null_rate": 1,
    }
  }

  series = DataGenerator(spec, seed=2026).size(3).get_df()["value"]

  assert series.tolist() == [pd.NA, pd.NA, pd.NA]
  assert str(series.dtype) == "string[pyarrow]"


def test_modifier_transformed_string_nulls_are_pd_na():
  spec = {
    "value": {
      "method": "constant",
      "value": "fixed",
      "null_rate": 1,
    }
  }

  series = (
    DataGenerator(spec, seed=2026)
    .transformers([lambda frame: frame.astype({"value": "string"})])
    .size(3)
    .get_df()["value"]
  )

  assert series.tolist() == [pd.NA, pd.NA, pd.NA]
  assert str(series.dtype) == "string"


def test_modifier_pipeline_orders_embedded_global_then_anomaly():
  spec = {
    "value": {
      "method": "constant",
      "value": 1,
      "apply": [lambda value: value + 1],
      "anomaly_rate": 0.5,
      "anomaly_values": [99],
    }
  }

  actual = (
    DataGenerator(spec, seed=2030)
    .transformers([lambda frame: frame.assign(value=frame["value"] * 10)])
    .size(6)
    .get_df()["value"]
    .tolist()
  )

  assert actual == [20, 99, 99, 20, 99, 99]


@pytest.mark.parametrize("method, kwargs, transformers, expected_dtype", [
  ("integer", {"min": -2, "max": 2, "int_type": "int8"}, [], "Int8"),
  ("integer", {"min": 0, "max": 2, "int_type": "uint16"}, [], "UInt16"),
  ("boolean", {"true_rate": 0.5}, [], "boolean"),
  ("float", {"min": -1, "max": 1, "decimals": 2}, [], "float64"),
  (
    "date_text",
    {"start": "2026-01-01", "end": "2026-01-02", "date_format": "%Y-%m-%d"},
    [pd.Timestamp],
    f"datetime64[{natural_datetime_unit()}]",
  ),
  ("constant", {"value": "fixed"}, [], "string[pyarrow]"),
])
def test_modifier_null_rate_one_uses_dtype_specific_missing_values(
  method, kwargs, transformers, expected_dtype,
):
  column = {"method": method, **kwargs, "null_rate": 1}
  if transformers:
    column["apply"] = transformers

  series = DataGenerator({"value": column}, seed=2026).size(4).get_df()["value"]

  assert series.isna().tolist() == [True, True, True, True]
  assert str(series.dtype) == expected_dtype


def test_modifier_pipeline_refuses_global_transformer_row_count_change():
  spec = {"value": {"method": "constant", "value": 1}}
  caught = None
  try:
    DataGenerator(spec, seed=2026).transformers(
      [lambda frame: frame.iloc[:-1]]
    ).size(4).get_df()
  except RandEngineError as error:
    caught = error

  assert isinstance(caught, RandEngineError)


def test_modifier_anomaly_compatibility_is_checked_after_transformers():
  spec = {
    "value": {
      "method": "integer",
      "min": 0, "max": 2,
      "anomaly_rate": 1,
      "anomaly_values": [99],
    }
  }
  caught = None
  try:
    DataGenerator(spec, seed=2026).transformers(
      [lambda frame: frame.assign(value=frame["value"].astype(str))]
    ).size(4).get_df()
  except RandEngineError as error:
    caught = error

  assert isinstance(caught, RandEngineError)


@pytest.mark.parametrize("method, kwargs, anomaly", [
  ("integer", {"min": -2, "max": 2, "int_type": "int8"}, 1.5),
  ("integer", {"min": 0, "max": 2, "int_type": "uint8"}, 256),
  ("boolean", {"true_rate": 0.5}, 1),
])
def test_modifier_anomaly_refuses_values_that_cannot_preserve_the_series_dtype(
  method, kwargs, anomaly,
):
  spec = {
    "value": {
      "method": method,
      **kwargs,
      "anomaly_rate": 1,
      "anomaly_values": [anomaly],
    }
  }
  caught = None
  try:
    DataGenerator(spec, seed=2026).size(4).get_df()
  except RandEngineError as error:
    caught = error

  assert isinstance(caught, RandEngineError)


# Golden seeded outputs: seed 42, 10**3 rows, UTC run. A deliberate output change rewrites its line here, the commit body saying why.
GOLDEN_SHA256 = {
  "integer": "d108cc57c252246178d2059059b6e3bb339875fb8e12266d69ed7603595bc84e",
  "digit_string": "6670b20fc7dda0ee709e19b41dd7fe16c40c153d3fb6e90f8f5d2f60c1c5b0b6",
  "float": "26b0243ae4bcec3e3fe1920030635f2c3fd43534f15de247c1cb835595f77781",
  "normal": "af37f525b9a1b9afc901fdef7b1830e8b4df4cc531a4e6533779c67740c28d91",
  "exponential": "9b3e087a999e59d1550a2b0a80cc8a2797f722d5387e2e9a27c472283ceae806",
  "lognormal": "bc6fe04a760b73f798f4ab99515a48b0bb4976ddca229af92a187f98bb5e3f5a",
  "poisson": "858403fc13fc64493cd4e958e20d5a764a7701c6545e70cc8a7f6548926dabf7",
  "zipf": "3accd615b23efe2a99b306b911c33a43e7bac4e1ed7bd28da02272bc703f164f",
  "constant": "68a0959e5b03e1ce29df5d9238b1499c66228bff6fced2572bf9dd2656957820",
  "choice": "92b1b0a9e930211a1ab5790120476ee806c7d2f382ca6755404c55ba2d67b4a7",
  "weighted_choice": "e1faf4080002e598bf31478bb5a630598cf5c9440f7e5a9b42caae5b554a6473",
  "epoch_seconds": "8fe07f25b05e64e63f5de49acff686fd9ab7d2192e5a13fa335ce3225b063c00",
  "uuid4": "e63a14fc7eedbb14416bb93cd4f0ab7ba48c720746e16013c25c185840549c81",
  "boolean": "e287c4b21bc169c50124c07c7ecd7cff63e126266c5bd225eab474a85974d226",
  "date_text": "59b84bdd683f070af6da592de115ab2a27c6870a04a3eb5c5a24863fc61b5b23",
  "choice_map": "57dc0a71098c0c1be616a99527a8dc5a26a07e2efac2ef4ea870f2a003fe86a6",
  "choice_levels": "6893a18e8c5a87f41acb03b2aed49f5ee0b2bbfaa3ed0ed87e52a22330be60bf",
  "weighted_choice_map": "43cd6da0cc5435a6d4461f9a7ba71bcc6979b0cb21351418ad92143444e99b4c",
  "compose": "fe22a4b0de1de76063f4e1c8d07fd6b2662fffd158c5f1303373615245c3236c",
  "date": "59b84bdd683f070af6da592de115ab2a27c6870a04a3eb5c5a24863fc61b5b23",
  "timestamp": "6714267cfa92642fd91d367b250cab16aed17994a65af6098737b5b5ebdb767d",
  "decimal": "b9f7408855a568a57b165b1675da4d730df5f348deb587151dda54bfdfabaf7b",
}


def test_golden_covers_every_numpy_method():
  from benchmarks.speed import SAMPLE_KWARGS
  from rand_engine.main._rand_generator import RandGenerator
  assert set(GOLDEN_SHA256) == set(SAMPLE_KWARGS) - {"pk", "fk"} == set(RandGenerator({}).map_methods()) - {"pk", "fk"}


@pytest.mark.parametrize("method", sorted(GOLDEN_SHA256))
def test_golden_seeded_output(method):
  import hashlib
  import json
  from benchmarks.speed import column
  df = DataGenerator({"c": column(method)}, seed=42).size(10**3).get_df()
  assert hashlib.sha256(json.dumps(df.to_dict("list"), default=str).encode()).hexdigest() == GOLDEN_SHA256[method]


def test_golden_multi_column_draw_order():
  import hashlib
  import json
  from benchmarks.speed import SINK_SPEC
  df = DataGenerator(SINK_SPEC, seed=42).size(10**3).get_df()
  assert hashlib.sha256(json.dumps(df.to_dict("list")).encode()).hexdigest() == "379cac7f50f6cdc3e58061cc92e0efce8f5c44e67ea614d4d774b43880aa1c09"


def test_every_generated_text_column_is_arrow():
  from benchmarks.speed import COLS, SAMPLE_KWARGS
  arrow = pd.ArrowDtype(pa.string())
  text = ["digit_string", "choice", "weighted_choice", "uuid4", "date_text", "compose"]
  spec = {m: {"method": m, **SAMPLE_KWARGS[m]} for m in text}
  spec["constant"] = {"method": "constant", "value": "x"}
  for m, cols in COLS.items():
    spec[m] = {"method": m, "cols": [f"{m}_{c}" for c in cols], **SAMPLE_KWARGS[m]}
  spec["pk"] = {"method": "pk", "style": "sequence", "start": 1, "step": 1, "format": "id-{}"}
  spec["fk"] = {"method": "fk", "references": "parent.pk"}
  dataset = {"tables": {"parent": {"rows": 10, "columns": {"pk": spec["pk"]}}, "child": {"rows": 20, "columns": spec}}}
  df = DataGenerator.from_dataset(dataset, "child", seed=1).get_df()
  expected = {m: arrow for m in text + ["constant", "pk", "fk"]}
  expected.update({f"{m}_{c}": arrow for m, cols in COLS.items() for c in cols})
  assert df.dtypes.to_dict() == expected


def test_non_text_columns_keep_dtype_and_mixed_text_is_arrow():
  spec = {
    "i": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"},
    "f": {"method": "float", "min": 0, "max": 9, "decimals": 2},
    "b": {"method": "boolean", "true_rate": 0.5},
    "k": {"method": "constant", "value": 1},
    "pk": {"method": "pk", "style": "sequence", "start": 1, "step": 1},
    "ts": {"method": "epoch_seconds", "start": "2020-01-01", "end": "2020-12-31", "date_format": "%Y-%m-%d"},
    "mixed": {"method": "weighted_choice", "weights": {"a": 1, 2: 1}},
  }
  df = DataGenerator(spec, seed=1).size(20).get_df()
  assert df.dtypes.astype(str).to_dict() == {
    "i": "int64", "f": "float64", "b": "bool", "k": "int64", "pk": "int64", "ts": "int64", "mixed": "string[pyarrow]"}
  assert {v for v in df["mixed"]} == {"a", "2"}


def test_text_null_rate_writes_pd_na_and_keeps_arrow():
  spec = {"v": {"method": "constant", "value": "fixed", "null_rate": 0.5}}

  series = DataGenerator(spec, seed=2026).size(8).get_df()["v"]

  assert [v is pd.NA for v in series] == [False, True, True, False, True, True, False, False]
  assert [v for v in series if v is not pd.NA] == ["fixed", "fixed", "fixed", "fixed"]
  assert series.dtype == pd.ArrowDtype(pa.string())


def test_text_anomaly_rate_keeps_arrow():
  spec = {"v": {"method": "constant", "value": "fixed", "anomaly_rate": 0.5, "anomaly_values": ["odd"]}}

  series = DataGenerator(spec, seed=2026).size(8).get_df()["v"]

  assert series.tolist() == ["fixed", "fixed", "fixed", "fixed", "odd", "fixed", "odd", "fixed"]
  assert series.dtype == pd.ArrowDtype(pa.string())


def test_stream_dict_text_null_is_python_none():
  from itertools import islice
  spec = {"v": {"method": "constant", "value": "fixed", "null_rate": 0.5}}

  rows = list(islice(DataGenerator(spec, seed=2026).size(8).stream_dict(1000, 1000), 8))

  assert [r["v"] for r in rows] == ["fixed", None, None, "fixed", None, None, "fixed", "fixed"]


SIZE_SPEC = {"v": {"method": "constant", "value": 1}}
UNSET_SIZE = "No size set: call .size(n) with an int or a callable returning one."
BAD_SIZES = [
  (-5, "size must be a non-negative integer, got -5"),
  (2.5, "size must be a non-negative integer, got 2.5"),
  ("3", "size must be a non-negative integer, got '3'"),
  (True, "size must be a non-negative integer, got True"),
]


def _sized(size, make):
  return DataGenerator(SIZE_SPEC).size(make(size))


@pytest.mark.parametrize("make", [lambda v: v, lambda v: (lambda: v)], ids=["value", "callable"])
@pytest.mark.parametrize("bad, message", BAD_SIZES)
def test_bad_size_refused_at_get_df_stream_and_save(bad, message, make, tmp_path):
  with pytest.raises(RandEngineError) as df_error:
    _sized(bad, make).get_df()
  with pytest.raises(RandEngineError) as stream_error:
    next(_sized(bad, make).stream_dict())
  out = tmp_path / "out"
  with pytest.raises(RandEngineError) as save_error:
    _sized(bad, make).write.format("csv").save(str(out))

  assert [str(df_error.value), str(stream_error.value), str(save_error.value)] == [message] * 3
  assert not out.exists()


def test_numpy_integer_size_is_accepted():
  assert DataGenerator(SIZE_SPEC).size(np.int64(3)).get_df().shape[0] == 3


def test_zero_size_gives_empty_frame():
  df = DataGenerator(SIZE_SPEC).size(0).get_df()

  assert df.shape == (0, 1)


def test_unset_size_stream_dict_raises_the_literal_message():
  with pytest.raises(RandEngineError) as stream_error:
    next(DataGenerator(SIZE_SPEC).stream_dict())

  assert str(stream_error.value) == UNSET_SIZE


_TWO = {"method": "choice", "values": ["1", "2"]}
VALIDATED_BUT_UNGENERABLE = {
  "dates_bad_format": {"d": {"method": "date_text", "start": "01/01/2020", "end": "2023-01-01"}},
  "dates_start_after_end": {"d": {"method": "date_text", "start": "2024-01-01", "end": "2023-01-01"}},
  "unix_bad_date": {"u": {"method": "epoch_seconds", "start": "2020-13-45", "end": "2021-01-01"}},
  "prop_all_zero": {"c": {"method": "weighted_choice", "weights": {"a": 0, "b": 0}}},
  "distincts_mixed_types": {"c": {"method": "choice", "values": ["a", 1]}},
  "complex_multichar_replacement": {"c": {"method": "compose", "pattern": "ab-ab", "slot": "ab", "parts": [_TWO, _TWO]}},
}
ANOMALY_SPEC = {"a": {"method": "integer", "min": 0, "max": 9,
                      "anomaly_rate": 0.1, "anomaly_values": ["x"]}}
FK_NO_PARENT_AT_ROW_0 = {"tables": {
  "parent": {"rows": 10, "columns": {"id": {"method": "pk", "start": 1}}},
  "child": {"rows": 10, "columns": {"parent_id": {"method": "fk", "references": "parent.id",
    "born_before": {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1}}}}}}
UNGENERABLE_RECORDS = {
  "dates_bad_format": ("out_of_domain", "d.start"),
  "dates_start_after_end": ("out_of_domain", "d.end"),
  "unix_bad_date": ("out_of_domain", "u.start"),
  "prop_all_zero": ("out_of_domain", "c.weights"),
  "distincts_mixed_types": ("out_of_domain", "c.values"),
  "complex_multichar_replacement": ("out_of_domain", "c.slot"),
}
CONSTRUCTION_REFUSALS = {
  **{name: (spec, [UNGENERABLE_RECORDS[name]]) for name, spec in VALIDATED_BUT_UNGENERABLE.items()},
  "anomaly_values_dtype": (ANOMALY_SPEC, [("cannot_generate", "a")]),
  "anomaly_values_dtype_empty_transformers": ({"a": {**ANOMALY_SPEC["a"], "anomaly_rate": 0.5, "apply": []}}, [("cannot_generate", "a")]),
  "fk_born_before_no_parent_at_row_0": (FK_NO_PARENT_AT_ROW_0, [("cannot_generate", "parent_id")]),
}


def _construction_refusal(spec, table=None):
  with pytest.raises(SpecValidationError) as error:
    DataGenerator.from_dataset(spec, table, seed=1) if table else DataGenerator(spec, seed=1)
  (record,) = error.value.errors
  return record


def test_cannot_generate_for_anomaly_values_names_anomaly_values_and_no_exception_class():
  record = _construction_refusal(ANOMALY_SPEC)
  assert (record["code"], record["path"]) == ("cannot_generate", "a")
  assert "anomaly_values" in str(record["fix"])
  assert "Error" not in record["message"]
  assert len(DataGenerator({"a": {**ANOMALY_SPEC["a"], "anomaly_values": [99]}}, seed=1).size(3).get_df()) == 3


def test_cannot_generate_from_the_first_level_draw_names_born_before_and_the_corrected_spec_constructs():
  record = _construction_refusal(FK_NO_PARENT_AT_ROW_0, "child")
  assert (record["code"], record["path"]) == ("cannot_generate", "parent_id")
  assert "born_before" in str(record["fix"]) and "anomaly_values" not in str(record["fix"])
  corrected = copy.deepcopy(FK_NO_PARENT_AT_ROW_0)
  corrected["tables"]["child"]["columns"]["parent_id"]["born_before"]["parent_start"] = 0
  assert len(DataGenerator.from_dataset(corrected, "child", seed=1).get_df()) == 10


def test_cannot_generate_from_a_first_level_draw_nobody_named_has_no_fix():
  record = _construction_refusal({"c": {"method": "choice", "values": [np.array([1, 2])]}})
  assert (record["code"], record["path"], record["fix"]) == ("cannot_generate", "c", None)


def _records(error):
  return [(e["code"], e["path"]) for e in error.value.errors]
VALID_SPEC = {"v": {"method": "constant", "value": 1}}


@pytest.mark.parametrize("spec, expected", CONSTRUCTION_REFUSALS.values(), ids=CONSTRUCTION_REFUSALS)
def test_validated_spec_that_cannot_generate_is_refused_at_construction(spec, expected):
  with pytest.raises(SpecValidationError) as error:
    DataGenerator.from_dataset(spec, "child", seed=1) if "tables" in spec else DataGenerator(spec, seed=1)
  assert _records(error) == expected


@pytest.mark.parametrize("bad, expected", [CONSTRUCTION_REFUSALS[n] for n in VALIDATED_BUT_UNGENERABLE], ids=list(VALIDATED_BUT_UNGENERABLE))
def test_callable_spec_gone_bad_is_refused_at_each_call_that_evaluates_it(bad, expected, tmp_path):
  current = {"spec": VALID_SPEC}
  generator = DataGenerator(lambda: current["spec"], seed=1).size(3)
  assert len(generator.get_df()) == 3
  current["spec"] = bad
  out = tmp_path / "out.csv"

  with pytest.raises(SpecValidationError) as error:
    generator.get_df()
  assert _records(error) == expected
  with pytest.raises(SpecValidationError) as error:
    generator.write.format("csv").save(str(out))
  assert _records(error) == expected
  with pytest.raises(SpecValidationError) as error:
    next(generator.stream_dict(1000, 1000))
  assert _records(error) == expected
  assert not out.exists()


# Seed contract: each column draws from its own streams, so a column's values depend on the seed and its spec key only.
from tests.fixtures import f2_seed_oracle as oracle


def _rows(df):
  return {c: [None if pd.isna(v) else v for v in df[c].tolist()] for c in df.columns}


def _chunked(spec, seed=11, parts=10, rows=100):
  generator = DataGenerator(spec, seed=seed).size(rows)
  frames = [generator.get_df() for _ in range(parts)]
  return _rows(pd.concat(frames, ignore_index=True))


def test_column_values_are_independent_of_other_columns():
  a = {"method": "integer", "min": 0, "max": 10**6, "int_type": "int64"}
  b = {"method": "normal", "mean": 0, "std": 10**6, "decimals": 2}
  c = {"method": "choice", "values": ["A", "B", "C", "D", "E"]}
  expected = {k: oracle.column(5, k, 200, v) for k, v in {"a": a, "b": b, "c": c}.items()}
  layouts = {
    "append": {"a": a, "b": b, "c": c},
    "insert": {"c": c, "a": a, "b": b},
    "reorder": {"b": b, "a": a},
  }
  for name, spec in layouts.items():
    got = _rows(DataGenerator(spec, seed=5).size(200).get_df())
    assert got == {k: expected[k] for k in spec}, name
  nulled = _rows(DataGenerator({"a": {**a, "null_rate": 0.3}, "b": b, "c": c}, seed=5).size(200).get_df())
  assert nulled["b"] == expected["b"] and nulled["c"] == expected["c"]
  assert nulled["a"] == oracle.column(5, "a", 200, {**a, "null_rate": 0.3})
  assert any(v is None for v in nulled["a"])
  assert all(n is None or n == e for n, e in zip(nulled["a"], expected["a"]))


def test_non_str_spec_key_streams_differ_from_its_text_key():
  col = {"method": "integer", "min": 0, "max": 10**6, "int_type": "int64"}
  got = _rows(DataGenerator({1: col, "1": col}, seed=5).size(50).get_df())
  assert got == {1: oracle.column(5, 1, 50, col), "1": oracle.column(5, "1", 50, col)}
  assert got[1] != got["1"]


@pytest.mark.parametrize("method", sorted(oracle.CHUNK_INVARIANT))
def test_chunked_get_df_equals_one_call_for_the_chunk_invariant_methods(method):
  spec = {"c": {"method": method, **oracle.CHUNK_INVARIANT[method]}}
  one_call = _rows(DataGenerator(spec, seed=11).size(1000).get_df())
  assert _chunked(spec) == one_call == {"c": oracle.column(11, "c", 1000, spec["c"])}


@pytest.mark.parametrize("method", sorted(oracle.ANOMALIES))
def test_chunked_get_df_equals_one_call_with_null_and_anomaly_rate(method):
  spec = {"c": {"method": method, **oracle.CHUNK_INVARIANT[method], "null_rate": 0.2,
                "anomaly_rate": 0.1, "anomaly_values": oracle.ANOMALIES[method]}}
  one_call = _rows(DataGenerator(spec, seed=11).size(1000).get_df())
  assert _chunked(spec) == one_call == {"c": oracle.column(11, "c", 1000, spec["c"])}
  assert any(v is None for v in one_call["c"]) and any(v in oracle.ANOMALIES[method] for v in one_call["c"])


@pytest.mark.parametrize("fmt", ["csv", "parquet"])
def test_max_rows_per_batch_files_equal_get_df(fmt, tmp_path):
  spec = {
    "i": {"method": "integer", **oracle.CHUNK_INVARIANT["integer"], "null_rate": 0.2},
    "f": {"method": "normal", **oracle.CHUNK_INVARIANT["normal"]},
    "d": {"method": "choice", **oracle.CHUNK_INVARIANT["choice"]},
    "u": {"method": "uuid4"},
  }
  expected = _rows(DataGenerator(spec, seed=11).size(1000).get_df())
  path = tmp_path / f"out.{fmt}"
  DataGenerator(spec, seed=11).size(1000).write.format(fmt).option("maxRowsPerBatch", 100).save(str(path))
  read = pd.read_csv(path) if fmt == "csv" else pd.read_parquet(path)
  assert _rows(read) == expected


def test_from_dataset_is_a_classmethod_yielding_the_table_rows():
  dataset = {"tables": {"t": {"rows": 4, "columns": {"id": {"method": "pk", "start": 10}}}}}
  assert DataGenerator.from_dataset(dataset, "t", seed=1).get_df()["id"].tolist() == [10, 11, 12, 13]
  assert list(inspect.signature(DataGenerator.from_dataset).parameters) == ["dataset", "table", "seed", "max_memory"]


@pytest.mark.parametrize("seed", [1, 42])
@pytest.mark.parametrize("start, end", [("2020-01-01", "2025-12-31"), ("1901-01-01", "1969-12-31")])
def test_date_and_timestamp_columns_have_arrow_dtypes_and_null_rate_gives_pd_na(seed, start, end):
  bounds = {"start": start, "end": end}
  spec = {"d": {"method": "date", **bounds}, "t": {"method": "timestamp", **bounds}}
  df = DataGenerator(spec, seed=seed).size(10**4).get_df()
  assert df["d"].dtype == pd.ArrowDtype(pa.date32())
  assert df["t"].dtype == pd.ArrowDtype(pa.timestamp("us", tz="UTC"))
  for key, unit, convert in [("d", pa.int32(), lambda secs: secs // 86400), ("t", pa.int64(), lambda secs: secs * 10**6)]:
    expected = convert(oracle.epoch_draw(seed, key, 10**4, start, end)).tolist()
    assert pa.array(df[key]).cast(unit).to_pylist() == expected
    nulled = DataGenerator({key: {**spec[key], "null_rate": 0.2}}, seed=seed).size(10**4).get_df()[key]
    mask = oracle.null_rows(seed, key, 10**4, 0.2)
    assert mask.any() and nulled.isna().tolist() == mask.tolist()
    assert all(v is pd.NA for v in nulled[mask])
    assert [v for v, m in zip(pa.array(nulled).cast(unit).to_pylist(), mask) if not m] == [v for v, m in zip(expected, mask) if not m]


@pytest.mark.parametrize("seed", [1, 42])
def test_decimal_column_is_decimal128_on_the_oracle_lattice_and_null_rate_gives_pd_na(seed):
  spec = {"c": {"method": "decimal", "min": 0, "max": 1000, "scale": 2}}
  df = DataGenerator(spec, seed=seed).size(10**4).get_df()
  assert df["c"].dtype == pd.ArrowDtype(pa.decimal128(6, 2))
  expected = oracle.decimal_draw(seed, "c", 10**4, 0, 1000, 2)
  assert df["c"].tolist() == expected
  nulled = DataGenerator({"c": {**spec["c"], "null_rate": 0.2}}, seed=seed).size(10**4).get_df()["c"]
  mask = oracle.null_rows(seed, "c", 10**4, 0.2)
  assert mask.any() and nulled.isna().tolist() == mask.tolist() and all(v is pd.NA for v in nulled[mask])
  assert [v for v, m in zip(nulled, mask) if not m] == [v for v, m in zip(expected, mask) if not m]


def test_compose_of_date_timestamp_and_decimal_draws_the_parts_in_order_from_the_one_stream_in_the_text_form():
  parts = [{"method": "date", "start": "1901-01-01", "end": "1969-12-31"}, {"method": "timestamp", "start": "2020-01-01", "end": "2025-12-31"},
           {"method": "decimal", "min": -5, "max": 5, "scale": 2}]
  spec = {"c": {"method": "compose", "pattern": "x|x|x", "slot": "x", "parts": parts}}
  assert DataGenerator(spec, seed=7).size(3).get_df()["c"].tolist() == [
    "1942-09-05|2024-09-07T07:54:04Z|-0.15", "1926-01-14|2021-08-22T09:03:21Z|2.14", "1922-09-05|2022-07-28T13:07:42Z|-3.33"]


def test_seed_takes_none_and_non_negative_integers_and_a_numpy_integer_draws_as_the_int():
  spec = {"v": {"method": "integer", "min": 0, "max": 10**9}}
  for seed in (0, np.int64(3), None):
    assert len(DataGenerator(spec, seed=seed).size(3).get_df()) == 3
  assert DataGenerator(spec, seed=3).size(100).get_df().equals(DataGenerator(spec, seed=np.int64(3)).size(100).get_df())


def test_a_budget_under_1_mb_is_printed_in_kb():
  with pytest.raises(RandEngineError) as error:
    DataGenerator(SIZE_SPEC, max_memory="1KB").size(200_000).get_df()

  assert ", above max_memory 1 KB; " in str(error.value)


@pytest.mark.parametrize("transformers", [(f for f in [len]), {len}, len, ["x"]], ids=["generator", "set", "function", "text"])
def test_transformers_refuses_what_is_not_a_list_or_tuple_of_functions(transformers):
  with pytest.raises(RandEngineError) as error:
    DataGenerator(SIZE_SPEC).transformers(transformers)

  assert error.value.fix


@pytest.mark.parametrize("kind", [list, tuple])
def test_two_get_df_calls_apply_a_list_of_transformers_twice(kind):
  generator = DataGenerator(SIZE_SPEC).size(2).transformers(kind([lambda df: df.assign(v=df["v"] + 100)]))

  assert [generator.get_df()["v"].tolist() for _ in range(2)] == [[101, 101], [101, 101]]


_INTEGER = {"method": "integer", "min": 0, "max": 9}
_PAIRS = {"method": "choice_map", "map": {"phone": ["android", "ios"], "pc": ["linux"]}}


@pytest.mark.parametrize("spec, size, expected", [
  # one output name, not the spec key
  ({"c": {**_INTEGER, "cols": ["n"], "apply": [lambda v: v * 10]}}, 3, {"n": [40, 70, 40]}),
  # several names, the spec key among them: that output alone
  ({"c": {**_PAIRS, "cols": ["c", "os"], "apply": [str.upper]}}, 4, {"c": ["PHONE", "PC", "PHONE", "PHONE"], "os": ["ios", "linux", "ios", "ios"]}),
  # several names, none the spec key: the first output alone
  ({"m": {**_PAIRS, "cols": ["device", "os"], "apply": [str.upper]}}, 4, {"device": ["PHONE", "PC", "PHONE", "PHONE"], "os": ["android", "linux", "ios", "ios"]}),
], ids=["renamed", "key-among-names", "key-not-among-names"])
def test_apply_runs_on_the_output_of_its_column_whatever_cols_names_it(spec, size, expected):
  generator = DataGenerator(spec, seed=1).size(size)

  assert generator.get_df().to_dict("list") == expected
  assert generator.plan()["rows"] == size
