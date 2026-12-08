"""The method catalog: one entry per method, parameters read against the `gen_*` signatures."""
import inspect
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable

import pandas as pd
import pyarrow as pa

from rand_engine.core._keys import Keys
from rand_engine.core._np_core import POISSON_LAM_MAX, NPCore
from rand_engine.core._py_core import PyCore

COLUMN_KEYS = ("method", "cols", "apply", "null_rate", "anomaly_rate", "anomaly_values")
NUMBER = (int, float)
BOTH, NUMPY = ("numpy", "spark"), ("numpy",)
FLOAT_DECIMALS = 308  # float_decimals_supported: abs(decimals) <= 308


@dataclass(frozen=True)
class Param:
    """A flat parameter. `arg` is the gen_* argument name; `min`/`max` are inclusive, `gt` exclusive, `enum` the allowed values.

    `fields` are the parameters of a mapping-valued parameter, judged like the parameters of a column;
    `exact` marks a number kept as an integer, so one beyond float64 is allowed.
    """
    name: str
    type: type | tuple[type, ...]
    required: bool
    default: Any = None
    arg: str = ""
    min: float | None = None
    max: float | None = None
    gt: float | None = None
    enum: tuple | None = None
    fields: tuple["Param", ...] = ()
    exact: bool = False


@dataclass(frozen=True)
class Method:
    """`relations` are (a, op, b) between two parameters; `checks` name the rules data cannot say, decided by the engine.

    `kind` is "ordinary", "correlated" (takes no null_rate or anomaly_rate) or "key" (a pk or fk: the same; a pk takes no apply);
    `spark` holds `defaults`, `refuse`, `limits` and `checks`, each Spark check mapped to the NumPy check it replaces, or None;
    `cols_required` makes `cols` mandatory, and the names a column may carry number `len(out(column))`;
    `summary` is the one-line description the docs tables and the grammar card print.
    """
    gen: Callable
    params: tuple[Param, ...]
    out: Callable[[dict], tuple[pa.DataType, ...]]
    example: dict
    engines: tuple[str, ...]
    spark: dict = field(default_factory=dict)
    relations: tuple[tuple[str, str, str], ...] = ()
    checks: tuple[str, ...] = ()
    kind: str = "ordinary"
    cols_required: bool = False
    summary: str = ""


# the modifier keys with their types and bounds; `method` and `apply` are judged by the engine
COLUMN_PARAMS = (
    Param("cols", list, False), Param("null_rate", NUMBER, False, min=0, max=1),
    Param("anomaly_rate", NUMBER, False, min=0, max=1), Param("anomaly_values", list, False),
)
BORN_BEFORE = (
    Param("parent_start", NUMBER, True, exact=True), Param("parent_rate", NUMBER, True, gt=0, exact=True),
    Param("child_start", NUMBER, True, exact=True), Param("child_rate", NUMBER, True, gt=0, exact=True),
)


def _p(gen, name, type, arg=None, **domain):
    """A Param whose required flag and default are read from `gen`'s signature, never typed."""
    arg = arg or name
    default = inspect.signature(gen).parameters[arg].default
    required = default is inspect.Parameter.empty
    return Param(name, type, required, None if required else default, arg, **domain)


def _fixed(*types):
    return lambda column: types


def _integer_out(column):
    return (pa.type_for_alias(column.get("int_type") or _p(NPCore.gen_ints, "int_type", str).default),)


def _pool_out(column):
    return (pa.array(column["values"], from_pandas=True).type,)


def _weights_out(column):
    return (pa.array(list(column["weights"]), from_pandas=True).type,)


def _constant_out(column):
    return (pa.string() if isinstance(column["value"], str) else pa.Array.from_pandas(pd.Series([column["value"]])).type,)


def _map_out(column):
    pools = column["map"]
    return pa.array(list(pools), from_pandas=True).type, pa.array([v for pool in pools.values() for v in pool], from_pandas=True).type


def _weighted_map_out(column):
    pools = column["map"]
    return pa.array(list(pools), from_pandas=True).type, pa.array([v[0] for pool in pools.values() for v in pool], from_pandas=True).type


def _levels_out(column):
    pools = list(column["map"].values())
    levels = [[v for pool in pools for v in pool[i]] for i in range(len(next(iter(pools), ())))]
    return (pa.array(list(column["map"]), from_pandas=True).type, *(pa.array(level, from_pandas=True).type for level in levels))


def _key_out(column):
    return (pa.string() if column.get("format") is not None else pa.int64(),)


