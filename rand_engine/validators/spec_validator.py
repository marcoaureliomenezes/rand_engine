"""The spec engine: `check(spec, engine)` walks a flat spec once and returns one record per defect."""
import math
import operator
import re
import string
import zlib
from dataclasses import replace
from difflib import get_close_matches

from rand_engine.core._np_core import DATE_DIRECTIVES, _parse_date_bound, float_decimals_supported, float_lattice_bounds
from rand_engine.core._spark_core import spark_pool_column
from rand_engine.validators.catalog import (
    COLUMN_KEYS, METHOD_CATALOG, NUMBER, RENAMED_KEYS, RENAMED_METHODS, RENAMED_PARAMS, Param, is_declared_scalar,
)

CODES = (
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param", "renamed",
    "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required", "cols_count",
    "duplicate_output", "key_rule", "apply_invalid", "cannot_generate",
)
COLUMN_KEY_TYPES = {"cols": list, "null_rate": NUMBER, "anomaly_rate": NUMBER, "anomaly_values": list}
MODIFIER_RATES = tuple(Param(name, NUMBER, False, min=0, max=1) for name in ("null_rate", "anomaly_rate"))
BOUNDS = (("min", "at least", operator.lt), ("max", "at most", operator.gt), ("gt", "greater than", operator.le))
OPS = {"<=": operator.le, "<": operator.lt}
STYLES = ("sequence", "permuted")
BORN_BEFORE = ("parent_start", "parent_rate", "child_start", "child_rate")
SPARK_REFUSED = tuple(k for k in COLUMN_KEYS if k not in ("method", "cols"))  # the modifier keys and apply


def _recorder(out, column):
    def add(path, code, message, fix, did_you_mean=None):
        out.append({"column": column, "path": path, "code": code, "message": message, "fix": fix, "did_you_mean": did_you_mean})
    return add


def _type_ok(value, expected):
    if expected is object:
        return is_declared_scalar(value)
    return isinstance(value, expected) and not (isinstance(value, bool) and bool not in (expected if isinstance(expected, tuple) else (expected,)))


def _type_name(expected):
    return "/".join(t.__name__ for t in (expected if isinstance(expected, tuple) else (expected,)))


def _known(method, top):
    return {"method", *(p.name for p in method.params), *(COLUMN_KEYS if top else ())}


def _unknown(node, method, path, add, top):
    """Names the method does not take: `kwargs`, an old name, or a stranger with its nearest known name."""
    name_of = node["method"]
    known = _known(method, top)
    for name in node:
        if name in known:
            continue
        where = f"{path}.{name}"
        if name == "kwargs":
            flat = {**(node[name] if isinstance(node[name], dict) else {}), **{k: v for k, v in node.items() if k != "kwargs"}}
            add(where, "legacy_kwargs", f"{where}: kwargs is no longer accepted", f"write the parameters flat on the column: {ascii(flat)}")
        elif name in RENAMED_KEYS:
            add(where, "renamed", f"{where}: {name} was renamed", f"use {RENAMED_KEYS[name]}")
        elif (name_of, name) in RENAMED_PARAMS:
            add(where, "renamed", f"{where}: {name} was renamed", f"use {RENAMED_PARAMS[(name_of, name)]}")
        else:
            near = get_close_matches(str(name), sorted(known), n=1)
            add(where, "unknown_param", f"{where}: {name_of} takes no {name}", f"use one of {', '.join(sorted(known))}", near[0] if near else None)


def _missing(node, method, path, add, top):
    for p in method.params:
        if p.required and p.name not in node:
            add(f"{path}.{p.name}", "missing_param", f"{path}.{p.name}: required by {node['method']}", f"add {p.name}")


def _types(node, method, path, add, top):
    declared = {p.name: p.type for p in method.params} | (COLUMN_KEY_TYPES if top else {})
    for name, expected in declared.items():
        if name in node and not _type_ok(node[name], expected):
            add(f"{path}.{name}", "wrong_type", f"{path}.{name}: expected {_type_name(expected)}", f"give {name} a {_type_name(expected)}")


def _apply(node, method, path, add, top):
    if top and "apply" in node:
        if not isinstance(node["apply"], list):
            add(f"{path}.apply", "apply_invalid", f"{path}.apply: expected a list of functions", "write apply as a list of functions")
        for i, fn in enumerate(node["apply"] if isinstance(node["apply"], list) else ()):
            if not callable(fn):
                add(f"{path}.apply[{i}]", "apply_invalid", f"{path}.apply[{i}]: not callable", "put a function in apply")


