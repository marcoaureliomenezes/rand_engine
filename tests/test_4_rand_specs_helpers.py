import builtins
import copy
import random

import numpy as np
import pyarrow as pa
import pytest
from faker.generator import random as faker_random

from rand_engine import DataGenerator, RandSpecs
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError


def _helper(name):
  helper = getattr(RandSpecs, name, None)
  assert callable(helper), f"RandSpecs.{name} must be a callable helper"
  return helper


def _records(error):
  return [(e["code"], e["path"]) for e in error.value.errors]


def _numpy_state_equal(left, right):
  return (
      left[0] == right[0]
      and np.array_equal(left[1], right[1])
      and left[2:] == right[2:]
  )


SUPPORTED_SCHEMA = pa.schema([
    pa.field("flag", pa.bool_(), nullable=True, metadata={b"label": b"ignored"}),
    pa.field("i8", pa.int8()),
    pa.field("i16", pa.int16()),
    pa.field("i32", pa.int32()),
    pa.field("i64", pa.int64()),
    pa.field("u8", pa.uint8()),
    pa.field("u16", pa.uint16()),
    pa.field("u32", pa.uint32()),
    pa.field("u64", pa.uint64()),
    pa.field("f32", pa.float32()),
    pa.field("f64", pa.float64()),
    pa.field("text", pa.string()),
    pa.field("large_text", pa.large_string()),
    pa.field("day32", pa.date32()),
    pa.field("day64", pa.date64()),
    pa.field("moment", pa.timestamp("us")),
    pa.field("nothing", pa.null()),
])


EXPECTED_SCHEMA_SPEC = {
    "flag": {"method": "boolean", "true_rate": 0.5},
    "i8": {"method": "integer", "min": 0, "max": 100, "int_type": "int8"},
    "i16": {"method": "integer", "min": 0, "max": 100, "int_type": "int16"},
    "i32": {"method": "integer", "min": 0, "max": 100, "int_type": "int32"},
    "i64": {"method": "integer", "min": 0, "max": 100, "int_type": "int64"},
    "u8": {"method": "integer", "min": 0, "max": 100, "int_type": "uint8"},
    "u16": {"method": "integer", "min": 0, "max": 100, "int_type": "uint16"},
    "u32": {"method": "integer", "min": 0, "max": 100, "int_type": "uint32"},
    "u64": {"method": "integer", "min": 0, "max": 100, "int_type": "uint64"},
    "f32": {"method": "float", "min": 0, "max": 1, "decimals": 2},
    "f64": {"method": "float", "min": 0, "max": 1, "decimals": 2},
    "text": {"method": "uuid4"},
    "large_text": {"method": "uuid4"},
    "day32": {"method": "date", "start": "2000-01-01", "end": "2030-12-31"},
    "day64": {"method": "date", "start": "2000-01-01", "end": "2030-12-31"},
    "moment": {"method": "timestamp", "start": "2000-01-01", "end": "2030-12-31"},
    "nothing": {"method": "constant", "value": None},
}


def test_from_schema_maps_every_supported_arrow_type_and_generates_declared_outputs():
  from_schema = _helper("from_schema")

  spec = from_schema(SUPPORTED_SCHEMA)

  assert type(spec) is dict
  assert spec == EXPECTED_SCHEMA_SPEC
  frame = DataGenerator(spec, seed=31).size(4).get_df()
  assert frame.dtypes.astype(str).to_dict() == {
      "flag": "bool",
      "i8": "int8",
      "i16": "int16",
      "i32": "int32",
      "i64": "int64",
      "u8": "uint8",
      "u16": "uint16",
      "u32": "uint32",
      "u64": "uint64",
      "f32": "float64",
      "f64": "float64",
      "text": "string[pyarrow]",
      "large_text": "string[pyarrow]",
      "day32": "date32[day][pyarrow]",
      "day64": "date32[day][pyarrow]",
      "moment": "timestamp[us, tz=UTC][pyarrow]",
      "nothing": "object",
  }
  assert frame["nothing"].tolist() == [None] * 4


