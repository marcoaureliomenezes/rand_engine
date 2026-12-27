"""The spec engine: `check(spec, engine)` walks a flat spec once and returns one record per defect."""
import math
import operator
import re
import string
import zlib
from collections.abc import Mapping
from dataclasses import replace
from difflib import get_close_matches
from functools import reduce

import numpy as np
from pandas.api.types import is_list_like

from rand_engine.core._np_core import DATE_DIRECTIVES, _parse_date_bound, decimal_type, float_decimals_supported, float_lattice_bounds
from rand_engine.core._spark_core import spark_pool_column
from rand_engine.validators.catalog import (
    BOTH, COLUMN_KEYS, COLUMN_PARAMS, METHOD_CATALOG, NO_MODIFIERS, NUMBER, RENAMED_KEYS, RENAMED_METHODS, RENAMED_PARAMS, is_declared_scalar,
)

CODES = (
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param", "renamed",
    "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required", "cols_count",
    "duplicate_output", "key_rule", "apply_invalid", "cannot_generate", "stream_collision",
)
BOUNDS = (("min", "at least", operator.lt), ("max", "at most", operator.gt), ("gt", "greater than", operator.le))
OPS = {"<=": operator.le, "<": operator.lt}
SPARK_REFUSED = tuple(k for k in COLUMN_KEYS if k != "method")  # every column key the Spark view refuses


def recorder(out, column):
    def add(path, code, message, fix, did_you_mean=None):
        if not any(type(r["column"]) is type(column) and r["column"] == column and r["path"] == path and r["code"] == code for r in out):  # one record per (column, path, code), the first
            out.append({"column": column, "path": path, "code": code, "message": message, "fix": fix, "did_you_mean": did_you_mean})
    return add


def _type_ok(value, expected):
    if expected is object:
        return is_declared_scalar(value)
    return isinstance(value, expected) and not (isinstance(value, bool) and bool not in (expected if isinstance(expected, tuple) else (expected,)))


def _type_name(expected):
    return "scalar" if expected is object else "/".join(t.__name__ for t in (expected if isinstance(expected, tuple) else (expected,)))


def _known(method, top):
    """Names a node may carry: its parameters, the column keys on a column, and `method` unless the node is a mapping-valued parameter."""
    return {*(p.name for p in method.params), *(COLUMN_KEYS if top else () if method.kind == "fields" else ("method",))}


def _label(node, path):
    return str(node.get("method") or path.rsplit(".", 1)[-1] or "dataset")


def _unknown(node, method, path, add, top):
    """Names the method does not take: `kwargs`, an old name, or a stranger with its nearest known name."""
    name_of = _label(node, path)
    known = _known(method, top)
    offered = sorted(known - set(method.refuses))  # a refused key is named by its own rule, never offered
    for name in node:
        if name in known | {"kwargs"}:
            continue
        where = f"{path}.{name}"
        if name in RENAMED_KEYS:
            add(where, "renamed", f"{name} was renamed", f"use {RENAMED_KEYS[name]}")
        elif (name_of, name) in RENAMED_PARAMS:
            add(where, "renamed", f"{name} was renamed", f"use {RENAMED_PARAMS[(name_of, name)]}")
        else:
            near = get_close_matches(str(name), offered, n=1)
            add(where, "unknown_param", f"{name_of} takes no {name}", f"use one of {', '.join(offered)}", near[0] if near else None)


def _flat(node):
    """Return the column spelled flat, renamed in one pass: its method, `kwargs` lifted, parameters, `transformers`, and each nested part."""
    if not isinstance(node, Mapping):
        return node
    name = RENAMED_METHODS.get(str(node.get("method")), node.get("method"))
    inner = node["kwargs"] if isinstance(node.get("kwargs"), Mapping) else {}
    rest = {**({"method": name} if "method" in node else {}), **inner, **{k: v for k, v in node.items() if k not in {"kwargs", "method"}}}
    flat = {{"transformers": "apply"}.get(k, RENAMED_PARAMS.get((str(name), k), k)): v for k, v in rest.items()}
    spec = METHOD_CATALOG.get(str(name))
    for p in spec.params if spec else ():
        if p.nested and p.name in flat:
            flat[p.name] = [_flat(c) for c in flat[p.name]] if isinstance(flat[p.name], list) else _flat(flat[p.name])
    return flat