def _bad(add, path, name, why, code="out_of_domain"):
    add(f"{path}.{name}", code, f"{path}.{name}: {why}", f"change {name}: {why}")


def _args(node, method, *names):
    """Return the named parameters as the generator reads them, defaults filled; None when one is missing or mistyped."""
    got = {}
    for p in method.params:
        if p.name in names:
            if p.name in node and not _type_ok(node[p.name], p.type) or p.name not in node and p.required:
                return None
            got[p.name] = node.get(p.name, p.default)
    return got


def _outside(p, v):
    return next((f"must be {word} {getattr(p, attr)}" for attr, word, bad in BOUNDS if getattr(p, attr) is not None and bad(v, getattr(p, attr))), None)


def _domain(node, method, path, add, top):
    """Param.min, max, gt, enum and Method.relations; a float that is not finite is refused before any comparison."""
    for p in (*method.params, *(MODIFIER_RATES if top else ())):
        if p.name not in node or p.type is object or not _type_ok(node[p.name], p.type):
            continue
        v = node[p.name]
        if isinstance(v, float) and not math.isfinite(v):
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
    """Require anomaly_values for a positive anomaly_rate, each one fitting the column's Arrow type."""
    if not top or method.kind != "ordinary" or not isinstance(node.get("anomaly_values"), list):
        return
    values, rate = node["anomaly_values"], node.get("anomaly_rate")
    if isinstance(rate, NUMBER) and rate > 0 and not values:
        _bad(add, path, "anomaly_values", f"anomaly_rate {rate} needs values", "missing_param")
    try:
        (kind,) = map(str, method.out(node))
    except (LookupError, TypeError, ValueError, AttributeError):  # ponytail: a malformed column is another rule's record
        return
    num = lambda v: v is None or isinstance(v, NUMBER) and not isinstance(v, bool)
    fits = {"integer": lambda v: isinstance(v, int) and not isinstance(v, bool) or isinstance(v, float) and v.is_integer(),
            "number": num, "string": lambda v: v is None or isinstance(v, str), "bool": lambda v: isinstance(v, bool)}
    key = "integer" if kind.startswith(("int", "uint")) else "number" if kind in ("double", "float") else kind
    if key in fits and not all(map(fits[key], values)):
        _bad(add, path, "anomaly_values", f"every value must fit the column's {kind}")


def _int_type_range(node, method, path, add):
    a = _args(node, method, "min", "max", "int_type")
    m = a and re.fullmatch(r"(u?)int(\d+)", a["int_type"])
    if m:
        bits = int(m[2])
        low, high = (0, 2 ** bits - 1) if m[1] else (-2 ** (bits - 1), 2 ** (bits - 1) - 1)
        for name, ok in (("min", a["min"] >= low), ("max", a["max"] <= high)):
            if not ok:
                _bad(add, path, name, f"must stay within the {a['int_type']} range [{low}, {high}]")


def _float_lattice(node, method, path, add):
    a = _args(node, method, "min", "max", "decimals")
    if a is None or not float_decimals_supported(a["decimals"]) or not all(math.isfinite(a[n]) for n in ("min", "max")):
        return  # another rule's record
    try:
        float_lattice_bounds(a["min"], a["max"], a["decimals"])
    except ValueError as error:
        _bad(add, path, "max", str(error))


def _date_bounds(node, method, path, add):
    a = _args(node, method, "start", "end", "date_format")
    if a is None:
        return
    bounds = []
    for name in ("start", "end"):
        try:
            d = _parse_date_bound(a[name], a["date_format"])
        except ValueError:
            _bad(add, path, name, f"{a[name]!r} does not parse under date_format {a['date_format']!r} nor as '%Y-%m-%d'")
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
        _bad(add, path, "date_format", f"holds unsupported directives {sorted(unsupported)}; use {' '.join(DATE_DIRECTIVES)}")


def _mixed(values):
    types = {type(v) for v in values}
    return ", ".join(sorted(t.__name__ for t in types)) if len(types) > 1 else ""


def _weight_problem(weights):
    if not all(isinstance(w, int) and not isinstance(w, bool) for w in weights):
        return "wrong_type", "every weight must be an int"
    if any(w < 0 for w in weights):
        return "out_of_domain", "weights must not be negative"
    if not any(weights):
        return "out_of_domain", "weights must not all be zero"


