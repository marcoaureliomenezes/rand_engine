"""Write the artifacts derived from the method catalog; `--check` writes nothing and lists the drifted paths."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from pprint import pformat
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# rand_engine/__init__ imports randspec_types; when that file is absent or does not compile, a stand-in
# with the one name the package imports lets the generator run and write the real file.
_TYPES = ROOT / "rand_engine" / "randspec_types.py"
try:
    compile(_TYPES.read_text(encoding="utf-8"), str(_TYPES), "exec")
except (OSError, SyntaxError):
    stand_in = ModuleType("rand_engine.randspec_types")
    stand_in.RandSpec = Any
    sys.modules["rand_engine.randspec_types"] = stand_in

from rand_engine.validators.catalog import COLUMN_PARAMS, DATASET, EXAMPLE_PARENTS, METHOD_CATALOG, TABLE, Param  # noqa: E402
from rand_engine.validators.dataset import DEVICES, NAME  # noqa: E402
from rand_engine.validators.spec_validator import check  # noqa: E402

JSON_TYPES = {int: "integer", float: "number", str: "string", list: "array", dict: "object", Mapping: "object"}
COLUMN = {"$ref": "#/$defs/column"}
# by parameter name, what one value alone shows the library to refuse
# the JSON types a pool may hold, one of them for all its items: a list is no value, and "number" covers 1 and 1.0, which JSON does not tell apart
ONE_TYPE = [{"items": {"type": name}} for name in ("string", "number", "boolean", "null", "object")]
ONE_VALUE = {"values": {"minItems": 1, "anyOf": ONE_TYPE}, "weights": {"minProperties": 1}, "map": {"minProperties": 1},
             "step": {"not": {"const": 0}}, "value": {"not": {"type": ["array", "object"]}}}


def _node(param: Param) -> dict:
  """The JSON Schema of one parameter: its type, declared bounds, enum and `ONE_VALUE` rule, nested columns by reference."""
  if param.nested:
    return {"type": "array", "items": COLUMN} if param.type is list else COLUMN
  types = param.type if isinstance(param.type, tuple) else (param.type,)
  names = {JSON_TYPES.get(t) for t in types}
  node = {} if None in names else {"type": "number" if "number" in names else names.pop()}
  for key, value in (("minimum", param.min), ("maximum", param.max), ("exclusiveMinimum", param.gt)):
    if value is not None:
      node[key] = value
  if param.enum is not None:
    node["enum"] = list(param.enum)
  if param.fields:
    node.update(_fields(param.fields), additionalProperties=False)
  return {**node, **ONE_VALUE.get(param.name, {})}


def _fields(params) -> dict:
  fields = {"properties": {p.name: _node(p) for p in params}}
  required = [p.name for p in params if p.required]
  return {**fields, **({"required": required} if required else {})}


def _accepts(method, key: str, value) -> bool:
  """Whether the library takes `key: value` written on the method's example: no record names that key."""
  return all(r["path"] != f"c.{key}" for r in check({"c": {**method.example, key: value}}, "numpy", EXAMPLE_PARENTS))


def schema() -> str:
  """The draft 2020-12 grammar of a NumPy spec; `apply` holds no callable in JSON, so only the empty list is declared, where the library takes `apply`."""
  branches = []
  for name, method in METHOD_CATALOG.items():
    then = _fields(method.params)
    if _accepts(method, "apply", []):
      then["properties"]["apply"] = {"type": "array", "maxItems": 0}
    if method.cols_required:
      then["required"] = ["cols", *then.get("required", [])]
    if "pk_rules" in method.checks:
      then.update({"if": {"required": ["style"], "properties": {"style": {"const": "permuted"}}}, "then": {"required": ["domain"]}})
    branches.append({"if": {"required": ["method"], "properties": {"method": {"const": name}}}, "then": then})
  # without `method` no branch applies: the column's own `if` annotates every method key, so the missing method is the only error
  keys = {p.name for m in METHOD_CATALOG.values() for p in m.params} | {"apply"}
  column = {
      "type": "object", "required": ["method"],
      "properties": {"method": {"enum": list(METHOD_CATALOG)}, **{p.name: _node(p) for p in COLUMN_PARAMS}},
      "allOf": branches, "unevaluatedProperties": False, "dependentRequired": {"anomaly_values": ["anomaly_rate"]},
      "if": {"not": {"required": ["method"]}}, "then": {"properties": {k: {} for k in sorted(keys)}},
  }
  # a dataset is a document whose `tables` is an object with no text `method` (`is_dataset`); the name is `legal_name`'s alphabet stated as "no character outside it" (a search, so a final newline is refused) and the device rule comes from DEVICES; folding and collisions are not schema-stated
  device = "^(?:" + "|".join("".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in d) for d in sorted(DEVICES)) + ")$"
  table = {"type": "object", **_fields(TABLE), "additionalProperties": False}
  table["properties"]["columns"] = {"type": "object", "minProperties": 1, "additionalProperties": COLUMN}
  dataset = {"type": "object", **_fields(DATASET), "additionalProperties": False}
  dataset["properties"]["tables"] = {"type": "object", "minProperties": 1, "additionalProperties": table,
                                     "propertyNames": {"minLength": 1, "not": {"anyOf": [{"pattern": NAME.replace("[", "[^", 1)}, {"pattern": device}]}}}
  is_dataset = {"type": "object", "required": ["tables"],
                "properties": {"tables": {"type": "object", "properties": {"method": {"not": {"type": "string"}}}}}}
  document = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
              "if": is_dataset, "then": dataset,
              "else": {"minProperties": 1, "additionalProperties": {**COLUMN, "properties": {"method": {"not": {"const": "fk"}}}}}, "$defs": {"column": column}}
  return json.dumps(document, indent=2) + "\n"