def _legacy(node, method, path, add, top):
    """One record for `kwargs`: the whole column spelled flat."""
    if "kwargs" not in node:
        return
    flat, lead = _flat(node), ""
    if isinstance(flat.get("references"), Mapping):  # the 0.8 parent pk and its size become a table of a dataset
        flat = {**{k: v for k, v in flat.items() if k != "parent_size"}, "references": "<table>.<column>"}
        lead = "the parent pk becomes a table of a dataset built through DataGenerator.from_dataset; "
    add(f"{path}.kwargs", "legacy_kwargs", "kwargs is no longer accepted", f"{lead}write the column flat: {ascii(flat)}")


def _missing(node, method, path, add, top):
    for p in method.params:
        if p.required and p.name not in node:
            add(f"{path}.{p.name}", "missing_param", f"required by {_label(node, path)}", f"add {p.name}")


def _types(node, method, path, add, top):
    for p in (*method.params, *(COLUMN_PARAMS if top else ())):
        if p.name in node and not _type_ok(node[p.name], p.type):
            kind = _type_name(p.type)
            add(f"{path}.{p.name}", "wrong_type", f"expected {kind}", f"give {p.name} {'an' if kind.startswith('i') else 'a'} {kind}")


def _apply(node, method, path, add, top):
    if top and "apply" in node:
        if not isinstance(node["apply"], list):
            add(f"{path}.apply", "apply_invalid", "expected a list of functions", "write apply as a list of functions")
        for i, fn in enumerate(node["apply"] if isinstance(node["apply"], list) else ()):
            if not callable(fn):
                add(f"{path}.apply[{i}]", "apply_invalid", "not callable", "put a function in apply")


def _bad(add, path, name, why, code="out_of_domain", fix=None):
    add(f"{path}.{name}", code, why, fix or f"change {name}")


def _args(node, method, *names):
    """Return the named parameters as the generator reads them, defaults filled; None when one is missing or mistyped."""
    got = {}
    for p in method.params:
        if p.name in names:
            if p.name in node and not _type_ok(node[p.name], p.type) or p.name not in node and p.required:
                return None
            got[p.name] = node.get(p.name, p.default)
    return got


def _finite(v):
    """True when v is a number whose float exists and is finite."""
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def _outside(p, v):
    return next((f"must be {word} {getattr(p, attr)}" for attr, word, bad in BOUNDS if getattr(p, attr) is not None and bad(v, getattr(p, attr))), None)


def _domain(node, method, path, add, top):
    """Param.min, max, gt, enum and Method.relations; a float that is not finite is refused before any comparison."""
    for p in (*method.params, *(COLUMN_PARAMS if top else ())):
        if p.name not in node or p.type is object or not _type_ok(node[p.name], p.type):
            continue
        v = node[p.name]
        if isinstance(v, NUMBER) and (isinstance(v, float) or p.type is NUMBER and not p.exact) and not _finite(v):
            _bad(add, path, p.name, "must be finite")
        elif why := _outside(p, v):
            _bad(add, path, p.name, why)
        elif p.enum is not None and v not in p.enum:
            _bad(add, path, p.name, f"must be one of {', '.join(map(str, p.enum))}")
    for a, op, b in method.relations:
        x, y = node.get(a), node.get(b)
        if all(isinstance(v, NUMBER) and not isinstance(v, bool) and v == v and abs(v) != math.inf for v in (x, y)) and not OPS[op](x, y):
            _bad(add, path, b, f"must satisfy {a} {op} {b}")


