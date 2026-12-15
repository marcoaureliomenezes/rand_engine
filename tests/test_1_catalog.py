"""Contract of the method catalog: one entry per method, parameters read against the `gen_*` signatures."""
import copy
import inspect
from collections.abc import Mapping

import numpy as np
import pyarrow as pa
import pytest

from rand_engine.core._np_core import float_decimals_supported, width_beyond_double
from rand_engine.core._py_core import METHODS
from rand_engine.validators import catalog
from rand_engine.validators.catalog import COLUMN_KEYS, FLOAT_DECIMALS, METHOD_CATALOG, call_args, is_declared_scalar
from rand_engine.validators.spec_validator import check

SKIP = {"cls", "size", "rng"}

NAMES = {
    "integer", "float", "normal", "boolean", "digit_string", "epoch_seconds", "exponential", "lognormal",
    "poisson", "zipf", "constant", "uuid4", "choice", "weighted_choice", "date_text", "choice_map",
    "weighted_choice_map", "choice_levels", "compose", "pk", "fk", "date", "timestamp", "decimal",
}

GEN = {
    "integer": "gen_ints", "float": "gen_floats", "normal": "gen_floats_normal", "boolean": "gen_booleans",
    "digit_string": "gen_ints_zfilled", "epoch_seconds": "gen_unix_timestamps", "exponential": "gen_exponential",
    "lognormal": "gen_lognormal", "poisson": "gen_poisson", "zipf": "gen_zipf", "constant": "gen_constant",
    "uuid4": "gen_uuid4", "choice": "gen_distincts", "weighted_choice": "gen_distincts_prop",
    "date_text": "gen_dates", "choice_map": "gen_distincts_map", "weighted_choice_map": "gen_distincts_map_prop",
    "choice_levels": "gen_distincts_multi_map", "compose": "gen_complex_distincts", "pk": "gen_pk", "fk": "gen_fk",
    "date": "gen_date", "timestamp": "gen_timestamp", "decimal": "gen_decimal",
}

# the only parameters whose gen_* argument name differs from the flat name
RENAMED_ARGS = {
    ("boolean", "true_rate"): "true_prob", ("poisson", "mean"): "lam", ("zipf", "exponent"): "a",
    ("compose", "slot"): "replacement", ("compose", "parts"): "templates", ("choice", "values"): "distincts",
    ("weighted_choice", "weights"): "distincts", ("choice_map", "map"): "distincts",
    ("weighted_choice_map", "map"): "distincts", ("choice_levels", "map"): "distincts",
    ("fk", "references"): "parent",
}

SPARK_METHODS = {
    "integer", "float", "normal", "boolean", "digit_string", "epoch_seconds", "uuid4", "choice",
    "weighted_choice", "date_text", "pk", "fk", "date", "timestamp", "decimal",
}

# the as-is Spark differences: int_type default and refusal, the width bound, the length bound, the pool probe, the decimal lattice width
# (`checks` maps the Spark check to the NumPy check it replaces, None when it replaces none)
SPARK_OVERLAY = {
    "integer": {"defaults": {"int_type": "int64"}, "refuse": {"int_type": ("uint64",)}, "limits": {"width": 2 ** 53}},
    "digit_string": {"limits": {"length": 15}},
    "choice": {"checks": {"pool": "pool_one_type"}},
    "weighted_choice": {"checks": {"pool": None}},
    "decimal": {"checks": {"decimal_lattice_spark": "decimal_lattice"}},
}


# the correlated methods return one array per output column
COLUMN_COUNTS = {"choice_map": 2, "weighted_choice_map": 2, "choice_levels": 3}


def _entries():
    return sorted(METHOD_CATALOG.items())


def _gen_params(method):
    sig = inspect.signature(method.gen)
    return {n: p for n, p in sig.parameters.items() if n not in SKIP}


def test_catalog_holds_exactly_the_twenty_four_methods():
    assert set(METHOD_CATALOG) == NAMES


def test_catalog_names_equal_the_py_core_map_plus_pk_and_fk():
    assert set(METHOD_CATALOG) == set(METHODS) | {"pk", "fk"}
    assert not set(METHODS) & {"pk", "fk"}


def test_spark_generator_map_names_equal_the_spark_enabled_catalog_subset():
    pytest.importorskip("pyspark")
    from rand_engine import SparkGenerator

    generator = SparkGenerator(None, None, {"a": {"method": "integer", "min": 0, "max": 9}})
    assert set(generator.map_methods()) == {n for n, m in METHOD_CATALOG.items() if "spark" in m.engines}


def test_pk_and_fk_are_the_key_methods():
    assert {n for n, m in METHOD_CATALOG.items() if m.kind == "key"} == {"pk", "fk"}