PY_TYPES = {int: "int", float: "float", str: "str", bool: "bool", list: "list", dict: "dict",
            Mapping: "dict", object: "Any"}


def _keys(params) -> dict:
  """The TypedDict keys of catalog parameters: name -> (required, Python type)."""
  return {p.name: (p.required, " | ".join(PY_TYPES[t] for t in (p.type if isinstance(p.type, tuple) else (p.type,)))) for p in params}


def _cls(cls: str, doc: str, keys: dict) -> list[str]:
  """The lines of one `TypedDict`: a blank, the class, its docstring and one Required or NotRequired line per key."""
  return ["", f"class {cls}(TypedDict):", f'  """{doc}"""', "",
          *(f"  {k}: {'Required' if req else 'NotRequired'}[{t}]" for k, (req, t) in keys.items())]


def types() -> str:
  """The `TypedDict` of each method (its catalog parameters plus the column keys), the `RandSpec` union of them, and `TableSpec` and `DatasetSpec` from the table and dataset parameters."""
  lines = ["# Generated by scripts/catalog_artifacts.py from the method catalog; do not edit.",
           '"""One TypedDict per catalog method and the RandSpec union of them."""',
           "from collections.abc import Mapping", "from typing import Any, Literal, NotRequired, Required, TypedDict", ""]
  names = []
  for name, method in METHOD_CATALOG.items():
    names.append(cls := "".join(w.title() for w in name.split("_")) + "Spec")
    keys = {"method": (True, f"Literal[{name!r}]"), **_keys((*method.params, *COLUMN_PARAMS)), "apply": (False, "Any")}
    lines += _cls(cls, f"The `{name}` column.", keys)
  table, dataset = _keys(TABLE), _keys(DATASET)
  table["columns"], dataset["tables"] = (table["columns"][0], "RandSpec"), (dataset["tables"][0], "Mapping[str, TableSpec]")
  tail = ["", *_cls("TableSpec", "One table of a dataset: its row count and its column map.", table),
          "", *_cls("DatasetSpec", "A dataset: its tables by name.", dataset)]
  return "\n".join([*lines, "", "", f"RandSpec = Mapping[Any, {' | '.join(names)}]", *tail, ""])


WORDS = {int: "int", float: "number", str: "text", list: "list", dict: "dict", Mapping: "dict", object: "scalar"}


def _param(p: Param, method, tick: str = "`", enum: bool = True) -> str:
  """One parameter as a cell entry: its name, then its type, declared bound, allowed values and, when the library takes it written out, its default."""
  words = list(dict.fromkeys(WORDS[t] for t in (p.type if isinstance(p.type, tuple) else (p.type,))))
  bound = (f"{p.min} to {p.max}" if None not in (p.min, p.max) else f"at least {p.min}" if p.min is not None
           else f"at most {p.max}" if p.max is not None else f"above {p.gt}" if p.gt is not None else "")
  facts = [", ".join(w for w in words if w != "int" or "number" not in words), bound,
           f"one of {', '.join(map(str, p.enum))}" if enum and p.enum else "",
           f"default {tick}{p.default}{tick}" if p.default is not None and _accepts(method, p.name, p.default) else ""]
  return f"{tick}{p.name}{tick} ({', '.join(filter(None, facts))})"


def _cells(method, **kwargs) -> tuple[str, str]:
  """The required and the optional parameters of a method as table cells; `—` when empty."""
  cell = lambda required: ", ".join(_param(p, method, **kwargs) for p in method.params if p.required == required) or "—"
  return cell(True), cell(False)


def _row(name, method, **kwargs) -> list[str]:
  """Method, required, optional, column fields: the cells the SKILL table and the DataGenerator table share."""
  return [f"`{name}`", *_cells(method, **kwargs), "`cols`" if method.cols_required else "—"]


def _spark(method) -> str:
  """What Spark validation does with the method's example."""
  return "refused" if check({"c": dict(method.example)}, "spark", EXAMPLE_PARENTS) else "yes"


def _table(header: list[str], rows: list[list[str]]) -> str:
  return "\n".join(f"| {' | '.join(r)} |" for r in (header, ["---"] * len(header), *rows)) + "\n"