def _modifiers(node, method, path, add, top):
    """Require anomaly_rate beside anomaly_values, and values, each a declared scalar, for a positive rate; the dtype fit is the generator's."""
    rate, values = node.get("anomaly_rate"), node.get("anomaly_values", [])
    if not top or "anomaly_rate" in method.refuses:
        return
    if "anomaly_values" in node and "anomaly_rate" not in node:
        _bad(add, path, "anomaly_rate", "anomaly_values needs anomaly_rate", "missing_param", "add anomaly_rate, from 0 to 1, or remove anomaly_values")
    elif _type_ok(rate, NUMBER) and rate > 0:
        if isinstance(values, list) and not values:
            _bad(add, path, "anomaly_values", f"anomaly_rate {rate} needs values", "missing_param", "add anomaly_values")
        elif isinstance(values, list) and not all(map(is_declared_scalar, values)):
            _bad(add, path, "anomaly_values", "every value must be a declared scalar")


def _int_type_range(node, method, path, add):
    a = _args(node, method, "min", "max", "int_type")
    m = a and re.fullmatch(r"(u?)int(\d+)", a["int_type"])
    if m:
        bits = int(m[2])
        low, high = (0, 2 ** bits - 1) if m[1] else (-2 ** (bits - 1), 2 ** (bits - 1) - 1)
        for name, ok in (("min", a["min"] >= low), ("max", a["max"] <= high)):
            if not ok:
                _bad(add, path, name, f"must stay within the {a['int_type']} range [{low}, {high}]",
                     fix=f"set int_type to a wider type or change {name}" if bits < 64 else None)


def _float_lattice(node, method, path, add):
    a = _args(node, method, "min", "max", "decimals")
    if a is None or not float_decimals_supported(a["decimals"]) or not all(_finite(a[n]) for n in ("min", "max")):
        return  # another rule's record
    try:
        float_lattice_bounds(a["min"], a["max"], a["decimals"])
    except ValueError as error:
        _bad(add, path, "max", str(error))


def _decimal_lattice(node, method, path, add, spark=False):
    a = _args(node, method, "min", "max", "scale")
    domain = next(p for p in method.params if p.name == "scale")
    if a is None or not domain.min <= a["scale"] <= domain.max or not all(_finite(a[n]) for n in ("min", "max")):
        return  # another rule's record
    try:
        decimal_type(a["min"], a["max"], a["scale"])
        low, high, wide = float_lattice_bounds(a["min"], a["max"], a["scale"])
        if spark and wide:
            raise ValueError(f"the lattice of min ({a['min']}) and max ({a['max']}) at scale={a['scale']} holds {high - low + 1} values, above 2**53")
    except ValueError as error:
        _bad(add, path, "max", str(error))


def _decimal_lattice_spark(node, method, path, add):
    _decimal_lattice(node, method, path, add, spark=True)


def _date_bounds(node, method, path, add):
    a = _args(node, method, "start", "end", "date_format")
    if a is None:
        return
    bounds = []
    for name in ("start", "end"):
        try:
            d = _parse_date_bound(a[name], a["date_format"])
        except ValueError:
            _bad(add, path, name, f"{a[name]!r} does not parse under date_format {a['date_format']!r}",
                 fix=f"write {name} in that format or set date_format" if "%" in a["date_format"]
                 else "set date_format to the format of your dates, such as '%d/%m/%Y'")
        else:
            if d.tzinfo:
                _bad(add, path, name, f"{a[name]!r} must not carry a timezone")
            else:
                bounds.append(d)
    if len(bounds) == 2 and bounds[0] >= bounds[1]:
        _bad(add, path, "end", f"must be after start {a['start']!r}")


def _date_directives(node, method, path, add):
    a = _args(node, method, "date_format")
    unsupported = a and set(re.findall(r"%.?", a["date_format"])) - set(DATE_DIRECTIVES)
    if unsupported:
        _bad(add, path, "date_format", f"holds unsupported directives {sorted(unsupported)}", fix=f"use {' '.join(DATE_DIRECTIVES)}")