@pytest.mark.parametrize("name", sorted(NAMES))
def test_entry_binds_its_gen_function(name):
    assert METHOD_CATALOG[name].gen.__name__ == GEN[name]


@pytest.mark.parametrize("name", sorted(NAMES - {"pk", "fk"}))
def test_params_equal_the_gen_signature_through_arg(name):
    method = METHOD_CATALOG[name]
    assert sorted(p.arg for p in method.params) == sorted(_gen_params(method))


def test_pk_and_fk_params_are_the_user_facing_subset_of_their_gen_signature():
    pk, fk = METHOD_CATALOG["pk"], METHOD_CATALOG["fk"]
    assert sorted(p.name for p in pk.params) == ["domain", "format", "key", "start", "step", "style"]
    assert sorted(p.name for p in fk.params) == ["born_before", "references", "skew"]
    assert {p.arg for p in fk.params} <= set(_gen_params(fk))


def test_arg_differs_from_name_only_for_the_renamed_parameters():
    seen = {(n, p.name): p.arg for n, m in _entries() for p in m.params if p.arg != p.name}
    assert seen == RENAMED_ARGS


def test_no_parameter_is_a_column_key():
    assert set(COLUMN_KEYS) == {"method", "cols", "apply", "null_rate", "anomaly_rate", "anomaly_values"}
    assert [(n, p.name) for n, m in _entries() for p in m.params if p.name in COLUMN_KEYS or p.name == "kwargs"] == []


@pytest.mark.parametrize("name", sorted(NAMES - {"pk", "fk"}))
def test_defaults_equal_the_gen_signature(name):
    method, sig = METHOD_CATALOG[name], _gen_params(METHOD_CATALOG[name])
    for p in method.params:
        default = sig[p.arg].default
        if default is inspect.Parameter.empty:
            assert p.required, (name, p.name)
        elif not p.required:
            assert p.default == default, (name, p.name)


def test_optional_parameters_of_the_ordinary_methods_have_their_signature_default_literally():
    defaults = {(n, p.name): p.default for n, m in _entries() for p in m.params if not p.required and n not in ("pk", "fk")}
    assert defaults == {
        ("integer", "int_type"): "int32", ("float", "decimals"): 2, ("normal", "decimals"): 2,
        ("boolean", "true_rate"): 0.5, ("epoch_seconds", "date_format"): "%Y-%m-%d",
        ("date_text", "date_format"): "%Y-%m-%d", ("exponential", "scale"): 1.0, ("exponential", "decimals"): 2,
        ("lognormal", "mean"): 0.0, ("lognormal", "std"): 1.0, ("lognormal", "decimals"): 2,
        ("poisson", "mean"): 1.0, ("zipf", "exponent"): 2.0, ("compose", "pattern"): "x.x.x-x", ("compose", "slot"): "x",
        ("date", "date_format"): "%Y-%m-%d", ("timestamp", "date_format"): "%Y-%m-%d", ("decimal", "scale"): 2,
    }


def test_date_timestamp_and_decimal_hold_exactly_their_parameters_and_run_on_numpy_and_spark():
    shape = lambda name: {p.name: (p.type, p.required) for p in METHOD_CATALOG[name].params}
    dates = {"start": (str, True), "end": (str, True), "date_format": (str, False)}
    assert shape("date") == shape("timestamp") == dates
    assert shape("decimal") == {"min": ((int, float), True), "max": ((int, float), True), "scale": (int, False)}
    for name in ("date", "timestamp", "decimal"):
        assert METHOD_CATALOG[name].engines == ("numpy", "spark")
        assert METHOD_CATALOG[name].refuses == ("anomaly_rate", "anomaly_values")
    assert METHOD_CATALOG["date"].checks == METHOD_CATALOG["timestamp"].checks == ("date_bounds",)


def test_out_of_date_timestamp_and_decimal_is_their_arrow_type():
    out = lambda column: METHOD_CATALOG[column["method"]].out(column)
    assert out({"method": "date", "start": "2020-01-01", "end": "2021-01-01"}) == (pa.date32(),)
    assert out({"method": "timestamp", "start": "2020-01-01", "end": "2021-01-01"}) == (pa.timestamp("us", tz="UTC"),)
    assert out({"method": "decimal", "min": 0, "max": 1000}) == (pa.decimal128(6, 2),)
    assert out({"method": "decimal", "min": -0.05, "max": 0.09}) == (pa.decimal128(2, 2),)
    assert out({"method": "decimal", "min": 0, "max": 10**15}) == (pa.decimal128(18, 2),)
    assert out({"method": "decimal", "min": 0, "max": 0.5, "scale": 18}) == (pa.decimal128(18, 18),)


def test_spark_overlay_holds_only_the_listed_differences():
    assert {n: dict(m.spark) for n, m in _entries() if m.spark} == SPARK_OVERLAY


