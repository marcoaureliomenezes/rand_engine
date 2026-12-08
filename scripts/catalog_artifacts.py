"""Write the artifacts derived from the method catalog; `--check` writes nothing and lists the drifted paths."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rand_engine.validators.catalog import COLUMN_PARAMS, METHOD_CATALOG, Param  # noqa: E402

JSON_TYPES = {int: "integer", float: "number", str: "string", list: "array", dict: "object", Mapping: "object"}
COLUMN = {"$ref": "#/$defs/column"}


def _node(param: Param) -> dict:
  """The JSON Schema of one parameter: its type, declared bounds and enum, nested columns by reference."""
  if param.name == "parent":
    return COLUMN
  if param.name == "parts":
    return {"type": "array", "items": COLUMN}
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
  return node


def _fields(params) -> dict:
  fields = {"properties": {p.name: _node(p) for p in params}}
  required = [p.name for p in params if p.required]
  return {**fields, **({"required": required} if required else {})}


def schema() -> str:
  """The draft 2020-12 grammar of a NumPy spec; `apply` is absent because JSON holds no callable, so it is refused as an unknown key."""
  branches = []
  for name, method in METHOD_CATALOG.items():
    then = _fields(method.params)
    if method.cols_required:
      then["required"] = ["cols", *then.get("required", [])]
    branches.append({"if": {"properties": {"method": {"const": name}}}, "then": then})
  column = {
      "type": "object", "required": ["method"],
      "properties": {"method": {"enum": list(METHOD_CATALOG)}, **{p.name: _node(p) for p in COLUMN_PARAMS}},
      "allOf": branches, "unevaluatedProperties": False,
  }
  document = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "minProperties": 1,
              "additionalProperties": COLUMN, "$defs": {"column": column}}
  return json.dumps(document, indent=2) + "\n"


# path -> (function returning the text, marker-block name or None for a file the generator owns whole)
ARTIFACTS = {"rand_engine/randspec.schema.json": (schema, None)}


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
  drifted = []
  for path, (make, block) in ARTIFACTS.items():
    text, file = expected(path, make, block), ROOT / path
    if text is not None and (not file.is_file() or file.read_text(encoding="utf-8") != text):
      drifted.append(path)
      if not check:
        file.write_text(text, encoding="utf-8", newline="\n")
    elif text is None:
      drifted.append(path)
  if check:
    drifted and print("\n".join(drifted))
  return int(check and bool(drifted))


if __name__ == "__main__":
  raise SystemExit(main())
