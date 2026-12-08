"""The method catalog: one entry per method, parameters read against the `gen_*` signatures."""
import inspect
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable

import pyarrow as pa

from rand_engine.core._np_core import POISSON_LAM_MAX, NPCore

COLUMN_KEYS = ("method", "cols", "apply", "null_rate", "anomaly_rate", "anomaly_values")
NUMBER = (int, float)
BOTH, NUMPY = ("numpy", "spark"), ("numpy",)
FLOAT_DECIMALS = 308  # float_decimals_supported: abs(decimals) <= 308


@dataclass(frozen=True)
class Param:
    """A flat parameter. `arg` is the gen_* argument name; `min`/`max` are inclusive, `gt` exclusive, `enum` the allowed values."""
    name: str
    type: type | tuple[type, ...]
    required: bool
    default: Any = None
    arg: str = ""
    min: float | None = None
    max: float | None = None
    gt: float | None = None
    enum: tuple | None = None


@dataclass(frozen=True)
class Method:
    """`relations` are (a, op, b) between two parameters; `checks` name the rules data cannot say, decided by the engine."""
    gen: Callable
    params: tuple[Param, ...]
    out: Callable[[dict], tuple[pa.DataType, ...]]
    example: dict
    engines: tuple[str, ...]
    spark: dict = field(default_factory=dict)
    relations: tuple[tuple[str, str, str], ...] = ()
    checks: tuple[str, ...] = ()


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
    return (pa.array([column["value"]], from_pandas=True).type,)


def _m(name, gen, params, out, example, engines, **rest):
    return name, Method(gen, tuple(params), out, {"method": name, **example}, engines, **rest)


_INT_TYPES = ("int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64")
_gi, _gf, _gn = NPCore.gen_ints, NPCore.gen_floats, NPCore.gen_floats_normal
_ge, _gl, _gt = NPCore.gen_exponential, NPCore.gen_lognormal, NPCore.gen_unix_timestamps
_gp, _gz, _gc, _gd, _gw, _gdt = (NPCore.gen_poisson, NPCore.gen_zipf, NPCore.gen_constant, NPCore.gen_distincts,
                                  NPCore.gen_distincts_prop, NPCore.gen_dates)

METHOD_CATALOG: dict[str, Method] = dict([
    _m("integer", _gi, [_p(_gi, "min", int), _p(_gi, "max", int), _p(_gi, "int_type", str, enum=_INT_TYPES)],
       _integer_out, {"min": 18, "max": 65}, BOTH, relations=(("min", "<=", "max"),), checks=("int_type_range",)),
    _m("float", _gf, [_p(_gf, "min", NUMBER), _p(_gf, "max", NUMBER),
                      _p(_gf, "decimals", int, min=-FLOAT_DECIMALS, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {"min": 0, "max": 1000}, BOTH, relations=(("min", "<=", "max"),), checks=("float_lattice",)),
    _m("normal", _gn, [_p(_gn, "mean", NUMBER), _p(_gn, "std", NUMBER, min=0),
                       _p(_gn, "decimals", int, min=-FLOAT_DECIMALS, max=FLOAT_DECIMALS)],
       _fixed(pa.float64()), {"mean": 170, "std": 10}, BOTH),
    _m("boolean", NPCore.gen_booleans, [_p(NPCore.gen_booleans, "true_rate", NUMBER, "true_prob", min=0, max=1)],
       _fixed(pa.bool_()), {"true_rate": 0.7}, BOTH),
    _m("digit_string", NPCore.gen_ints_zfilled, [_p(NPCore.gen_ints_zfilled, "length", int, min=1, max=18)],
       _fixed(pa.string()), {"length": 8}, BOTH),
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
       spark={"checks": ("pool",)}, checks=("pool_one_type",)),
    _m("weighted_choice", _gw, [_p(_gw, "weights", dict, "distincts")], _weights_out,
       {"weights": {"mobile": 70, "desktop": 30}}, BOTH, spark={"checks": ("pool",)}, checks=("weights",)),
    _m("date_text", _gdt, [_p(_gdt, "start", str), _p(_gdt, "end", str), _p(_gdt, "date_format", str)],
       _fixed(pa.string()), {"start": "1970-01-01", "end": "2023-01-01"}, BOTH, checks=("date_directives", "date_bounds")),
])


def is_declared_scalar(value: Any) -> bool:
    """True for None and the scalar types a spec may declare; callables and containers are not."""
    return not callable(value) and (value is None or isinstance(value, (bool, int, float, str, bytes, date, datetime, Decimal)))