def _pool_one_type(node, method, path, add):
    values = node.get("values")
    if isinstance(values, list) and (why := "must not be empty" if not values else _mixed(values) and f"must hold one type, found {_mixed(values)}"):
        _bad(add, path, "values", why)


def _weights(node, method, path, add):
    w = node.get("weights")
    if isinstance(w, dict) and (problem := ("out_of_domain", "must not be empty") if not w else _weight_problem(list(w.values()))):
        _bad(add, path, "weights", problem[1], problem[0])


def _map_rule(node, path, add, pool_problem, keys_one_type=False):
    pools = node.get("map")
    if not isinstance(pools, dict):
        return
    problems = [("out_of_domain", "must not be empty")] * (not pools) + [p for pool in pools.values() if (p := pool_problem(pool))]
    if keys_one_type and _mixed(pools):
        problems.append(("out_of_domain", f"categories must hold one type, found {_mixed(pools)}"))
    for code, why in dict.fromkeys(problems):
        _bad(add, path, "map", why, code)


def _list_pool(pool):
    return ("wrong_type", "every pool must be a list") if not isinstance(pool, list) else ("out_of_domain", "every pool must not be empty") if not pool else None


def _map_pools(node, method, path, add):
    _map_rule(node, path, add, _list_pool, keys_one_type=True)


def _weighted_pool(pool):
    if _list_pool(pool) or not all(isinstance(i, (list, tuple)) and len(i) == 2 for i in pool):
        return _list_pool(pool) or ("wrong_type", "every pool item must be a [value, weight] pair")
    return _weight_problem([i[1] for i in pool])


def _map_weights(node, method, path, add):
    _map_rule(node, path, add, _weighted_pool)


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
    elif a["pattern"].count(a["slot"]) != len(a["parts"]):
        _bad(add, path, "parts", f"pattern holds {a['pattern'].count(a['slot'])} slots for {len(a['parts'])} parts")
    for i, part in enumerate(a["parts"]):
        where = f"{path}.parts[{i}]"
        if not isinstance(part, dict):
            add(where, "wrong_type", f"{where}: expected a dict", "write the part as {method: ...}")
        elif sub := _method(part, where, add):
            if sub.kind != "ordinary" or "numpy" not in sub.engines:
                add(f"{where}.method", "unknown_method", f"{where}.method: {part['method']} cannot be a part", "use an ordinary NumPy method")
            else:
                walk(part, where, add, top=False)