def _mixed(values):
    types = {type(v) for v in values}
    return ", ".join(sorted(t.__name__ for t in types)) if len(types) > 1 else ""


def _is_weight(w):
    return isinstance(w, (int, float)) and not isinstance(w, bool)


def _weight_problem(weights):
    if not all(map(_is_weight, weights)):
        return "wrong_type", "every weight must be an int or a float" + ", not a bool" * any(isinstance(w, bool) for w in weights)
    if not all(map(_finite, weights)):
        return "out_of_domain", "every weight must be finite as a float"
    if any(w < 0 for w in weights):
        return "out_of_domain", "weights must not be negative"
    if not any(weights):
        return "out_of_domain", "weights must not all be zero"
    if not math.isfinite(sum(float(w) for w in weights)):
        return "out_of_domain", "weights must sum to a finite float"


def _nested_problem(values, where):
    """Return (code, why, fix) when a value of the pool is itself a list or tuple, else None."""
    if any(isinstance(v, (list, tuple)) for v in values):
        return "out_of_domain", "holds a list or tuple as a value", f"use single values, not lists or tuples, {where}"


def _one_type_fix(values, method):
    """The change that leaves the pool holding one type, None pointed at null_rate where `method` takes it; None for an empty pool."""
    types = {type(v) for v in values}
    if types == {int, float}:
        return "write every value as a float"
    if not types:
        return None
    if type(None) not in types:
        return "write every value as one type"
    return "write every value as one type, " + ("without None" if "null_rate" in method.refuses else "and get missing values from null_rate, not None")


def _pool_one_type(node, method, path, add):
    values = node.get("values")
    if not isinstance(values, list):
        return
    if problem := _nested_problem(values, "in values"):
        _bad(add, path, "values", problem[1], problem[0], problem[2])
    elif why := "must not be empty" if not values else _mixed(values) and f"must hold one type, found {_mixed(values)}":
        _bad(add, path, "values", why, fix=_one_type_fix(values, method))


def _weights(node, method, path, add):
    w = node.get("weights")
    if isinstance(w, dict) and (problem := ("out_of_domain", "must not be empty") if not w else
                                _weight_problem(list(w.values())) or _nested_problem([k for k, x in w.items() if x > 0], "as the keys of weights")):
        code, why, *fix = problem
        _bad(add, path, "weights", why, code, *fix)


def _map_rule(node, path, add, pool_problem, keys_one_type=False):
    pools = node.get("map")
    if not isinstance(pools, dict):
        return {}
    problems = [("out_of_domain", "must not be empty")] * (not pools) + [p for pool in pools.values() if (p := pool_problem(pool))]
    if keys_one_type and _mixed(pools):
        problems.append(("out_of_domain", f"categories must hold one type, found {_mixed(pools)}"))
    for code, why in dict.fromkeys(problems):
        _bad(add, path, "map", why, code)
    return pools


def _list_pool(pool):
    return ("wrong_type", "every pool must be a list") if not isinstance(pool, list) else ("out_of_domain", "every pool must not be empty") if not pool else None


def _map_pools(node, method, path, add):
    _map_rule(node, path, add, _list_pool, keys_one_type=True)


def _is_pair(item):
    return isinstance(item, (list, tuple)) and len(item) == 2


def _weighted_pool(pool):
    if _list_pool(pool) or not all(map(_is_pair, pool)):
        return _list_pool(pool) or ("wrong_type", "every pool item must be a [value, weight] pair")
    return _weight_problem([i[1] for i in pool])


def _map_weights(node, method, path, add):
    pools = _map_rule(node, path, add, _weighted_pool).values()
    weights = [i[1] for p in pools if isinstance(p, list) for i in p if _is_pair(i)]
    if problem := _weight_problem([*weights, 1]):  # across pools: the added 1 leaves "all zero" to the pool that is
        _bad(add, path, "map", problem[1], problem[0])