def test_from_schema_merges_flat_overrides_but_whole_method_overrides_replace_defaults():
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("count", pa.int16()), pa.field("amount", pa.decimal128(12, 2))])
  overrides = {
      "count": {"min": 7, "null_rate": 0.25},
      "amount": {"method": "constant", "value": "12.34"},
  }

  spec = from_schema(schema, overrides=overrides)

  assert spec == {
      "count": {
          "method": "integer",
          "min": 7, "max": 100, "int_type": "int16",
          "null_rate": 0.25,
      },
      "amount": {"method": "constant", "value": "12.34"},
  }


def test_from_schema_copies_schema_and_nested_override_inputs():
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("value", pa.int32(), metadata={b"source": b"caller"})])
  overrides = {"value": {"min": 9, "apply": [str]}}
  schema_before = schema.serialize().to_pybytes()
  overrides_before = copy.deepcopy(overrides)

  result = from_schema(schema, overrides=overrides)
  result["value"]["min"] = 77
  result["value"]["apply"].append(int)

  assert schema.serialize().to_pybytes() == schema_before
  assert overrides == overrides_before


@pytest.mark.parametrize("invalid", [{"x": pa.int8()}, pa.table({"x": [1]})])
def test_from_schema_refuses_non_schema_inputs(invalid):
  from_schema = _helper("from_schema")

  with pytest.raises(SpecValidationError) as error:
    from_schema(invalid)
  assert _records(error) == [("not_a_dict", "schema")]


def test_from_schema_refuses_unknown_or_incomplete_overrides():
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("count", pa.int16())])

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema, overrides={"missing": {"min": 1}})
  assert _records(error) == [("unknown_key", "missing")]
  with pytest.raises(SpecValidationError) as error:
    from_schema(schema, overrides={"count": {"method": "constant"}})
  assert _records(error) == [("missing_param", "count.value")]


def test_from_schema_refuses_unsupported_and_duplicate_fields_with_a_remedy():
  from_schema = _helper("from_schema")

  with pytest.raises(SpecValidationError) as error:
    from_schema(pa.schema([pa.field("amount", pa.binary())]))
  assert _records(error) == [("missing_method", "amount.method")]
  with pytest.raises(SpecValidationError) as error:
    from_schema(pa.schema([pa.field("code", pa.int8()), pa.field("code", pa.int16())]))
  assert _records(error) == [("duplicate_output", "code")]


@pytest.mark.parametrize(
    "arrow_type, type_name",
    [
        (pa.decimal256(40, 2), "decimal"),
        (pa.decimal128(5, -2), "decimal"),
        (pa.decimal128(38, 19), "decimal"),
        (pa.binary(), "binary"),
        (pa.binary(4), "fixed_size_binary"),
        (pa.time32("s"), "time32"),
        (pa.duration("ms"), "duration"),
        (pa.month_day_nano_interval(), "month_day_nano_interval"),
        (pa.list_(pa.int8()), "list"),
        (pa.dictionary(pa.int8(), pa.string()), "dictionary"),
    ],
)
def test_from_schema_requires_complete_overrides_for_every_unsupported_family(arrow_type, type_name):
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("payload", arrow_type)])
  override = {"payload": {"method": "constant", "value": "literal"}}

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema)
  assert _records(error) == [("missing_method", "payload.method")]

  assert from_schema(schema, overrides=override) == override


TIMESTAMP_RECIPE = {"method": "timestamp", "start": "2000-01-01", "end": "2030-12-31"}


def _decimal(maximum, scale):
  return {"method": "decimal", "min": 0, "max": maximum, "scale": scale}


