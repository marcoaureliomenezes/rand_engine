"""The spec engine: `check(spec, engine)` walks a flat spec once and returns one record per defect."""
from difflib import get_close_matches

from rand_engine.validators.catalog import (
    COLUMN_KEYS, METHOD_CATALOG, NUMBER, RENAMED_KEYS, RENAMED_METHODS, RENAMED_PARAMS, is_declared_scalar,
)

CODES = (
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param", "renamed",
    "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required", "cols_count",
    "duplicate_output", "key_rule", "apply_invalid", "cannot_generate",
)
COLUMN_KEY_TYPES = {"cols": list, "null_rate": NUMBER, "anomaly_rate": NUMBER, "anomaly_values": list}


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


# T7 and T8 append their rule functions here; the walk never changes
RULES = [_unknown, _missing, _types, _apply]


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


def walk(node, path, add, top=True):
    """Run every rule on one method node; nested nodes reuse it with top=False."""
    method = METHOD_CATALOG[node["method"]]
    for rule in RULES:
        rule(node, method, path, add, top)


def check(spec, engine):
    """Return the records of every defect in a flat spec for `engine` ("numpy" or "spark"); [] when it is valid. Never mutates `spec`."""
    out = []
    if not isinstance(spec, dict):
        _recorder(out, None)("", "not_a_dict", "spec: expected a dict of columns", "pass {column: {method: ...}}")
    elif not spec:
        _recorder(out, None)("", "empty_spec", "spec: no columns", "add at least one column")
    for column, node in (spec.items() if isinstance(spec, dict) else ()):
        add = _recorder(out, column)
        if not isinstance(node, dict):
            add(str(column), "wrong_type", f"{column}: expected a dict", "write the column as {method: ...}")
        elif _method(node, column, add):
            walk(node, str(column), add)
    return out