def test_float_decimals_bound_sits_where_the_core_decider_does():
    assert float_decimals_supported(FLOAT_DECIMALS) and float_decimals_supported(-FLOAT_DECIMALS)
    assert not float_decimals_supported(FLOAT_DECIMALS + 1) and not float_decimals_supported(-FLOAT_DECIMALS - 1)
    bounds = {(n, p.name): (p.min, p.max) for n, m in _entries() for p in m.params if p.name == "decimals"}
    assert bounds == {
        ("float", "decimals"): (-308, 308), ("normal", "decimals"): (-308, 308),
        ("exponential", "decimals"): (0, 308), ("lognormal", "decimals"): (0, 308),
    }


def test_spark_width_limit_is_the_last_width_the_core_decider_accepts():
    limit = METHOD_CATALOG["integer"].spark["limits"]["width"]
    assert not width_beyond_double(limit)
    assert width_beyond_double(limit + 1)


def test_spark_length_limit_is_the_longest_digit_string_the_core_decider_accepts():
    limit = METHOD_CATALOG["digit_string"].spark["limits"]["length"]
    assert not width_beyond_double(10 ** limit)
    assert width_beyond_double(10 ** (limit + 1))


def test_pk_style_is_an_enum():
    (style,) = [p for p in METHOD_CATALOG["pk"].params if p.name == "style"]
    assert style.enum == ("sequence", "permuted")


def test_column_keys_beyond_method_and_apply_are_parameters_with_their_bounds():
    assert {p.name: (p.type, p.required, p.min, p.max) for p in catalog.COLUMN_PARAMS} == {
        "cols": (list, False, None, None), "null_rate": ((int, float), False, 0, 1),
        "anomaly_rate": ((int, float), False, 0, 1), "anomaly_values": (list, False, None, None),
    }
    assert set(COLUMN_KEYS) == {"method", "apply"} | {p.name for p in catalog.COLUMN_PARAMS}


def test_born_before_is_a_mapping_whose_four_fields_are_nested_parameters():
    (born,) = [p for p in METHOD_CATALOG["fk"].params if p.name == "born_before"]
    assert born.type is Mapping
    assert {p.name: (p.type, p.required, p.gt) for p in born.fields} == {
        "parent_start": ((int, float), True, None), "parent_rate": ((int, float), True, 0),
        "child_start": ((int, float), True, None), "child_rate": ((int, float), True, 0),
    }


def test_engines_name_spark_exactly_for_the_spark_methods():
    spark = {n for n, m in _entries() if "spark" in m.engines}
    assert spark == SPARK_METHODS
    assert all("numpy" in m.engines for m in METHOD_CATALOG.values())
    assert all(m.engines == ("numpy",) for n, m in _entries() if n not in SPARK_METHODS)


def _resolved(column):
    """The column as the dataset compiler hands it on: each `references` text replaced by its parent and rows."""
    if "references" not in column:
        return column
    parent, rows = catalog.EXAMPLE_PARENTS[column["references"]]
    return {**column, "references": {"parent": parent, "rows": rows}}


def test_the_fk_example_names_the_one_parent_of_the_example_context():
    assert METHOD_CATALOG["fk"].example == {"method": "fk", "references": "customers.id"}
    assert catalog.EXAMPLE_PARENTS == {"customers.id": ({"method": "pk"}, 10)}
    assert METHOD_CATALOG["fk"].out(_resolved(METHOD_CATALOG["fk"].example)) == (pa.int64(),)


def test_fk_references_is_required_text_bound_to_the_gen_parent_and_the_other_parameters_are_optional():
    params = {p.name: p for p in METHOD_CATALOG["fk"].params}
    assert (params["references"].type, params["references"].required, params["references"].arg) == (str, True, "parent")
    assert (params["skew"].required, params["born_before"].required) == (False, False)
    assert "parent_size" not in params and not params["references"].nested


@pytest.mark.parametrize("name", sorted(NAMES))
def test_every_entry_declares_out_as_arrow_types(name):
    method = METHOD_CATALOG[name]
    types = method.out(_resolved(method.example))
    assert isinstance(types, tuple) and types and all(isinstance(t, pa.DataType) for t in types)