def _levels(pool):
    if _list_pool(pool):
        return _list_pool(pool)
    if not all(isinstance(level, list) for level in pool):
        return "wrong_type", "every level must be a list"
    if not all(pool):
        return "out_of_domain", "every level must not be empty"


def _map_levels(node, method, path, add):
    _map_rule(node, path, add, _levels)
    pools = node.get("map")
    if isinstance(pools, dict) and len({len(p) for p in pools.values() if isinstance(p, list)}) > 1:
        _bad(add, path, "map", "every category needs the same number of levels")


def _compose_rules(node, method, path, add):
    a = _args(node, method, "pattern", "slot", "parts")
    if a is None:
        return
    if len(a["slot"]) != 1:
        _bad(add, path, "slot", "must be one character")
    elif (slots := a["pattern"].count(a["slot"])) != len(a["parts"]):
        if "pattern" in node:
            _bad(add, path, "parts", f"pattern holds {slots} slots for {len(a['parts'])} parts")
        else:
            _bad(add, path, "parts", f"the default pattern {a['pattern']!r} holds {slots} slots for {len(a['parts'])} parts",
                 fix=f"add pattern, with one {a['slot']!r} for each part")
    for i, part in enumerate(a["parts"]):
        where = f"{path}.parts[{i}]"
        if not isinstance(part, dict):
            add(where, "wrong_type", "expected a dict", "write the part as {method: ...}")
        elif sub := _method(part, where, add):
            if sub.kind != "ordinary" or "numpy" not in sub.engines:
                add(f"{where}.method", "unknown_method", f"{part['method']} cannot be a part", "use an ordinary NumPy method")
            else:
                walk(part, where, add, top=False, method=replace(sub, refuses=NO_MODIFIERS))