def methods() -> str:
  return _table(["Method", "Required parameters", "Optional parameters", "Column fields"],
                [_row(n, m) for n, m in METHOD_CATALOG.items()])


def spark_methods() -> str:
  return _table(["Method", "Spark"], [[f"`{n}`", _spark(m)] for n, m in METHOD_CATALOG.items()])


def skill_methods() -> str:
  return _table(["Method", "Required parameters", "Optional parameters", "Column fields", "Produces", "Spark"],
                [[*_row(n, m, enum=False), m.summary, _spark(m)] for n, m in METHOD_CATALOG.items()])


def grammar() -> str:
  """One plain-text card: each method with its parameters and the keys any column may carry."""
  lines = []
  for name, method in METHOD_CATALOG.items():
    required, optional = _cells(method, tick="", enum=False)
    parts = [f"requires {required}" * (required != "—"), f"optional {optional}" * (optional != "—"), "requires cols" * method.cols_required]
    lines.append(f"{name}: {method.summary}" + "".join(f"; {p}" for p in filter(None, parts)))
  return "\n".join([*lines, "column keys: method, " + ", ".join(p.name for p in COLUMN_PARAMS) + ", apply"]) + "\n"


def _example(name: str, method) -> tuple[str, str]:
  """The Python that builds three rows of the method's example at seed 42, in a column named after the method,
  and the values it gives, one per row: `None` and booleans as Python, the rest as JSON (a list when the method fills several columns)."""
  from rand_engine import DataGenerator

  spec = {name: dict(method.example)}
  if "references" in method.example:
    table, column = method.example["references"].split(".")
    parent, rows = EXAMPLE_PARENTS[method.example["references"]]
    dataset = {"tables": {table: {"rows": rows, "columns": {column: dict(parent)}}, "child": {"rows": 3, "columns": spec}}}
    name_, value = "dataset", dataset
    call = 'DataGenerator.from_dataset(dataset, "child", seed=42).get_df()'
  else:
    name_, value = "spec", spec
    call = "DataGenerator(spec, seed=42).size(3).get_df()"
  text = pformat(value, width=80, sort_dicts=False).replace("\n", "\n" + " " * len(f"{name_} = "))
  setup = f"{name_} = {text}"
  scope = {"DataGenerator": DataGenerator}
  exec(setup, scope)
  values = [row if len(row) > 1 else row[0] for row in eval(call, scope).values.tolist()]
  return (f"from rand_engine import DataGenerator\n\n{setup}\n{call}",
          ", ".join(f"`{repr(v) if v is None or isinstance(v, bool) else json.dumps(v, default=str, ensure_ascii=False)}`" for v in values))


def reference() -> str:
  """One section per method: summary, parameters, column fields, Spark support, a runnable example and its three values."""
  sections = []
  for name, method in METHOD_CATALOG.items():
    required, optional = _cells(method)
    fields = "- Column field: `cols`\n" if method.cols_required else ""
    fields += "- `end` is not included: every value is before it\n" if any(p.name == "end" for p in method.params) else ""
    code, values = _example(name, method)
    sections.append(f"## `{name}`\n\n{method.summary}\n\n- Required: {required}\n- Optional: {optional}\n{fields}"
                    f"- Spark: {_spark(method)}\n\n```python\n{code}\n```\n\nIts three values: {values}\n")
  return "\n".join(sections)


# path -> (function returning the text, marker-block name or None for a file the generator owns whole)
ARTIFACTS = {"rand_engine/randspec.schema.json": (schema, None), "rand_engine/randspec_types.py": (types, None),
             "docs/data-generator.md": (methods, "methods"), "docs/spark-generator.md": (spark_methods, "spark-methods"),
             "skills/rand-engine/SKILL.md": (skill_methods, "skill-methods"), "rand_engine/llms.txt": (grammar, "grammar"),
             "docs/methods.md": (reference, "reference")}


def expected(path: str, make, block: str | None) -> str | None:
  """The file's text after generation; None when a marked file is missing or lacks its block."""
  if block is None:
    return make()
  file = ROOT / path
  pattern = re.compile(rf"(<!-- catalog:{block}:begin -->\n).*?(<!-- catalog:{block}:end -->)", re.S)
  text = file.read_text(encoding="utf-8") if file.is_file() else ""
  return pattern.sub(lambda m: m.group(1) + make() + m.group(2), text) if pattern.search(text) else None


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--check", action="store_true", help="write nothing; print each drifted or missing path")
  check = parser.parse_args().check
  drifted, missing = [], []
  for path, (make, block) in ARTIFACTS.items():
    text, file = expected(path, make, block), ROOT / path
    if text is None:
      missing.append(path)
    elif not file.is_file() or file.read_text(encoding="utf-8") != text:
      drifted.append(path)
      if not check:
        file.write_text(text, encoding="utf-8", newline="\n")
  listed = [*(drifted if check else []), *missing]
  if listed: print("\n".join(listed))
  return int(bool(missing or check and drifted))


if __name__ == "__main__":
  raise SystemExit(main())