@pytest.mark.parametrize(
    "arrow_type, recipe, dtype",
    [
        (pa.timestamp("ns", tz="America/Sao_Paulo"), TIMESTAMP_RECIPE, "timestamp[us, tz=UTC][pyarrow]"),
        (pa.timestamp("s"), TIMESTAMP_RECIPE, "timestamp[us, tz=UTC][pyarrow]"),
        (pa.decimal64(12, 2), _decimal(1000, 2), "decimal128(6, 2)[pyarrow]"),
        (pa.decimal128(2, 2), _decimal(0.99, 2), "decimal128(2, 2)[pyarrow]"),
        (pa.decimal32(3, 0), _decimal(999.0, 0), "decimal128(3, 0)[pyarrow]"),
        (pa.decimal128(38, 18), _decimal(0.000999999999999999, 18), "decimal128(18, 18)[pyarrow]"),
    ],
)
def test_from_schema_maps_timestamps_and_decimals_to_native_recipes(arrow_type, recipe, dtype):
  from_schema = _helper("from_schema")

  spec = from_schema(pa.schema([pa.field("payload", arrow_type)]))

  assert spec == {"payload": recipe}
  frame = DataGenerator(spec, seed=31).size(4).get_df()
  assert str(frame["payload"].dtype) == dtype
  assert len(frame) == 4


@pytest.mark.parametrize(
    "arrow_type, type_name",
    [(pa.uuid(), "uuid"), (pa.json_(), "json")],
)
def test_from_schema_refuses_installed_extension_types_unless_completely_overridden(arrow_type, type_name):
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("payload", arrow_type)])
  override = {"payload": {"method": "constant", "value": "literal"}}

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema)
  assert _records(error) == [("missing_method", "payload.method")]

  assert from_schema(schema, overrides=override) == override


def test_from_schema_validates_the_semantics_of_merged_overrides():
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("count", pa.int16())])

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema, overrides={"count": {"min": 101}})
  assert _records(error) == [("out_of_domain", "count.max")]


def test_from_schema_refuses_a_methodless_override_for_an_unsupported_type():
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("payload", pa.binary())])

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema, overrides={"payload": {"value": b"raw"}})
  assert _records(error) == [("missing_method", "payload.method")]


@pytest.mark.parametrize("overrides, expected", [([], [("not_a_dict", "overrides")]), ({"value": []}, [("not_a_dict", "value")])])
def test_from_schema_refuses_malformed_override_shapes(overrides, expected):
  from_schema = _helper("from_schema")
  schema = pa.schema([pa.field("value", pa.int32())])

  with pytest.raises(SpecValidationError) as error:
    from_schema(schema, overrides=overrides)
  assert _records(error) == expected


def test_faker_pool_has_a_seeded_literal_pool_and_returns_an_ordinary_spec():
  faker_pool = _helper("faker_pool")
  expected = {
      "method": "choice",
      "values": [
          "Sr. Miguel Rezende",
          "Brayan Nascimento",
          "Luiz Otávio Pacheco",
          "Thiago Cunha",
          "Caio Lopes",
      ],
  }

  first = faker_pool("name", locale="pt_BR", pool_size=5, seed=7)
  second = faker_pool("name", locale="pt_BR", pool_size=5, seed=7)
  changed = faker_pool("name", locale="pt_BR", pool_size=5, seed=8)

  assert first == expected
  assert second == expected
  assert changed["values"] == [
      "Léo Garcia",
      "Gael Santos",
      "Bryan Carvalho",
      "Thiago Costela",
      "Ana Marques",
  ]
  assert changed != first


def test_faker_pool_does_not_change_python_numpy_or_faker_global_rng_state():
  faker_pool = _helper("faker_pool")
  python_before = random.getstate()
  numpy_before = np.random.get_state()
  faker_before = faker_random.getstate()

  faker_pool("name", locale="pt_BR", pool_size=5, seed=7)

  assert random.getstate() == python_before
  assert _numpy_state_equal(np.random.get_state(), numpy_before)
  assert faker_random.getstate() == faker_before