def _isint(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _one_int_field(template):
    """Return whether the template has exactly one replacement field that formats an int."""
    try:
        (_, name, spec, conversion), = [f for f in string.Formatter().parse(template) if f[1] is not None]
        template.format(0)
    except (ValueError, TypeError, IndexError, KeyError, AttributeError):
        return False
    return name in ("", "0") and conversion is None and "{" not in spec and (
        spec[-1:] in tuple("bdoxXn") or not spec[-1:].isalpha() and spec[-1:] != "%")


def _pk_rules(node, method, path, add):
    key = lambda name, why: _bad(add, path, name, why, "key_rule")
    style, start, step = node.get("style", "sequence"), node.get("start", 0), node.get("step", 1)
    style = style if isinstance(style, str) else None
    for name in ("domain", "key") if style == "sequence" else ("step",) if style == "permuted" else ():
        if name in node:
            key(name, f"a {style} pk takes no {name}")
    if style == "permuted":
        domain = node.get("domain")
        if "domain" not in node:
            _bad(add, path, "domain", "a permuted pk needs an int domain in [1, 2**62]", "key_rule", "add domain, an int from 1 to 2**62, at least the number of rows")
        elif _isint(domain) and not 1 <= domain <= 2 ** 62:
            key("domain", "a permuted pk needs an int domain in [1, 2**62]")
        elif _isint(domain) and _isint(start) and not -2 ** 63 <= start <= start + domain - 1 < 2 ** 63:
            key("domain", "start + domain must stay inside int64")
    if _isint(step) and step == 0:
        key("step", "must not be 0, the keys would repeat")
    if isinstance(node.get("format"), str) and not _one_int_field(node["format"]):
        key("format", "needs exactly one integer replacement field, e.g. 'C-{:08d}'")


def _pool(node, method, path, add):
    """Spark's pool rule, replacing `pool_one_type`: the pool, or the keys of positive weight, must be writable into one column."""
    (name,) = (p.name for p in method.params)
    pool = node.get(name)
    if isinstance(pool, dict) and all(map(_is_weight, pool.values())):
        pool = [k for k, w in pool.items() if w > 0]
    if isinstance(pool, list) and (why := "must not be empty" if not pool and name == "values" else pool and _spark_pool_problem(pool)):
        nested = _nested_problem(pool, "in values" if name == "values" else "as the keys of weights")
        _bad(add, path, name, why, fix=nested and nested[2])


def _spark_pool_problem(pool):
    """Return why Spark cannot write the pool into one column, else empty; only an object column goes through pyspark's inference."""
    # pandas opens a collection into a row, a range of any size included, so none reaches it
    if any(is_list_like(v) for v in pool):
        return "holds a list, tuple, dict or other collection, which Spark writes as another value"
    try:
        column = spark_pool_column(pool)
        untyped = column.isna().all() and column.dtype.kind != "f"
    except Exception:  # pandas refuses ranges, arrays and signalling NaN, each with its own exception
        return "holds a value Spark cannot type or convert"
    if untyped:
        return "holds no value Spark can infer a type from"
    if column.dtype.kind not in "biufMmO":
        return f"holds {column.dtype} values, which Spark cannot write unchanged"
    if column.dtype.kind == "O":
        from pyspark.sql.types import StringType, _infer_schema, _merge_type  # ponytail: pyspark's private inference; a rename is an ImportError in every CI row
        values = [v for v in column.tolist() if v is not None]
        try:
            kinds = [_infer_schema((v,), ["c"]) for v in values]
            schema = reduce(_merge_type, kinds)
            for v in values:
                schema.toInternal((v,))
        except Exception as error:
            named = getattr(error, "getMessageParameters", dict)() or {}
            if "data_type1" not in named:
                return "holds a value Spark cannot type or convert"
            return f"holds {named['data_type1']} and {named['data_type2']}, which Spark merges in order and cannot merge into one column"
        if isinstance(schema.fields[0].dataType, StringType):
            for kind in kinds:
                name = kind.fields[0].dataType.simpleString()
                if name not in ("boolean", "bigint", "double", "string") and not name.startswith("decimal"):
                    return f"holds {name} beside text, which Spark writes as a Java object string"
            return ""
    if column.dtype.kind in "iuO" and any(isinstance(v, (int, np.integer)) and not isinstance(v, bool) and not -(2**63) <= v < 2**63 for v in pool):
        return "holds an integer outside int64, which Spark writes as null"
    return ""


CHECKS = {f.__name__[1:]: f for f in (
    _int_type_range, _float_lattice, _decimal_lattice, _decimal_lattice_spark, _date_bounds, _date_directives, _pool_one_type, _weights, _map_pools, _map_weights, _map_levels,
    _compose_rules, _pk_rules, _pool,
)}


def _outputs(node, method):
    """How many columns the column fills, read from its shape: a pair map two, a level map one plus its levels, the rest one; None when a level map has no levels to read."""
    if "map_levels" not in method.checks:
        return 2 if method.cols_required else 1
    pools = node.get("map")
    levels = next(iter(pools.values()), []) if isinstance(pools, dict) else None
    return 1 + len(levels) if isinstance(levels, list) else None


def _cols(node, method, path, add, top):
    if top and method.cols_required and "cols" not in node:
        add(f"{path}.cols", "cols_required", f"{node['method']} needs the output names", "add cols: a list of output names")
    elif top and isinstance(node.get("cols"), list):
        count = _outputs(node, method)
        if count is not None and len(node["cols"]) != count:
            _bad(add, path, "cols", f"{node['method']} produces {count} output names, got {len(node['cols'])}", "cols_count")


def _named(node, method, path, add, top):
    for name in method.checks:
        CHECKS[name](node, method, path, add)


def _excluded(node, method, path, add, top):
    """Refuse each key the method's `refuses` names: unknown_param."""
    for name in filter(node.__contains__, method.refuses if top else ()):
        _bad(add, path, name, f"{node['method']} takes no {name}", "unknown_param")


def _fields(node, method, path, add, top):
    """Judge each mapping-valued parameter by its nested parameters, as a column of its own."""
    for p in method.params:
        if p.fields and isinstance(node.get(p.name), Mapping):
            walk(node[p.name], f"{path}.{p.name}", add, top=False, method=replace(method, params=p.fields, relations=(), checks=(), kind="fields"))


RULES = [_legacy, _unknown, _missing, _types, _apply, _domain, _fields, _modifiers, _cols, _excluded, _named]


def _method(node, column, add):
    """Return the catalog entry a column names, or None after one record saying why not."""
    where = f"{column}.method"
    if "method" not in node and column == "constraints":
        add(str(column), "renamed", f"spec-level key {column} was renamed", f"use {RENAMED_KEYS[column]}")
    elif "method" not in node:
        add(where, "missing_method", "a column needs a method", f"add method: one of {', '.join(METHOD_CATALOG)}")
    elif not isinstance(node["method"], str):
        add(where, "wrong_type", "expected str", "name the method as a string")
    elif node["method"] in RENAMED_METHODS:
        add(where, "renamed", f"{node['method']} was renamed", f"use {RENAMED_METHODS[node['method']]}")
        _legacy(node, None, str(column), add, True)
    elif node["method"] not in METHOD_CATALOG:
        near = get_close_matches(node["method"], METHOD_CATALOG, n=1)
        add(where, "unknown_method", f"no method {node['method']}", f"use one of {', '.join(METHOD_CATALOG)}", near[0] if near else None)
    else:
        return METHOD_CATALOG[node["method"]]
    return None


def walk(node, path, add, top=True, method=None):
    """Run every rule on one method node, `method` being the catalog's unless an engine overlays it; nested nodes reuse it with top=False."""
    method = method or METHOD_CATALOG[node["method"]]
    for rule in RULES[:2] if "kwargs" in node else RULES:  # a column holding `kwargs` is judged for its names only
        rule(node, method, path, add, top)


def stream_key(key):
    r"""Return the crc32 of a spec key's bytes, its UTF-8 text or b"\xff" + str(key).encode(); the one decider of which columns share a stream."""
    return zlib.crc32(key.encode() if isinstance(key, str) else b"\xff" + str(key).encode())


def _frame(column, node, add, streams, names, engine):
    """Frame rules of one column: its stream key (NumPy only, Spark has no per-column stream) and each output name must be new."""
    if (s := stream_key(column)) in streams and engine == "numpy":
        add(str(column), "stream_collision", f"the name hashes like {streams[s]!r}, so both would share a stream", "rename one of the two columns")
    streams.setdefault(s, column)
    named = engine == "numpy" and isinstance(node, dict) and "cols" in node  # Spark reads no cols
    cols = node["cols"] if named else [column] if isinstance(node, dict) else []
    for i, name in enumerate(cols if isinstance(cols, list) else ()):
        try:
            first = names.setdefault(str(name) if engine == "spark" else name, (column, i))
        except TypeError:
            continue
        if first != (column, i):
            where = f"{column}.cols" if named else str(column)
            add(where, "duplicate_output", f"the output name {name!a} is already produced by column {first[0]!a}", "give each output a name no other column has")


# its format ends in the only integer field, and the digits before it make every key a version 4 UUID
UUID_PARENT = ("make the parent {'method': 'pk', 'style': 'permuted', 'domain': 2**48, "
               "'format': '9f1c2b7e-5d3a-4c11-8e42-{:012x}'}, whose keys are UUIDs")


def _reference(node, method, column, add, parents):
    """Judge the dataset rule of an fk: outside a dataset (`parents` None) the column is refused; inside, `references` must name a pk column of `parents`."""
    if not any(p.name == "references" for p in method.params):
        return
    if parents is None:
        add(str(column), "key_rule", "an fk needs its parent table", "build the spec through from_dataset(dataset, table)")
    elif isinstance(ref := node.get("references"), str) and (kind := parents.get(ref, ({},))[0].get("method")) != "pk":
        if kind == "uuid4":
            _bad(add, str(column), "references", f"{ref!r} is a uuid4 column, and an fk refers to a pk column", "key_rule", UUID_PARENT)
        else:
            _bad(add, str(column), "references", f"{ref!r} names no pk column of a table of the dataset", "key_rule")


def _spark(node, method, column, add):
    """Return the Spark reading of a column as (node, method), or None after one record when the method cannot run there."""
    where = str(column)
    if "spark" not in method.engines:
        add(f"{where}.method", "unknown_method", f"{node['method']} has no Spark engine", f"use DataGenerator for {node['method']}")
        return None
    for name in SPARK_REFUSED:
        if name in node:
            use = f"DataGenerator{'.from_dataset' * any(p.name == 'references' for p in method.params)}"
            add(f"{where}.{name}", "unknown_param", f"{node['method']} takes no {name} on Spark", f"remove {name}" if name in method.refuses else f"use {use} for {name}")
    s = method.spark
    checks, limits = s.get("checks", {}), s.get("limits", {})
    node = {k: v for k, v in node.items() if k not in {*SPARK_REFUSED}}
    params = tuple(replace(p, max=None) if p.name in limits else p for p in method.params)
    return node, replace(method, params=params, checks=tuple(c for c in method.checks if c not in checks.values()) + tuple(checks), refuses=SPARK_REFUSED)


def _spark_limits(node, method, path, add):
    for name, banned in method.spark.get("refuse", {}).items():
        if isinstance(node.get(name), str) and node[name] in banned:
            _bad(add, path, name, f"{node[name]} is not supported on Spark")
    for name, limit in method.spark.get("limits", {}).items():
        a = _args(node, method, "min", "max") if name == "width" else None
        if a and a["max"] - a["min"] + 1 > limit:
            _bad(add, path, "max", f"the width max - min + 1 must be at most {limit} on Spark")
        elif name != "width" and _isint(node.get(name)) and node[name] > limit:
            _bad(add, path, name, f"must be at most {limit} on Spark")


def check(spec, engine, parents=None):
    """Return the records of every defect in a flat spec for `engine` ("numpy" or "spark"); [] when it is valid. Never mutates `spec`.

    `parents` maps each `table.column` of the spec's dataset to (column, rows); None outside a dataset, where an fk is refused.
    """
    if engine not in BOTH:
        raise ValueError(f"engine must be one of {', '.join(BOTH)}, got {engine!r}")
    out = []
    if not isinstance(spec, dict):
        recorder(out, None)("", "not_a_dict", "spec: expected a dict of columns", "pass {column: {method: ...}}")
    elif not spec:
        recorder(out, None)("", "empty_spec", "no columns", "add at least one column")
    streams, names = {}, {}
    for column, node in (spec.items() if isinstance(spec, dict) else ()):
        if not isinstance(column, (str, int)) or isinstance(column, bool):
            recorder(out, str(column))(str(column), "wrong_type", "a column name is text or an integer", "name the column with text or an integer")
            continue
        if isinstance(column, str) and any("\ud800" <= c <= "\udfff" for c in column):  # the only text UTF-8 cannot encode, so it has no stream key
            recorder(out, column)(ascii(column), "wrong_type", "a column name holds a character UTF-8 cannot encode", "remove the unpaired surrogate from the column name")
            continue
        add = recorder(out, column)
        _frame(column, node, add, streams, names, engine)
        if not isinstance(node, dict):
            add(str(column), "wrong_type", "expected a dict", "write the column as {method: ...}")
        elif method := _method(node, column, add):
            _reference(node, method, column, add, parents)
            if view := _spark(node, method, column, add) if engine == "spark" else (node, method):
                walk(view[0], str(column), add, method=view[1])
                if engine == "spark":
                    _spark_limits(*view, str(column), add)
    return out