SUMMARIES = {
    "integer": "ints in range",
    "digit_string": "zero-padded digit string",
    "float": "uniform floats",
    "normal": "normal floats",
    "boolean": "bools",
    "choice": "uniform pick from a list",
    "weighted_choice": "weighted pick from a dict",
    "epoch_seconds": "epoch seconds",
    "date_text": "date strings",
    "uuid4": "uuid strings",
    "exponential": "skewed positive floats",
    "lognormal": "heavy-tailed floats",
    "poisson": "counts",
    "zipf": "rank-skewed ints",
    "constant": "the same scalar in every row",
    "choice_map": "correlated key/value columns",
    "weighted_choice_map": "weighted correlated pair",
    "choice_levels": "correlated columns, one per level",
    "compose": "strings built from parts",
    "pk": "unique keys",
    "fk": "references to parent keys",
}


def _m(name, gen, params, out, example, engines, **rest):
    return name, Method(gen, tuple(params), out, {"method": name, **example}, engines, summary=SUMMARIES[name], **rest)


_INT_TYPES = ("int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64")
_gi, _gf, _gn = NPCore.gen_ints, NPCore.gen_floats, NPCore.gen_floats_normal
_ge, _gl, _gt = NPCore.gen_exponential, NPCore.gen_lognormal, NPCore.gen_unix_timestamps
_gp, _gz, _gc, _gd, _gw, _gdt = (NPCore.gen_poisson, NPCore.gen_zipf, NPCore.gen_constant, NPCore.gen_distincts,
                                  NPCore.gen_distincts_prop, NPCore.gen_dates)
_gm, _gmw, _gml, _gx = PyCore.gen_distincts_map, PyCore.gen_distincts_map_prop, PyCore.gen_distincts_multi_map, PyCore.gen_complex_distincts
_gk, _gfk, _kp = Keys.gen_pk, Keys.gen_fk, Keys._pk_at  # `_pk_at` carries the pk parameters `gen_pk` takes as **kwargs
MAP_CORRELATED = {"kind": "correlated", "cols_required": True}