def test_faker_pool_is_materialized_before_generation(monkeypatch):
  faker_pool = _helper("faker_pool")
  spec = {"person": faker_pool("name", locale="pt_BR", pool_size=5, seed=7)}
  expected_pool = set(spec["person"]["values"])
  real_import = builtins.__import__

  def refuse_faker(name, *args, **kwargs):
    if name == "faker" or name.startswith("faker."):
      raise AssertionError("generation must not call Faker")
    return real_import(name, *args, **kwargs)

  monkeypatch.setattr(builtins, "__import__", refuse_faker)
  values = DataGenerator(spec, seed=17).size(30).get_df()["person"]

  assert set(values) <= expected_pool
  assert len(values) == 30


def test_faker_pool_translates_a_missing_optional_dependency_at_the_import_boundary(monkeypatch):
  faker_pool = _helper("faker_pool")
  real_import = builtins.__import__

  def missing_faker(name, *args, **kwargs):
    if name == "faker" or name.startswith("faker."):
      raise ImportError("simulated missing optional dependency")
    return real_import(name, *args, **kwargs)

  monkeypatch.setattr(builtins, "__import__", missing_faker)
  with pytest.raises(RandEngineError, match=r"(?i)faker.*optional|optional.*faker"):
    faker_pool("name", locale="pt_BR", pool_size=5, seed=7)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"provider": "not_a_provider", "locale": "pt_BR", "pool_size": 5, "seed": 7}, "provider"),
        ({"provider": "name", "locale": "not_A_LOCALE", "pool_size": 5, "seed": 7}, "locale"),
        ({"provider": "name", "locale": "pt_BR", "pool_size": 0, "seed": 7}, "pool_size"),
        ({"provider": "name", "locale": "pt_BR", "pool_size": True, "seed": 7}, "pool_size"),
        ({"provider": "profile", "locale": "pt_BR", "pool_size": 1, "seed": 7}, "scalar"),
    ],
)
def test_faker_pool_refuses_invalid_construction_inputs(kwargs, message):
  faker_pool = _helper("faker_pool")

  with pytest.raises(RandEngineError, match=message):
    faker_pool(**kwargs)


@pytest.mark.parametrize("pool_size", [-1, 1.5, "5"])
def test_faker_pool_refuses_negative_and_non_integer_sizes(pool_size):
  faker_pool = _helper("faker_pool")

  with pytest.raises(RandEngineError, match="pool_size"):
    faker_pool("name", locale="pt_BR", pool_size=pool_size, seed=7)


@pytest.mark.parametrize("argument, value", [
  *(("seed", value) for value in ("abc", -1, 1.5, True, [1], b"x")),
  *(("pool_size", value) for value in (None, 2**63)),
  *(("provider", value) for value in (None, 5, b"x", "")),
  *(("locale", value) for value in (5, b"x", "", [], ["en_US", 5])),
])
def test_faker_pool_refuses_each_wrong_argument_by_name_with_a_fix(argument, value):
  kwargs = {"provider": "city", "locale": "en_US", "pool_size": 2, "seed": 1, argument: value}

  with pytest.raises(RandEngineError, match=argument) as error:
    _helper("faker_pool")(**kwargs)

  assert error.value.fix


@pytest.mark.parametrize("kwargs", [
  {"provider": "not_a_provider"}, {"locale": "not_A_LOCALE"}, {"provider": "seed_locale"}, {"provider": "profile"},
])
def test_faker_pool_names_a_fix_when_faker_cannot_build_the_pool(kwargs):
  with pytest.raises(RandEngineError) as error:
    _helper("faker_pool")(**{"provider": "city", "pool_size": 2, "seed": 1, **kwargs})

  assert error.value.fix


def test_faker_pool_takes_a_numpy_seed_and_several_locales():
  faker_pool = _helper("faker_pool")

  assert faker_pool("city", pool_size=3, seed=np.int64(7)) == faker_pool("city", pool_size=3, seed=7)
  assert len(faker_pool("city", locale=["en_US", "pt_BR"], pool_size=3, seed=7)["values"]) == 3
  assert len(faker_pool("city", locale=None, pool_size=3, seed=None)["values"]) == 3