def test_out_follows_the_flat_column():
    out = lambda column: METHOD_CATALOG[column["method"]].out(column)
    assert out({"method": "integer", "min": 0, "max": 9}) == (pa.int32(),)
    assert out({"method": "integer", "min": 0, "max": 9, "int_type": "int8"}) == (pa.int8(),)
    assert out({"method": "digit_string", "length": 4}) == (pa.string(),)
    assert out({"method": "float", "min": 0, "max": 1}) == (pa.float64(),)
    assert out({"method": "boolean"}) == (pa.bool_(),)
    assert out({"method": "constant", "value": "x"}) == (pa.string(),)
    assert out({"method": "epoch_seconds", "start": "2020-01-01", "end": "2021-01-01"}) == (pa.int64(),)
    assert out({"method": "choice", "values": [1, 2]}) == (pa.int64(),)
    assert out({"method": "choice_map", "map": {"a": [1, 2]}}) == (pa.string(), pa.int64())
    assert out({"method": "pk"}) == (pa.int64(),)
    assert out({"method": "pk", "format": "{:05d}"}) == (pa.string(),)
    assert out({"method": "fk", "references": {"parent": {"method": "pk"}, "rows": 3}}) == (pa.int64(),)
    assert out({"method": "fk", "references": {"parent": {"method": "pk", "format": "{}"}, "rows": 3}}) == (pa.string(),)


def _structurally_valid(column):
    method = METHOD_CATALOG[column["method"]]
    params = {p.name: p for p in method.params}
    keys = set(column) - set(COLUMN_KEYS)
    assert keys <= set(params), (column["method"], keys - set(params))
    for p in method.params:
        assert p.name in column or not p.required, (column["method"], p.name)
        if p.name in column and p.name not in ("parent", "parts"):
            assert isinstance(column[p.name], p.type), (column["method"], p.name)


@pytest.mark.parametrize("name, engine", [(n, e) for n, m in sorted(METHOD_CATALOG.items()) for e in m.engines])
def test_every_flat_example_validates(name, engine):
    if engine == "spark":
        pytest.importorskip("pyspark")
    example = METHOD_CATALOG[name].example
    assert example["method"] == name
    _structurally_valid(example)
    if name == "compose":
        for part in example["parts"]:
            _structurally_valid(part)
    assert check({"c": example}, engine, catalog.EXAMPLE_PARENTS) == []


@pytest.mark.parametrize("name", sorted(NAMES - {"pk", "fk", "compose"}))
def test_every_example_generates_through_call_args(name):
    method = METHOD_CATALOG[name]
    values = method.gen(5, rng=np.random.default_rng(0), **call_args(method.example))
    columns = values if name in COLUMN_COUNTS else [values]
    assert len(columns) == COLUMN_COUNTS.get(name, 1) and all(len(c) == 5 for c in columns)


def test_call_args_maps_names_and_drops_the_method_key():
    assert call_args({"method": "boolean", "true_rate": 0.3}) == {"true_prob": 0.3}
    assert call_args({"method": "poisson", "mean": 4}) == {"lam": 4}
    assert call_args({"method": "choice", "values": ["a", "b"]}) == {"distincts": ["a", "b"]}
    assert call_args({"method": "integer", "min": 1, "max": 9}) == {"min": 1, "max": 9}


FK = {
    "method": "fk", "references": {"parent": {"method": "pk", "start": 1, "format": "P{}"}, "rows": 100}, "skew": 0.5,
}
FK_NESTED = {
    "parent": {"method": "pk", "kwargs": {"start": 1, "format": "P{}"}}, "parent_size": 100, "skew": 0.5,
}

COMPOSE = {
    "method": "compose", "pattern": "x-x-x", "slot": "x",
    "parts": [
        {"method": "boolean", "true_rate": 0.3},
        {"method": "integer", "min": 1, "max": 9},
        {
            "method": "compose", "pattern": "y.y", "slot": "y",
            "parts": [{"method": "poisson", "mean": 3}, {"method": "zipf", "exponent": 2.0}],
        },
    ],
}
COMPOSE_NESTED = {
    "pattern": "x-x-x", "replacement": "x",
    "templates": [
        {"method": "boolean", "kwargs": {"true_prob": 0.3}},
        {"method": "integer", "kwargs": {"min": 1, "max": 9}},
        {
            "method": "compose",
            "kwargs": {
                "pattern": "y.y", "replacement": "y",
                "templates": [
                    {"method": "poisson", "kwargs": {"lam": 3}},
                    {"method": "zipf", "kwargs": {"a": 2.0}},
                ],
            },
        },
    ],
}


def test_call_args_splats_a_resolved_fk_reference_into_the_parent_and_parent_size_the_key_core_reads():
    assert call_args(FK) == FK_NESTED


def test_call_args_nests_compose_parts_recursively_with_the_arg_map_applied_to_each():
    assert call_args(COMPOSE) == COMPOSE_NESTED


@pytest.mark.parametrize("column", [FK, COMPOSE])
def test_call_args_leaves_the_caller_spec_unchanged(column):
    before = copy.deepcopy(column)
    call_args(column)
    assert column == before


@pytest.mark.parametrize("value, declared", [
    (1, True), (1.5, True), (True, True), ("a", True), (b"a", True), (None, True),
    (lambda: 1, False), ([1], False), ({"a": 1}, False), (object(), False),
])
def test_is_declared_scalar(value, declared):
    assert is_declared_scalar(value) is declared