def _isint(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _one_int_field(template):
    """Return whether the template has exactly one replacement field that formats an int."""
    try:
        (_, name, spec, conversion), = [f for f in string.Formatter().parse(template) if f[1] is not None]
        template.format(0)
    except (ValueError, TypeError, IndexError, KeyError):
        return False
    return name in ("", "0") and conversion is None and "{" not in spec and (
        spec[-1:] in tuple("bdoxXn") or not spec[-1:].isalpha() and spec[-1:] != "%")


def _pk_rules(node, method, path, add):
    key = lambda name, why: _bad(add, path, name, why, "key_rule")
    style, start, step = node.get("style", "sequence"), node.get("start", 0), node.get("step", 1)
    if isinstance(style, str) and style not in STYLES:
        key("style", f"must be one of {', '.join(STYLES)}")
    for name in ("domain", "key") if style == "sequence" else ("step",) if style == "permuted" else ():
        if name in node:
            key(name, f"a {style} pk takes no {name}")
    if style == "permuted":
        domain = node.get("domain")
        if "domain" not in node or _isint(domain) and not 1 <= domain <= 2 ** 62:
            key("domain", "a permuted pk needs an int domain in [1, 2**62]")
        elif _isint(domain) and _isint(start) and not -2 ** 63 <= start <= start + domain - 1 < 2 ** 63:
            key("domain", "start + domain must stay inside int64")
    if _isint(step) and step == 0:
        key("step", "must not be 0, the keys would repeat")
    if isinstance(node.get("format"), str) and not _one_int_field(node["format"]):
        key("format", "needs exactly one integer replacement field, e.g. 'C-{:08d}'")


def _born_before(born, path, add):
    for name in BORN_BEFORE:
        v = born.get(name)
        if name not in born:
            _bad(add, path, name, "is required", "missing_param")
        elif type(v) not in (int, float):
            _bad(add, path, name, "must be a builtin int or float", "wrong_type")
        elif not math.isfinite(v):
            _bad(add, path, name, "must be finite")
        elif name.endswith("rate") and v <= 0:
            _bad(add, path, name, "must be above 0")
    for name in born:
        if name not in BORN_BEFORE:
            _bad(add, path, name, f"takes only {', '.join(BORN_BEFORE)}", "unknown_param")


def _fk_rules(node, method, path, add):
    parent, size = node.get("parent"), node.get("parent_size")
    if isinstance(parent, dict) and parent.get("method") != "pk":
        _bad(add, path, "parent", "must be a pk column", "key_rule")
    elif isinstance(parent, dict):
        walk(parent, f"{path}.parent", add, top=False)
        if _isint(size) and _isint(parent.get("domain")) and size > parent["domain"]:
            _bad(add, path, "parent_size", f"must not exceed the parent's domain {parent['domain']}")
    if isinstance(node.get("born_before"), dict):
        _born_before(node["born_before"], f"{path}.born_before", add)


def _pool(node, method, path, add):
    """Spark's pool rule, replacing `pool_one_type`: `values`, or the keys of positive weight, hold one type apart from None."""
    name = "values" if "values" in node else "weights"
    pool = node.get(name)
    if isinstance(pool, dict) and all(map(_isint, pool.values())):
        pool = [k for k, w in pool.items() if w > 0]
    if isinstance(pool, list):
        mixed = _mixed([v for v in pool if v is not None])
        why = "must not be empty" if not pool and name == "values" else mixed and f"must hold one type, found {mixed}"
        if why or (why := pool and _spark_pool_problem(pool)):
            _bad(add, path, name, why)


def _spark_pool_problem(pool):
    """Return why Spark cannot write the pool into one column, else empty; only an object column goes through pyspark's inference."""
    if any(isinstance(v, (list, tuple, dict, set)) for v in pool):
        return "holds a list, tuple or dict, which Spark writes as another value"
    column = spark_pool_column(pool)
    if column.isna().all() and column.dtype.kind != "f":
        return "holds no value Spark can infer a type from"
    if column.dtype.kind not in "biufMmO":
        return f"holds {column.dtype} values, which Spark cannot write unchanged"
    if column.dtype.kind == "O":
        from pyspark.sql.types import _infer_schema  # ponytail: pyspark's private inference; a rename is an ImportError in every CI row
        try:
            for v in column.tolist():
                if v is not None:
                    _infer_schema((v,), ["c"]).toInternal((v,))
        except Exception:
            return "holds a value Spark cannot type or convert"
    if any(_isint(v) and not -2 ** 63 <= v < 2 ** 63 for v in pool):
        return "holds an integer outside int64, which Spark writes as null"
    return ""


CHECKS = {f.__name__[1:]: f for f in (
    _int_type_range, _float_lattice, _date_bounds, _date_directives, _pool_one_type, _weights, _map_pools, _map_weights, _map_levels,
    _compose_rules, _pk_rules, _fk_rules, _pool,
)}


def _cols(node, method, path, add, top):
    if top and method.cols_required and "cols" not in node:
        add(f"{path}.cols", "cols_required", f"{path}.cols: {node['method']} needs the output names", "add cols: a list of output names")
    elif top and isinstance(node.get("cols"), list):
        try:
            count = len(method.out(node))
        except (LookupError, TypeError, ValueError, AttributeError):  # ponytail: a malformed column is another rule's record
            return
        if len(node["cols"]) != count:
            _bad(add, path, "cols", f"{node['method']} produces {count} output names, got {len(node['cols'])}", "cols_count")


def _named(node, method, path, add, top):
    for name in method.checks:
        if name in CHECKS:
            CHECKS[name](node, method, path, add)


def _excluded(node, method, path, add, top):
    """Refuse null_rate and the anomaly keys on a key or correlated column, and apply on a key column."""
    for name in SPARK_REFUSED if top and method.kind != "ordinary" else ():
        if name in node and (name != "apply" or method.kind == "key"):
            _bad(add, path, name, f"{node['method']} takes no {name}", "key_rule")


RULES = [_unknown, _missing, _types, _apply, _domain, _modifiers, _cols, _excluded, _named]


def _method(node, column, add):
    """Return the catalog entry a column names, or None after one record saying why not."""
    where = f"{column}.method"
    if "method" not in node:
        add(where, "missing_method", f"{where}: a column needs a method", f"add method: one of {', '.join(METHOD_CATALOG)}")
    elif not isinstance(node["method"], str):
        add(where, "wrong_type", f"{where}: expected str", "name the method as a string")
    elif node["method"] in RENAMED_METHODS:
        add(where, "renamed", f"{where}: {node['method']} was renamed", f"use {RENAMED_METHODS[node['method']]}")
    elif node["method"] not in METHOD_CATALOG:
        near = get_close_matches(node["method"], METHOD_CATALOG, n=1)
        add(where, "unknown_method", f"{where}: no method {node['method']}", f"use one of {', '.join(METHOD_CATALOG)}", near[0] if near else None)
    else:
        return METHOD_CATALOG[node["method"]]
    return None


def walk(node, path, add, top=True, method=None):
    """Run every rule on one method node, `method` being the catalog's unless an engine overlays it; nested nodes reuse it with top=False."""
    method = method or METHOD_CATALOG[node["method"]]
    for rule in RULES:
        rule(node, method, path, add, top)


def stream_key(key):
    r"""Return the crc32 of a spec key's bytes, its UTF-8 text or b"\xff" + str(key).encode(); the one decider of which columns share a stream."""
    return zlib.crc32(key.encode() if isinstance(key, str) else b"\xff" + str(key).encode())


def _frame(column, node, add, streams, names):
    """Frame rules of one column: its stream key and each output name must be new."""
    if (s := stream_key(column)) in streams:
        add(str(column), "key_rule", f"{column}: the name hashes like {streams[s]!r}, so both would share a stream", "rename one of the two columns")
    streams.setdefault(s, column)
    cols = node.get("cols", [column]) if isinstance(node, dict) else []
    for i, name in enumerate(cols if isinstance(cols, list) else ()):
        try:
            first = names.setdefault(name, (column, i))
        except TypeError:
            continue
        if first != (column, i):
            where = f"{column}.cols" if "cols" in node else str(column)
            add(where, "duplicate_output", f"{where}: output {name!r} is already produced by {first[0]!r}", "give each output a name no other column has")


def _spark(node, method, column, add):
    """Return the Spark reading of a column as (node, method), or None after one record when the method cannot run there.

    The modifier keys and apply are unknown on Spark and left unread; `Method.spark` gives the defaults,
    the refused values, the limits and the checks that replace the NumPy check of their family.
    """
    where = str(column)
    if "spark" not in method.engines:
        add(f"{where}.method", "unknown_method", f"{where}.method: {node['method']} has no Spark engine", "use a method with a Spark engine")
        return None
    for name in SPARK_REFUSED:
        if name in node:
            add(f"{where}.{name}", "unknown_param", f"{where}.{name}: {node['method']} takes no {name} on Spark", f"remove {name}")
    s = method.spark
    own = tuple(s.get("checks", ()))
    node = {**s.get("defaults", {}), **{k: v for k, v in node.items() if k not in SPARK_REFUSED}}
    return node, replace(method, checks=tuple(c for c in method.checks if c.split("_")[0] not in own) + own)


def _spark_limits(node, method, path, add):
    for name, banned in method.spark.get("refuse", {}).items():
        if node.get(name) in banned:
            _bad(add, path, name, f"{node[name]} is not supported on Spark")
    for name, limit in method.spark.get("limits", {}).items():
        a = _args(node, method, "min", "max") if name == "width" else None
        if a and a["max"] - a["min"] + 1 > limit:
            _bad(add, path, "max", f"the width max - min + 1 must be at most {limit} on Spark")
        elif name != "width" and _isint(node.get(name)) and node[name] > limit:
            _bad(add, path, name, f"must be at most {limit} on Spark")


def check(spec, engine):
    """Return the records of every defect in a flat spec for `engine` ("numpy" or "spark"); [] when it is valid. Never mutates `spec`."""
    out = []
    if not isinstance(spec, dict):
        _recorder(out, None)("", "not_a_dict", "spec: expected a dict of columns", "pass {column: {method: ...}}")
    elif not spec:
        _recorder(out, None)("", "empty_spec", "spec: no columns", "add at least one column")
    streams, names = {}, {}
    for column, node in (spec.items() if isinstance(spec, dict) else ()):
        add = _recorder(out, column)
        _frame(column, node, add, streams, names)
        if not isinstance(node, dict):
            add(str(column), "wrong_type", f"{column}: expected a dict", "write the column as {method: ...}")
        elif method := _method(node, column, add):
            if view := _spark(node, method, column, add) if engine == "spark" else (node, method):
                walk(view[0], str(column), add, method=view[1])
                if engine == "spark":
                    _spark_limits(*view, str(column), add)
    return out