METHOD_CATALOG: dict[str, Method] = dict([
    _m("integer", _gi, [_p(_gi, "min", int), _p(_gi, "max", int), _p(_gi, "int_type", str, enum=_INT_TYPES)],
       _integer_out, {"min": 18, "max": 65}, BOTH, relations=(("min", "<=", "max"),), checks=("int_type_range",),
       spark={"defaults": {"int_type": "int64"}, "refuse": {"int_type": ("uint64",)}, "limits": {"width": 2 ** 53}}),
    _m("float", _gf, [_p(_gf, "min", NUMBER), _p(_gf, "max", NUMBER),
                      _p(_gf, "decimals", int, min=-FLOAT_DECIMALS, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {"min": 0, "max": 1000}, BOTH, relations=(("min", "<=", "max"),), checks=("float_lattice",)),
    _m("normal", _gn, [_p(_gn, "mean", NUMBER), _p(_gn, "std", NUMBER, min=0),
                       _p(_gn, "decimals", int, min=-FLOAT_DECIMALS, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {"mean": 170, "std": 10}, BOTH),
    _m("boolean", NPCore.gen_booleans, [_p(NPCore.gen_booleans, "true_rate", NUMBER, "true_prob", min=0, max=1)],
       _fixed(pa.bool_()), {"true_rate": 0.7}, BOTH),
    _m("digit_string", NPCore.gen_ints_zfilled, [_p(NPCore.gen_ints_zfilled, "length", int, min=1, max=18)],
       _fixed(pa.string()), {"length": 8}, BOTH, spark={"limits": {"length": 15}}),
    _m("epoch_seconds", _gt, [_p(_gt, "start", str), _p(_gt, "end", str), _p(_gt, "date_format", str)],
       _fixed(pa.int64()), {"start": "1970-01-01", "end": "2023-01-01"}, BOTH, checks=("date_bounds",)),
    _m("exponential", _ge, [_p(_ge, "scale", NUMBER, gt=0), _p(_ge, "decimals", int, min=0, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {}, NUMPY),
    _m("lognormal", _gl, [_p(_gl, "mean", NUMBER), _p(_gl, "std", NUMBER, min=0),
                          _p(_gl, "decimals", int, min=0, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {}, NUMPY),
    _m("poisson", _gp, [_p(_gp, "mean", NUMBER, "lam", min=0, max=POISSON_LAM_MAX)], _fixed(pa.int64()), {}, NUMPY),
    _m("zipf", _gz, [_p(_gz, "exponent", NUMBER, "a", gt=1)], _fixed(pa.int64()), {}, NUMPY),
    _m("constant", _gc, [_p(_gc, "value", object)], _constant_out, {"value": None}, NUMPY),
    _m("uuid4", NPCore.gen_uuid4, [], _fixed(pa.string()), {}, BOTH),
    _m("choice", _gd, [_p(_gd, "values", list, "distincts")], _pool_out, {"values": ["free", "premium"]}, BOTH,
       spark={"checks": {"pool": "pool_one_type"}}, checks=("pool_one_type",)),
    _m("weighted_choice", _gw, [_p(_gw, "weights", dict, "distincts")], _weights_out,
       {"weights": {"mobile": 70, "desktop": 30}}, BOTH, spark={"checks": {"pool": None}}, checks=("weights",)),
    _m("date_text", _gdt, [_p(_gdt, "start", str), _p(_gdt, "end", str), _p(_gdt, "date_format", str)],
       _fixed(pa.string()), {"start": "1970-01-01", "end": "2023-01-01"}, BOTH, checks=("date_directives", "date_bounds")),
    _m("choice_map", _gm, [_p(_gm, "map", dict, "distincts")], _map_out, {"map": {"smartphone": ["android", "ios"]}, "cols": ["device", "os"]},
       NUMPY, checks=("map_pools",), **MAP_CORRELATED),
    _m("weighted_choice_map", _gmw, [_p(_gmw, "map", dict, "distincts")], _weighted_map_out,
       {"map": {"a": [["b", 1], ["c", 2]]}, "cols": ["k", "v"]}, NUMPY, checks=("map_weights",), **MAP_CORRELATED),
    _m("choice_levels", _gml, [_p(_gml, "map", dict, "distincts")], _levels_out,
       {"map": {"a": [["b", "c"], ["d"]]}, "cols": ["k", "l", "m"]}, NUMPY, checks=("map_levels",), **MAP_CORRELATED),
    # `parts` is required although gen_complex_distincts defaults `templates`: a compose without parts draws nothing
    _m("compose", _gx, [_p(_gx, "pattern", str), _p(_gx, "slot", str, "replacement"), Param("parts", list, True, None, "templates")],
       _fixed(pa.string()), {"pattern": "x.x", "slot": "x", "parts": [{"method": "digit_string", "length": 3}, {"method": "choice", "values": ["a", "b"]}]},
       NUMPY, kind="correlated", checks=("compose_rules",)),
    _m("pk", _gk, [_p(_kp, "style", str, enum=("sequence", "permuted")), _p(_kp, "start", int), _p(_kp, "step", int), _p(_kp, "domain", int), _p(_kp, "key", int),
                   _p(_kp, "format", str)], _key_out, {}, BOTH, kind="key", checks=("pk_rules",)),
    _m("fk", _gfk, [_p(_gfk, "parent", dict), _p(_gfk, "parent_size", int, min=1), _p(_gfk, "skew", NUMBER, min=0),
                    _p(_gfk, "born_before", Mapping, fields=BORN_BEFORE)],
       lambda column: _key_out(column["parent"]), {"parent": {"method": "pk"}, "parent_size": 10}, BOTH, kind="key", checks=("fk_rules",)),
])

RENAMED_METHODS = {
    "integers": "integer", "int_zfilled": "digit_string", "floats": "float", "floats_normal": "normal", "booleans": "boolean",
    "distincts": "choice", "distincts_prop": "weighted_choice", "unix_timestamps": "epoch_seconds", "dates": "date_text",
    "distincts_map": "choice_map", "distincts_map_prop": "weighted_choice_map", "distincts_multi_map": "choice_levels",
    "complex_distincts": "compose",
}
# old parameter name -> new, per new method: the `arg` map read backwards, so one place says each rename
RENAMED_PARAMS = {(name, p.arg): p.name for name, m in METHOD_CATALOG.items() for p in m.params if p.arg != p.name}
RENAMED_KEYS = {"transformers": "apply", "args": "the parameters by name", "constraints": "pk and fk columns"}


def _nested(column: dict) -> dict:
    return {"method": column["method"], "kwargs": call_args(column)}


def call_args(column: dict) -> dict:
    """The gen_* keyword arguments of a flat column: names mapped through `arg`, `parent` and `parts` nested as {'method', 'kwargs'}."""
    args = {p.arg: column[p.name] for p in METHOD_CATALOG[column["method"]].params if p.name in column}
    if "parent" in args:
        args["parent"] = _nested(args["parent"])
    if "templates" in args:
        args["templates"] = [_nested(part) for part in args["templates"]]
    return args


def is_declared_scalar(value: Any) -> bool:
    """True for None and the scalar types a spec may declare; callables and containers are not."""
    return not callable(value) and (value is None or isinstance(value, (bool, int, float, str, bytes, date, datetime, Decimal)))
