"""The dataset compiler: judges a `{tables: {name: {rows, columns}}}` document and turns one table into a flat spec."""
import re

from numpy.random import SeedSequence

from rand_engine.validators import arguments
from rand_engine.validators.catalog import DATASET, TABLE, Method
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.spec_validator import _isint, check, recorder, stream_key, walk

DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"{d}{i}" for d in ("COM", "LPT") for i in range(1, 10))}
NAME = "[A-Za-z0-9_-]"


def legal_name(name):
    """Return whether `name` is text of ASCII letters, digits, `_` and `-`, and no Windows device name in any case."""
    return isinstance(name, str) and re.fullmatch(NAME + "+", name) is not None and name.upper() not in DEVICES


def is_dataset(doc):
    """Return whether `doc` is a dict whose `tables` is a dict and whose `tables.method` is absent or not text."""
    return isinstance(doc, dict) and isinstance(doc.get("tables"), dict) and not isinstance(doc["tables"].get("method"), str)


def table_seed(seed, table):
    """Return the 128-bit seed of one table: the dataset seed's entropy mixed with the table name's stream key."""
    sequence = SeedSequence([SeedSequence(arguments.seed(seed)).entropy, stream_key(table)])
    return int.from_bytes(sequence.generate_state(4).tobytes(), "little")


def _node(params, path, node, add):
    walk(node, path, lambda where, *rest: add(where.removeprefix("."), *rest), top=False, method=Method(None, params, None, {}, (), kind="fields"))


def _parents(tables):
    """Map each `table.column` pk to (its node, its table's rows)."""
    return {f"{t}.{c}": (n, table.get("rows")) for t, table in tables.items() if isinstance(table, dict) and isinstance(table.get("columns"), dict)
            for c, n in table["columns"].items() if isinstance(n, dict) and n.get("method") == "pk"}


def check_dataset(doc, engine):
    """Return the records of every defect in a dataset document for `engine`; [] when it is valid. Never mutates `doc`."""
    out = []
    if not isinstance(doc, dict):
        recorder(out, None)("", "not_a_dict", "dataset: expected a dict", "pass {tables: {name: {rows: ..., columns: {...}}}}")
        return out
    add = recorder(out, None)
    _node(DATASET, "", doc, add)
    tables = doc.get("tables")
    if isinstance(tables, dict) and not tables:
        add("tables", "empty_spec", "dataset: no tables", "add at least one table")
    parents, folds, streams = _parents(tables) if isinstance(tables, dict) else {}, {}, {}
    for name, table in (tables.items() if isinstance(tables, dict) else ()):
        where = f"tables.{name}"
        if not legal_name(name):
            add(where, "wrong_type" if not isinstance(name, str) else "out_of_domain", "a table name is ASCII letters, digits, _ and -, and no device name",
                "rename the table, it is a Windows device name" if isinstance(name, str) and name.upper() in DEVICES
                else "rename the table with only ASCII letters, digits, _ and -")
        if isinstance(name, str) and folds.setdefault(name.casefold(), name) != name:
            add(where, "duplicate_output", f"the name is the same file as {folds[name.casefold()]!r} ignoring case", "give each table a name no other has")
        if streams.setdefault(stream_key(name), name) != name:
            add(where, "stream_collision", f"the name hashes like {streams[stream_key(name)]!r}, so both would share a stream", "rename one of the two tables")
        if not isinstance(table, dict):
            add(where, "wrong_type", "expected a dict", "write the table as {rows: ..., columns: {...}}")
            continue
        _node(TABLE, where, table, add)
        columns = table.get("columns")
        if isinstance(columns, dict) and not columns:
            add(f"{where}.columns", "empty_spec", "table: no columns", "add at least one column")
        for record in check(columns, engine, parents) if isinstance(columns, dict) and columns else ():
            out.append({**record, "path": f"{where}.columns.{record['path']}"})
        for column, node in (columns.items() if isinstance(columns, dict) else ()):
            if (isinstance(node, dict) and node.get("method") == "pk" and node.get("style") == "permuted" and _isint(node.get("domain"))
                    and _isint(table.get("rows")) and table["rows"] > node["domain"]):
                recorder(out, column)(f"{where}.columns.{column}.domain", "key_rule", f"rows {table['rows']} exceed the permuted domain {node['domain']}",
                                      "raise domain or lower rows")
    return out


def compile_table(doc, table, engine):
    """Return (flat spec, rows) of one table, each fk's `references` resolved to {parent, rows}.

    Raises SpecValidationError with the records of a bad document and RandEngineError for an unknown table.
    """
    if errors := check_dataset(doc, engine):
        raise SpecValidationError(errors)
    if not isinstance(table, str) or table not in doc["tables"]:
        names = ", ".join(map(repr, doc["tables"]))
        raise RandEngineError(f"no table {table!r}; the tables are {names}", fix=f"pass one of {names}")
    parents = _parents(doc["tables"])
    spec = {c: {**n, "references": dict(zip(("parent", "rows"), parents[n["references"]]))} if "references" in n else n
            for c, n in doc["tables"][table]["columns"].items()}
    return spec, doc["tables"][table]["rows"]
