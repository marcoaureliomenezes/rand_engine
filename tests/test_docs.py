import ast
import contextlib
import doctest
import importlib
import io
import inspect
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import is_typeddict

try:
  import tomllib as TEST_TOML
except ModuleNotFoundError:
  import tomli as TEST_TOML

import jsonschema
import pytest

from rand_engine.cli import CASES

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
REPO_BLOB = "https://github.com/marcoaureliomenezes/rand_engine/blob/"
GITFLOW = re.search(r"^gitflow: (.*)$", (ROOT / "specs" / "constitution.md").read_text(encoding="utf-8"), re.M)
assert GITFLOW is not None, "specs/constitution.md: no gitflow line"
PRINCIPAL = json.loads(GITFLOW.group(1))["principal"]
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^```((?:python|py)[^\n]*)\n(.*?)^```", re.M | re.S)


def python_blocks(path: Path) -> list[tuple[str, str]]:
  return [(info.strip(), body) for info, body in FENCE.findall(path.read_text(encoding="utf-8"))]


def run_python_blocks(doc: Path, tmp_path, monkeypatch) -> dict:
  """Run a documentation page's runnable blocks in their shared namespace."""
  monkeypatch.chdir(tmp_path)
  namespace = {"__name__": "__docs__"}
  for i, body in enumerate(body for info, body in python_blocks(doc) if info == "python"):
    exec(compile(body, f"{doc.name}[{i}]", "exec"), namespace)
  return namespace


SKILL = ROOT / "skills" / "rand-engine" / "SKILL.md"
RUNNABLE_SLUGS = {"test-data", "lake", "kafka", "databricks", "faker"}


def runnable_cases():
  return {slug: case for slug, case in CASES.items() if case.kind == "runnable"}


def agent_case():
  cases = [case for case in CASES.values() if case.kind == "agent"]
  assert len(cases) == 1
  return cases[0]


@pytest.mark.parametrize("doc", [*(pytest.param(p, id=p.relative_to(DOCS).as_posix()) for p in sorted(DOCS.glob("**/*.md"))),
                                 pytest.param(SKILL, id="SKILL.md"),
                                 pytest.param(ROOT / "rand_engine" / "cases" / "agent.md.txt", id="agent.md.txt")])
def test_doc_python_blocks_execute_in_order(doc, tmp_path, monkeypatch, request):
  """Every `python` block runs, in file order, in one namespace."""
  blocks = [body for info, body in python_blocks(doc) if info == "python"]
  if any("pyspark" in body for body in blocks):
    request.getfixturevalue("spark_session")  # the doc's getOrCreate() reuses it; skips where Spark cannot run
  run_python_blocks(doc, tmp_path, monkeypatch)


def test_no_run_is_only_the_kafka_producer():
  """`python no-run` only for a client outside the test dependencies (a Kafka producer)."""
  infos = {info for doc in DOCS.glob("*.md") for info, _ in python_blocks(doc)}
  assert infos <= {"python", "python no-run"}
  no_run = {(doc.name, body) for doc in DOCS.glob("*.md") for info, body in python_blocks(doc) if info == "python no-run"}
  assert {name for name, _ in no_run} == {"recipes.md"}
  assert all("from kafka import" in body for _, body in no_run)
  skill = python_blocks(SKILL)
  assert {info for info, _ in skill} <= {"python", "python no-run"}
  assert all("from pyspark" in body for info, body in skill if info == "python no-run")


def _table_rows(path: Path, headers: tuple[str, ...]) -> list[list[str]]:
  """Return cells from a documentation table with this exact semantic header."""
  heading = "| " + " | ".join(headers) + " |"
  match = re.search(rf"^{re.escape(heading)}\n\|[-| ]+\n((?:\|.*\n)+)", _text(path), re.M)
  assert match is not None, f"{path.name}: no table with header {heading}"
  return [[cell.strip() for cell in row.strip("|").split("|")] for row in match.group(1).splitlines()]


def skill_method_table() -> dict[str, str]:
  """Method name -> the Spark column's text, for every row of SKILL.md's method table."""
  rows = _table_rows(SKILL, ("Method", "Required parameters", "Optional parameters", "Column fields", "Produces", "Spark"))
  return {name: cells[-1] for cells in rows for name in re.findall(r"`(\w+)`", cells[0])}


def spark_outcome(spec) -> str:
  """How Spark validation treats a spec, in the table's vocabulary."""
  from rand_engine.validators.catalog import EXAMPLE_PARENTS
  from rand_engine.validators.spec_validator import check
  return "refused" if check({"c": dict(spec)}, "spark", EXAMPLE_PARENTS) else "yes"


def test_skill_method_table_spark_column_is_what_validation_does():
  """Each row's Spark cell (yes / refused) is the outcome of Spark validation of that method's catalog example."""
  from rand_engine.validators.catalog import METHOD_CATALOG
  claimed = skill_method_table()
  assert set(claimed.values()) <= {"yes", "refused"}
  actual = {name: spark_outcome(spec.example) for name, spec in METHOD_CATALOG.items()}
  assert {m: (claimed[m], actual[m]) for m in actual if claimed[m] != actual[m]} == {}

INCLUDE = re.compile(r'--8<-- "(rand_engine/cases/[a-z-]+\.py\.txt)"')


def _include_of(body: str):
  match = INCLUDE.fullmatch(body.strip())
  return match.group(1) if match else None


@pytest.mark.parametrize("slug", runnable_cases())
def test_tutorial_includes_its_case_file(slug):
  """Each tutorial holds one `python no-run` fence whose body is the snippet include of its own case file, which exists."""
  case = CASES[slug]
  assert case.resource == f"{slug}.py.txt"
  blocks = python_blocks(DOCS / "tutorials" / f"{slug}.md")
  assert [(info, _include_of(body)) for info, body in blocks if info == "python no-run"] == [
    ("python no-run", f"rand_engine/cases/{case.resource}")]
  assert (ROOT / f"rand_engine/cases/{case.resource}").is_file()


def test_tutorial_no_run_fences_are_only_case_includes():
  """A `no-run` fence under docs/tutorials/ is exactly one snippet-include line of an existing case file."""
  bodies = [body for doc in DOCS.glob("tutorials/*.md") for info, body in python_blocks(doc) if info == "python no-run"]
  assert [b for b in bodies if _include_of(b) is None or not (ROOT / _include_of(b)).is_file()] == []


def test_getting_started_maps_each_packaged_scaffold():
  """Getting started puts each CLI scaffold's command, file, run command, prerequisite, outcome and guide in one map."""
  rows = _table_rows(DOCS / "getting-started.md", ("Use case", "Command", "File", "Run", "Prerequisite", "Outcome", "Guide"))
  by_slug = {}
  for row in rows:
    slug = re.search(r"`([^`]+)`", row[0])
    assert slug is not None, f"getting-started.md: no backticked slug in row {row[0]!r}"
    by_slug[slug.group(1)] = row
  cases = runnable_cases()
  assert set(cases) == RUNNABLE_SLUGS
  assert set(by_slug) == set(cases)
  prerequisites = {
      "test-data": "rand-engine",
      "lake": "rand-engine",
      "kafka": "kafka-python",
      "databricks": "PySpark",
      "faker": "rand-engine[faker]",
  }
  for slug, row in by_slug.items():
    case = cases[slug]
    use_case, command, filename, run, prerequisite, outcome, guide = row
    assert f"`{slug}`" in use_case
    assert command == f"`rand-engine get-started {slug}`"
    assert case.filename == f"{slug}-example.py"
    assert filename == f"`{case.filename}`"
    assert run == f"`python {case.filename}`"
    assert prerequisites[slug] in prerequisite
    assert outcome
    assert LINK.findall(guide) == [f"tutorials/{slug}.md"]


def test_agent_context_is_linked_from_every_agent_onboarding_authority():
  """The optional context scaffold is discoverable separately from the five runnable tutorials."""
  case = agent_case()
  assert set(runnable_cases()) == RUNNABLE_SLUGS
  assert case.resource == "agent.md.txt"
  assert case.filename == "AGENTS.md"
  authorities = [README, DOCS / "getting-started.md", ROOT / "rand_engine" / "llms.txt", SKILL]
  for authority in authorities:
    text = _text(authority)
    assert "rand-engine get-started agent" in text
    assert "AGENTS.md" in text
  links = set(LINK.findall(_text(ROOT / "rand_engine" / "llms.txt")))
  assert f"{REPO_BLOB}{PRINCIPAL}/rand_engine/cases/{case.resource}" in links
  assert set(CASES) == RUNNABLE_SLUGS | {"agent"}


def printed_and_shown(path, tmp_path, monkeypatch) -> tuple[list, list]:
  """Run a page's `python` blocks in one namespace; per block, the `text` fence after it (or None) and what it printed."""
  monkeypatch.chdir(tmp_path)
  fences = re.findall(r"^```([^\n]*)\n(.*?)^```", path.read_text(encoding="utf-8"), re.M | re.S)
  namespace = {"__name__": f"__{path.stem.lower()}__"}
  printed, shown = [], []
  for k, (info, body) in enumerate(fences):
    if info != "python":
      continue
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
      exec(compile(body, f"{path.name}[{k}]", "exec"), namespace)
    printed.append(out.getvalue())
    shown.append(fences[k + 1][1] if k + 1 < len(fences) and fences[k + 1][0] == "text" else None)
  return shown, printed


def test_readme_python_blocks_execute_in_order(tmp_path, monkeypatch):
  """Every README `python` block runs, in order, in one namespace; only {python, python no-run} fences."""
  blocks = python_blocks(ROOT / "README.md")
  assert {info for info, _ in blocks} <= {"python", "python no-run"}
  shown, printed = printed_and_shown(ROOT / "README.md", tmp_path, monkeypatch)
  assert [t.removesuffix("\n") if t is not None else t for t in shown] == [o.removesuffix("\n") for o in printed]


@pytest.mark.parametrize("name", ["errors.md", "compatibility.md", "gallery.md", "keys.md", "recipes.md"])
def test_page_output_is_what_the_code_prints(name, tmp_path, monkeypatch):
  """Each block of the page that prints is followed by a `text` fence holding exactly that output."""
  shown, printed = printed_and_shown(DOCS / name, tmp_path, monkeypatch)
  pairs = [(t, o) for t, o in zip(shown, printed) if o]
  assert pairs
  assert [t.removesuffix("\n") if t is not None else t for t, _ in pairs] == [o.removesuffix("\n") for _, o in pairs]


@pytest.mark.parametrize("name", ["README.md", "rand_engine/llms.txt"])
def test_links_resolve(name):
  """No relative link (PyPI breaks them); a link into this repo targets the principal branch and a file that exists."""
  links = LINK.findall((ROOT / name).read_text(encoding="utf-8"))
  assert links
  assert [u for u in links if not u.startswith("https://")] == []
  repo = [u[len(REPO_BLOB):].split("#")[0].split("/", 1) for u in links if u.startswith(REPO_BLOB)]
  assert [b for b, _ in repo if b != PRINCIPAL] == []
  assert [p for _, p in repo if not (ROOT / p).is_file()] == []


def test_published_docs_name_no_release_candidate_version():
  """No release-candidate version string in what docs_site.py publishes: docs/ (data files too), README.md, llms.txt, skills/."""
  files = [p for top in (DOCS, ROOT / "skills") for p in top.rglob("*") if p.is_file()] + [ROOT / "README.md", ROOT / "rand_engine" / "llms.txt"]
  rc = re.compile(r"\d+\.\d+\.\d+rc\d+")
  hits = [f"{p.relative_to(ROOT)}:{n}" for p in files for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if rc.search(line)]
  assert hits == []


NEW_METHODS = {"exponential", "lognormal", "poisson", "zipf", "constant"}
MODIFIERS = {"null_rate", "anomaly_rate", "anomaly_values"}


def block_text(name: str) -> str:
  return "\n".join(body for info, body in python_blocks(DOCS / name) if info == "python")


def documented_specs(name, tmp_path, monkeypatch):
  """Run a doc's python blocks and return every (spec, refused) a generator was constructed with."""
  from rand_engine import DataGenerator
  from rand_engine.validators.exceptions import SpecValidationError
  seen = []
  setup, init = DataGenerator._setup, DataGenerator.__init__
  reached = []

  def record(self, spec, *args, **kwargs):
    reached.append(True)
    resolved = spec() if callable(spec) else spec
    try:
      setup(self, spec, *args, **kwargs)
    except SpecValidationError:
      seen.append((resolved, True))
      raise
    seen.append((resolved, False))

  def record_pre_setup(self, spec, *args, **kwargs):
    reached.clear()
    try:
      init(self, spec, *args, **kwargs)
    except SpecValidationError:
      if not reached:
        seen.append((spec, True))
      raise

  monkeypatch.setattr(DataGenerator, "_setup", record)
  monkeypatch.setattr(DataGenerator, "__init__", record_pre_setup)
  monkeypatch.chdir(tmp_path)
  namespace = {"__name__": "__docs__"}
  for i, body in enumerate(b for info, b in python_blocks(DOCS / name) if info == "python"):
    exec(compile(body, f"{name}[{i}]", "exec"), namespace)
  return seen


def test_skill_front_matter_names_the_skill_and_says_when_to_use_it():
  """SKILL.md opens with `---` front matter holding `name: rand-engine` and a description naming its triggers."""
  head = re.match(r"---\n(.*?)\n---\n", SKILL.read_text(encoding="utf-8"), re.S)
  assert head is not None, "SKILL.md: no front matter"
  fields = dict(re.findall(r"^(\w+):\s*(.+)$", head.group(1), re.M))
  assert fields["name"] == "rand-engine"
  assert "synthetic data" in fields["description"] and "RandSpec" in fields["description"]


def test_skill_blocks_build_relations_and_write_through_a_sink(tmp_path, monkeypatch):
  """The skill's executed blocks construct accepted specs, one with pk and one with fk, and leave a file written by a sink."""
  seen = documented_specs(SKILL, tmp_path, monkeypatch)
  methods = {c["method"] for spec, raised in seen if not raised for c in spec.values()}
  assert {"pk", "fk"} <= methods
  assert [p for p in tmp_path.rglob("*") if p.is_file()] != []


def test_data_generator_doc_runs_every_new_method_and_modifier(tmp_path, monkeypatch):
  """data-generator.md builds a generator with each 0.7.0 method and modifier (blocks run at light sizes)."""
  columns = [c for spec, _ in documented_specs("data-generator.md", tmp_path, monkeypatch) for c in spec.values()]
  assert NEW_METHODS - {c["method"] for c in columns} == set()
  assert MODIFIERS - {key for c in columns for key in c} == set()


def test_data_generator_doc_shows_modifier_and_negative_decimals_refusals(tmp_path, monkeypatch):
  """The guide's executed blocks refuse a modifier on pk and on a multi-column map, and negative decimals on exponential or lognormal."""
  refused = [c for spec, raised in documented_specs("data-generator.md", tmp_path, monkeypatch) if raised for c in spec.values()]
  modified = {c["method"] for c in refused if "null_rate" in c or "anomaly_rate" in c}
  assert "pk" in modified and modified & {"choice_map", "weighted_choice_map", "choice_levels"}
  assert {c["method"] for c in refused if c.get("decimals", 0) < 0} & {"exponential", "lognormal"}


def test_spark_doc_runs_the_refusal_of_new_methods():
  """spark-generator.md shows (in an executed block) SparkGenerator refusing a 0.7.0 method and pointing at DataGenerator."""
  code = block_text("spark-generator.md")
  assert "SpecValidationError" in code and "DataGenerator" in code
  assert any(method in code for method in NEW_METHODS - {"constant"})


def test_spark_method_inventory_matches_live_validation():
  """The human Spark table records every catalog method's current validation outcome."""
  from rand_engine.validators.catalog import METHOD_CATALOG

  match = re.search(
      r"^\| Method \| Spark \|\n\|[-| ]+\n((?:\|.*\n)+)",
      _text(DOCS / "spark-generator.md"),
      re.M,
  )
  assert match is not None, "spark-generator.md: no Method | Spark table"
  table = match.group(1)
  rows = {
      method: cells[-1]
      for row in table.splitlines()
      for cells in [[cell.strip() for cell in row.strip("|").split("|")]]
      for method in re.findall(r"`(\w+)`", cells[0])
  }
  assert set(rows) == set(METHOD_CATALOG)
  assert {name: (rows[name], spark_outcome(spec.example)) for name, spec in METHOD_CATALOG.items()
          if rows[name] != spark_outcome(spec.example)} == {}


def documented_spark_specs(name, tmp_path, monkeypatch):
  """Run a guide and return each Spark spec with whether construction refused it."""
  from rand_engine import SparkGenerator
  from rand_engine.validators.exceptions import SpecValidationError

  seen = []
  init = SparkGenerator.__init__

  def record(self, spark, functions, spec, *args, **kwargs):
    try:
      init(self, spark, functions, spec, *args, **kwargs)
    except SpecValidationError:
      seen.append((spec, True))
      raise
    seen.append((spec, False))

  monkeypatch.setattr(SparkGenerator, "__init__", record)
  run_python_blocks(DOCS / name, tmp_path, monkeypatch)
  return seen


def test_data_generator_doc_executes_digit_string_boundaries(tmp_path, monkeypatch):
  """The pandas guide executes both accepted and refused digit_string lengths."""
  outcomes = {
      column["length"]: refused
      for spec, refused in documented_specs("data-generator.md", tmp_path, monkeypatch)
      for column in spec.values()
      if column["method"] == "digit_string"
  }
  assert {length: outcomes.get(length) for length in (1, 18, 0, 19)} == {
      1: False, 18: False, 0: True, 19: True,
  }


def test_spark_doc_executes_integer_boundaries(tmp_path, monkeypatch, spark_session):
  """The Spark guide executes its exact digit, carrier and width partitions."""
  outcomes = [
      (column, refused)
      for spec, refused in documented_spark_specs("spark-generator.md", tmp_path, monkeypatch)
      for column in spec.values()
  ]
  assert {
      (column["method"], tuple(sorted((k, v) for k, v in column.items() if k != "method"))): refused
      for column, refused in outcomes
      if column["method"] == "digit_string"
  }.items() >= {
      ("digit_string", (("length", 15),)): False,
      ("digit_string", (("length", 16),)): True,
  }.items()
  integers = [(column, refused) for column, refused in outcomes if column["method"] == "integer"]
  assert any(column.get("int_type") == "uint64" and refused for column, refused in integers)
  assert any(
      column.get("int_type") == "int64"
      and column.get("max", 0) - column.get("min", 0) + 1 > 2**53
      and refused
      for column, refused in integers
  )


def test_spark_doc_refuses_the_four_correlated_methods(tmp_path, monkeypatch, spark_session):
  """The Spark guide's executed block shows SparkGenerator refusing each correlated method."""
  refused = {
      column["method"]
      for spec, raised in documented_spark_specs("spark-generator.md", tmp_path, monkeypatch)
      if raised
      for column in spec.values()
  }
  assert refused >= {"choice_map", "choice_levels", "weighted_choice_map", "compose"}


def test_no_doc_promises_null_columns_for_correlated_methods():
  """The published surface holds no "NULL + warning" outcome for any method."""
  files = [p for top in (DOCS, ROOT / "skills") for p in top.rglob("*") if p.is_file()] + [ROOT / "README.md", ROOT / "rand_engine" / "llms.txt"]
  assert [str(p.relative_to(ROOT)) for p in files if "NULL + warning" in p.read_text(encoding="utf-8", errors="ignore")] == []


def documented_builder_calls(tmp_path, monkeypatch):
  """Run recipe blocks while recording the builder outputs and refusal partitions they show."""
  from rand_engine import RandSpecs
  from rand_engine.validators.exceptions import RandEngineError, SpecValidationError

  calls = []
  faker_pool, from_schema = RandSpecs.faker_pool, RandSpecs.from_schema

  def record_faker(*args, **kwargs):
    try:
      result = faker_pool(*args, **kwargs)
    except RandEngineError as error:
      calls.append(("faker_pool", args, kwargs, type(error)))
      raise
    calls.append(("faker_pool", args, kwargs, result))
    return result

  def record_schema(*args, **kwargs):
    try:
      result = from_schema(*args, **kwargs)
    except SpecValidationError as error:
      calls.append(("from_schema", args, kwargs, type(error)))
      raise
    calls.append(("from_schema", args, kwargs, result))
    return result

  monkeypatch.setattr(RandSpecs, "faker_pool", record_faker)
  monkeypatch.setattr(RandSpecs, "from_schema", record_schema)
  run_python_blocks(DOCS / "recipes.md", tmp_path, monkeypatch)
  return calls


def test_recipes_execute_builder_defaults_overrides_and_refusals(tmp_path, monkeypatch):
  """Recipes exercise the real builder recipes, override modes and error partitions."""
  import pyarrow as pa
  from rand_engine.validators.exceptions import RandEngineError, SpecValidationError

  calls = documented_builder_calls(tmp_path, monkeypatch)
  faker = [entry for entry in calls if entry[0] == "faker_pool"]
  assert any(isinstance(entry[-1], dict) and entry[-1]["method"] == "choice" for entry in faker)
  assert any(entry[-1] is RandEngineError for entry in faker)
  schemas = [entry for entry in calls if entry[0] == "from_schema"]
  families = {
      name
      for _, args, _, result in schemas
      if isinstance(result, dict)
      for field in args[0]
      for name, predicate in {
          "boolean": pa.types.is_boolean,
          "integer": pa.types.is_integer,
          "floating": pa.types.is_floating,
          "string": lambda value: pa.types.is_string(value) or pa.types.is_large_string(value),
          "date": pa.types.is_date,
          "timestamp": lambda value: pa.types.is_timestamp(value) and value.tz is None,
          "null": pa.types.is_null,
      }.items()
      if predicate(field.type)
  }
  assert families == {"boolean", "integer", "floating", "string", "date", "timestamp", "null"}
  overrides = [
      (entry[2]["overrides"], entry[-1])
      for entry in schemas
      if isinstance(entry[-1], dict) and entry[2].get("overrides")
  ]
  assert any(
      "method" not in override
      and set(override) < set(result[name])
      and all(result[name][key] == value for key, value in override.items())
      for values, result in overrides
      for name, override in values.items()
  )
  assert any(
      "method" in override and result[name] == override
      for values, result in overrides
      for name, override in values.items()
  )
  assert any(entry[-1] is SpecValidationError for entry in schemas)


def test_recipes_render_the_current_common_and_advanced_factory_surfaces():
  """The recipe reference renders both supported factory families from their defining classes."""
  from rand_engine.examples import AdvancedRandSpecs, CommonRandSpecs

  factories = lambda cls: {
      name for name, member in inspect.getmembers(cls)
      if not name.startswith("_") and callable(member)
  }
  common = factories(CommonRandSpecs) - {"faker_pool", "from_schema"}
  advanced = factories(AdvancedRandSpecs)
  assert len(common) == len(advanced) == 10
  assert set(_directives(DOCS / "recipes.md")) >= {
      f"{CommonRandSpecs.__module__}.{CommonRandSpecs.__qualname__}",
      f"{AdvancedRandSpecs.__module__}.{AdvancedRandSpecs.__qualname__}",
  }


@pytest.mark.parametrize("relative_staging", [False, True], ids=["absolute-staging", "relative-staging"])
def test_writing_doc_runs_row_batches_and_append(tmp_path, monkeypatch, relative_staging):
  """writing-files.md executes maxRowsPerBatch and mode("append") (new parts beside the old ones)."""
  from rand_engine.file_handlers._writer_batch import FileBatchWriter
  from rand_engine.file_handlers._writer_stream import FileStreamWriter

  code = block_text("writing-files.md")
  assert "maxRowsPerBatch" in code and 'mode("append")' in code

  batch, stream, stream_attempts, staged = [], [], [], []
  save, start, stage_files = FileBatchWriter.save, FileStreamWriter.start, FileBatchWriter._stage_files
  mkdtemp = tempfile.mkdtemp

  def return_requested_staging_shape(*args, **kwargs):
    staging = mkdtemp(*args, **kwargs)
    return os.path.relpath(staging) if relative_staging else str(Path(staging).resolve())

  def record_save(self, path):
    batch.append((self._write_format, self._write_mode, dict(self._write_options), Path(path)))
    return save(self, path)

  def record_start(self, path):
    stream_attempts.append((self._write_format, self._write_mode, self._freq, dict(self._write_options)))
    result = start(self, path)
    stream.append((self._write_format, self._write_mode, self._freq, dict(self._write_options)))
    return result

  def record_stage(self, staging, *args, **kwargs):
    staged.append(staging.resolve())
    return stage_files(self, staging, *args, **kwargs)

  monkeypatch.setattr(FileBatchWriter, "save", record_save)
  monkeypatch.setattr(FileStreamWriter, "start", record_start)
  monkeypatch.setattr(FileBatchWriter, "_stage_files", record_stage)
  monkeypatch.setattr(tempfile, "mkdtemp", return_requested_staging_shape)
  run_python_blocks(DOCS / "writing-files.md", tmp_path, monkeypatch)

  assert {format for format, _, _, _ in batch} == {"csv", "json", "parquet", "sqlite"}
  assert {mode for _, mode, _, _ in batch} == {"append", "overwrite"}
  assert any(not options for _, mode, options, _ in batch if mode == "overwrite")
  assert {options.get("numFiles") for _, _, options, _ in batch if "numFiles" in options} == {2, 3, 4}
  assert any(options.get("maxRowsPerBatch") == 100 for _, _, options, _ in batch)
  assert stream == [("json", "overwrite", 0.1, {"timeout": 0.3})]
  assert any(format == "sqlite" for format, _, _, _ in stream_attempts)
  assert staged and all(path.parent == tmp_path / "out" and path.name.endswith(".staging") for path in staged)
  assert not [path for path in staged if path.exists()]
  assert len(list((tmp_path / "out" / "clients_json").iterdir())) == 4
  assert len(list((tmp_path / "out" / "log").iterdir())) == 4
  assert len(list((tmp_path / "out" / "stream").iterdir())) >= 2
  sqlite_outputs = [(options, tmp_path / path) for format, _, options, path in batch if format == "sqlite"]
  assert sqlite_outputs
  for options, path in sqlite_outputs:
    with sqlite3.connect(path) as database:
      table = options["table"].replace('"', '""')
      assert database.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] > 0


def _writer_option_table() -> dict[str, str]:
  """The writing guide's format and writer option rows."""
  text = _text(DOCS / "writing-files.md")
  match = re.search(r"^\| Format \| Options \|\n\|[-| ]+\n((?:\|.*\n)+)", text, re.M)
  assert match is not None, "writing-files.md: no Format | Options table"
  table = match.group(1)
  return {cells[0].replace("`", ""): cells[1] for row in table.splitlines()
          for cells in [[cell.strip() for cell in row.strip("|").split("|")]]}


def test_writing_doc_inventory_matches_the_accepted_writer_options():
  """The writer guide lists every accepted format option, including defaults and codecs."""
  rows = _writer_option_table()
  from rand_engine.file_handlers.file_handler import _SESSIONS
  files = set(_SESSIONS)
  assert set(rows) == files | {"sqlite", "write (batch)", "writeStream"}
  assert "sep" in rows["csv"] and {"gzip", "bz2", "xz", "zip"} <= set(re.findall(r"`(gzip|bz2|xz|zip)`", rows["csv"]))
  assert {"compression", "snappy", "gzip", "zstd", "brotli", "lz4"} <= set(re.findall(r"`(\w+)`", rows["parquet"]))
  assert {"force_ascii", "orient"} <= {name for name in ("force_ascii", "orient") if name in rows["json"]}
  assert "indent" not in rows["json"]
  assert {"gzip", "bz2", "xz", "zip"} <= set(re.findall(r"`(gzip|bz2|xz|zip)`", rows["json"]))
  assert "numFiles" in rows["write (batch)"] and "maxRowsPerBatch" in rows["write (batch)"]
  assert "timeout" in rows["writeStream"]
  assert {"table", "overwrite", "append"} <= set(re.findall(r"`(\w+)`", rows["sqlite"]))
  assert "numFiles" not in rows["sqlite"] and "maxRowsPerBatch" not in rows["sqlite"]


def test_key_guides_execute_the_event_time_fk_mapping_and_zero_eligible_refusal(tmp_path, monkeypatch):
  """The human and agent key examples execute valid and zero-eligible event-time foreign keys."""
  required = {"born_before", "parent_start", "parent_rate", "child_start", "child_rate"}
  for guide in (DOCS / "keys.md", SKILL):
    guide_tmp = tmp_path / guide.stem
    guide_tmp.mkdir()
    namespace = run_python_blocks(guide, guide_tmp, monkeypatch)
    bound = namespace["event_time_born_before"]
    assert set(bound) == required - {"born_before"}
    assert all(type(value) in {int, float} for value in bound.values())
    assert namespace["event_time_orders"]["customer_id"].isin(
        namespace["event_time_parents"]["customer_id"]
    ).all()
    assert namespace["event_time_zero_eligible"] is True


def test_stream_guidance_executes_scalar_and_nested_records(tmp_path, monkeypatch):
  """The stream guide exposes real scalar and nested-value records from its examples."""
  namespace = run_python_blocks(DOCS / "data-generator.md", tmp_path, monkeypatch)
  assert namespace["scalar_records"] and namespace["nested_records"]
  assert all(isinstance(record, dict) for record in namespace["scalar_records"])
  assert any(any(isinstance(value, (dict, list, tuple)) for value in record.values())
             for record in namespace["nested_records"])


def test_why_page_is_sourced_and_links_the_benchmark_page():
  """The Why page cites primary sources, links the measured page, and is in the navigation and llms.txt."""
  page = DOCS / "why.md"
  text = _text(page)
  urls = set(re.findall(r"https://[^)\s]+", text))
  assert {
      "https://faker.readthedocs.io/en/stable/",
      "https://github.com/databrickslabs/dbldatagen",
      "https://databrickslabs.github.io/dbldatagen/public_docs/reference/api/dbldatagen.data_generator.html",
  } <= urls
  links = LINK.findall(text)
  assert "benchmark.md" in links
  nav = _text(ROOT / "mkdocs.yml")
  llms = _text(ROOT / "rand_engine" / "llms.txt")
  assert "why.md" in nav
  assert f"{SITE}why/" in llms


def test_recipes_run_the_helpers():
  """recipes.md builds specs with RandSpecs.faker_pool and RandSpecs.from_schema."""
  code = block_text("recipes.md")
  assert "faker_pool(" in code and "from_schema(" in code


@pytest.mark.parametrize("token", ["exponential", "lognormal", "poisson", "zipf", "constant", "null_rate", "anomaly_rate",
                                   "maxRowsPerBatch", "splitable", "faker_pool", "from_schema"])
def test_changelog_0_7_0_lists_the_new_surface_and_migration(token):
  """the 0.7.0 section names each addition and the legacy key migration."""
  text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
  section = text.split("## [0.7.0]", 1)[1].split("\n## [", 1)[0]
  assert token in section


def _public(cls, names):
  return [(n, m) for n, m in inspect.getmembers(cls)
          if (n in names if names is not None else not n.startswith("_")) and (callable(m) or isinstance(m, property))]


def _returns_value(func) -> bool:
  func = func.fget if isinstance(func, property) else func
  tree = ast.parse(textwrap.dedent(inspect.getsource(func))).body[0]
  stack = list(tree.body)
  while stack:
    node = stack.pop()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
      continue
    if isinstance(node, (ast.Yield, ast.YieldFrom)) or (isinstance(node, ast.Return) and node.value is not None):
      return True
    stack.extend(ast.iter_child_nodes(node))
  return False


def _gaps(cls, names=None) -> list[str]:
  cls_doc = inspect.getdoc(cls) or ""
  gaps = [] if cls_doc.strip() else [f"{cls.__name__}: no summary"]
  if not re.search(r"^Examples\n-{3,}$", cls_doc, re.M):
    gaps.append(f"{cls.__name__}: no Examples section")
  for name, func in _public(cls, names):
    who, doc = f"{cls.__name__}.{name}", inspect.getdoc(func) or ""
    has = lambda section: re.search(rf"^{section}\n-{{3,}}$", doc, re.M)
    prop = isinstance(func, property)
    if not doc.strip():
      gaps.append(f"{who}: no summary")
    if not prop and not has("Examples"):
      gaps.append(f"{who}: no Examples section")
    if not prop and [p for p in inspect.signature(func).parameters if p not in ("self", "cls")] and not has("Parameters"):
      gaps.append(f"{who}: no Parameters section")
    if _returns_value(func) and not (has("Returns") or has("Yields")):
      gaps.append(f"{who}: no Returns section")
  return gaps


_EXCEPTIONS = ["RandEngineError", "SpecValidationError", "ColumnGenerationError", "TransformerError"]


def _surface():
  from rand_engine import DataGenerator, RandSpecs, SparkGenerator
  from rand_engine.file_handlers._writer_batch import FileBatchWriter
  from rand_engine.file_handlers._writer_stream import FileStreamWriter
  from rand_engine.file_handlers.writer import FileWriter
  from rand_engine.validators import exceptions as exc
  return {
    "DataGenerator": (DataGenerator, None),
    "SparkGenerator": (SparkGenerator, None),
    "FileWriter": (FileWriter, {"mode", "format", "option", "options"}),
    "FileBatchWriter": (FileBatchWriter, {"save"}),
    "FileStreamWriter": (FileStreamWriter, {"trigger", "start"}),
    "RandSpecs": (RandSpecs, None),
    **{n: (getattr(exc, n), {m for m in vars(getattr(exc, n)) if not m.startswith("_")}) for n in _EXCEPTIONS},
  }


@pytest.mark.parametrize("name", ["DataGenerator", "SparkGenerator", "FileWriter", "FileBatchWriter", "FileStreamWriter", "RandSpecs", *_EXCEPTIONS])
def test_public_callables_carry_numpydoc(name):
  """Every public class, callable and property has a summary; callables and classes an Examples section; Parameters/Returns as they apply."""
  cls, names = _surface()[name]
  assert _gaps(cls, names) == []


@pytest.mark.parametrize("module", [
  "rand_engine.main.data_generator",
  "rand_engine.main.spark_generator",
  "rand_engine.file_handlers.writer",
  "rand_engine.file_handlers._writer_batch",
  "rand_engine.file_handlers._writer_stream",
  "rand_engine.examples.common_rand_specs",
  "rand_engine.validators.exceptions",
])
def test_module_docstring_examples_run(module, tmp_path, monkeypatch):
  """The module has examples; they run under a temporary directory, size at most 10^4 rows, and Spark ones are +SKIP."""
  tests = [t for t in doctest.DocTestFinder().find(importlib.import_module(module)) if t.examples]
  examples = [e for t in tests for e in t.examples]
  assert examples
  assert [e.source for e in examples if "spark" in e.source.lower() and doctest.SKIP not in e.options] == []
  assert [n for e in examples for n in re.findall(r"\.size\((\d[\d_]*)\)", e.source) if int(n.replace("_", "")) > 10_000] == []
  monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))  # examples' mkdtemp dirs land under tmp_path, which pytest cleans
  cwd = tmp_path / "cwd"
  cwd.mkdir()
  monkeypatch.chdir(cwd)
  runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE)
  report = io.StringIO()
  for t in tests:
    runner.run(t, out=report.write)
  assert runner.failures == 0, report.getvalue()
  assert sorted(p.name for p in cwd.iterdir()) == []  # examples write only inside a directory they create themselves


def test_reference_directive_names_the_canonical_documented_object():
  """reference.md's `:::` directives are exactly the defining paths of the `rand_engine.__all__` objects, each with a docstring."""
  import rand_engine
  exports = {n: getattr(rand_engine, n) for n in rand_engine.__all__}
  objs = [o for o in exports.values() if inspect.isclass(o) or inspect.isfunction(o)]
  assert sorted(n for n, o in exports.items() if o not in objs) == ["RandSpec"]
  directives = re.findall(r"^::: (\S+)\s*$", (DOCS / "reference.md").read_text(encoding="utf-8"), re.M)
  assert sorted(directives) == sorted(f"{o.__module__}.{o.__qualname__}" for o in objs)
  assert [o for o in objs if not inspect.getdoc(o)] == []


def _directives(path: Path) -> list[str]:
  return re.findall(r"^::: (\S+)\s*$", path.read_text(encoding="utf-8"), re.M)


def _writer_reference_surface():
  from rand_engine.file_handlers._writer_batch import FileBatchWriter
  from rand_engine.file_handlers._writer_stream import FileStreamWriter
  from rand_engine.file_handlers.writer import FileWriter
  classes = (FileWriter, FileBatchWriter, FileStreamWriter)
  return {
    f"{cls.__module__}.{cls.__qualname__}": {
      name for name, member in inspect.getmembers(cls)
      if not name.startswith("_") and callable(member)
    }
    for cls in classes
  }


def test_returned_writer_reference_resolves_the_live_class_and_callable_inventory():
  """The writing guide renders the classes returned by write and writeStream, with their chain and terminal calls."""
  expected = {
    "rand_engine.file_handlers.writer.FileWriter": {"format", "mode", "option", "options"},
    "rand_engine.file_handlers._writer_batch.FileBatchWriter": {"format", "mode", "option", "options", "save"},
    "rand_engine.file_handlers._writer_stream.FileStreamWriter": {"format", "mode", "option", "options", "trigger", "start"},
  }
  assert _writer_reference_surface() == expected
  assert _directives(DOCS / "writing-files.md") == list(expected)


def test_error_reference_resolves_the_caller_facing_family():
  """The error reference renders every library exception a caller can catch, including its common base."""
  from rand_engine.validators import exceptions
  expected = [
    exceptions.RandEngineError,
    exceptions.SpecValidationError,
    exceptions.ColumnGenerationError,
    exceptions.TransformerError,
  ]
  assert all(issubclass(error, exceptions.RandEngineError) for error in expected)
  assert _directives(DOCS / "errors.md") == [f"{error.__module__}.{error.__qualname__}" for error in expected]


def test_the_retired_public_names_are_gone():
  """The raw frame factory and the unraised writer error are no longer public, in code or in the error page."""
  from rand_engine import DataGenerator
  from rand_engine.validators import exceptions

  page = (DOCS / "errors.md").read_text(encoding="utf-8")
  assert not hasattr(DataGenerator, "wrapped_df_generator")
  assert not hasattr(exceptions, "FileWriterError")
  assert "wrapped_df_generator" not in page and "FileWriterError" not in page


def test_reference_navigation_exposes_the_main_writer_and_error_destinations():
  """The docs navigation links to the main API and to separate returned-writer and error references."""
  nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
  assert [path for path in ("reference.md", "writing-files.md", "errors.md") if path not in nav] == []
  reference = re.search(r"^  - Reference:\n((?:^      - .+\n)+)", nav, re.M)
  assert reference is not None, "mkdocs.yml: no Reference nav block"
  children = re.findall(r"^      - (.*): (.*)$", reference.group(1), re.M)
  assert children == [
    ("Main API", "reference.md"),
    ("Methods", "methods.md"),
    ("Returned writers", "writing-files.md"),
    ("Errors", "errors.md"),
    ("Stability", "stability.md"),
  ]


@pytest.mark.parametrize("name", ["README.md", "docs/data-generator.md", "docs/keys.md", "docs/recipes.md",
                                  "docs/spark-generator.md", "docs/writing-files.md"])
def test_a_page_whose_examples_build_on_each_other_says_so_before_the_first_one(name):
  """A page with a block that needs an earlier one says, above its first block, to run them in order."""
  text = (ROOT / name).read_text(encoding="utf-8")
  assert "The examples on this page build on each other: run them in order." in text.split("\n```python", 1)[0]


def _section(path: Path, heading: str) -> str:
  match = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.M | re.S)
  assert match is not None, f"{path.name}: no '## {heading}' section"
  return match.group(1)


def test_stability_page_names_exactly_the_public_names_and_the_error_codes():
  """stability.md lists each name of `rand_engine.__all__`, `RandEngineError` among them, and each spec error code."""
  import rand_engine
  from rand_engine.validators.spec_validator import CODES

  page = DOCS / "stability.md"
  names = re.findall(r"^- `(\w+)`", _section(page, "Public names"), re.M)
  assert "RandEngineError" in names
  assert sorted(names) == sorted(rand_engine.__all__)
  assert sorted(re.findall(r"`(\w+)`", _section(page, "Error codes"))) == sorted(CODES)


def test_stability_page_names_every_spec_type_of_the_types_module():
  """stability.md lists each typed dictionary of `rand_engine.randspec_types`, and no other name."""
  from rand_engine import randspec_types

  names = re.findall(r"^- `(\w+)`$", _section(DOCS / "stability.md", "Spec types"), re.M)
  assert sorted(names) == sorted(name for name, value in vars(randspec_types).items() if is_typeddict(value))


def test_llms_names_the_ready_templates_and_links_the_stability_page():
  """llms.txt names the two ready-made specs an agent can run at once, and links the stability page."""
  text = (ROOT / "rand_engine" / "llms.txt").read_text(encoding="utf-8")
  assert "RandSpecs.customers()" in text and "RandSpecs.orders()" in text
  assert f"{SITE}stability/" in LINK.findall(text)


def test_llms_ready_made_block_runs(tmp_path, monkeypatch):
  """The indented code of llms.txt's ready-made section runs as written and draws a Faker pool."""
  monkeypatch.chdir(tmp_path)
  section = _section(ROOT / "rand_engine" / "llms.txt", "Ready-made specs")
  code = "\n".join(line[4:] for line in section.splitlines() if line.startswith("    "))
  namespace: dict = {}
  exec(compile(code, "llms.txt", "exec"), namespace)
  assert len(namespace["people"]) == 100


def test_methods_page_has_one_section_per_catalog_method():
  """methods.md holds one `## `name`` section per catalog method, in catalog order."""
  from rand_engine.validators.catalog import METHOD_CATALOG

  headings = re.findall(r"^## `(\w+)`$", (DOCS / "methods.md").read_text(encoding="utf-8"), re.M)
  assert headings == list(METHOD_CATALOG)


PUBLISHED_URLS = ["", "1_DATA_GENERATOR/", "2_SPARK_GENERATOR/", "3_WRITING_FILES/", "4_CONSTRAINTS/", "5_RECIPES/",
                  "BENCHMARKS/", "comparison/", "compatibility/", "errors/", "explanation/", "getting-started/",
                  "reference/", "tutorials/databricks/", "tutorials/faker/", "tutorials/kafka/", "tutorials/lake/",
                  "tutorials/test-data/"]
RENAMED = {"1_DATA_GENERATOR": "data-generator", "2_SPARK_GENERATOR": "spark-generator", "3_WRITING_FILES": "writing-files",
           "4_CONSTRAINTS": "keys", "5_RECIPES": "recipes", "comparison": "why", "BENCHMARKS": "benchmark"}


def test_every_published_url_still_answers():
  """Each URL the site has published is the Home, a page of docs/ or a redirect whose target is a page of docs/."""
  nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
  block = re.search(r"^      redirect_maps:\n((?:^        \S+: \S+\n)+)", nav, re.M)
  assert block is not None, "mkdocs.yml: no redirect_maps"
  redirects = dict(re.findall(r"^        (\S+): (\S+)$", block.group(1), re.M))
  pages = [url.removesuffix("/") + ".md" for url in PUBLISHED_URLS if url]
  assert [page for page in pages if not (DOCS / page).is_file() and page not in redirects] == []
  assert [target for target in redirects.values() if not (DOCS / target).is_file()] == []


def test_docs_preparation_serves_every_renamed_page_under_its_old_raw_name(tmp_path):
  """The published raw files hold, under each old name, the text of the page that replaced it."""
  _, public_root = _prepare_docs(tmp_path)
  served = public_root / "docs"
  assert [old for old, new in RENAMED.items()
          if not (served / f"{old}.md").is_file() or (served / f"{old}.md").read_bytes() != (DOCS / f"{new}.md").read_bytes()] == []


def test_docs_preparation_serves_the_benchmark_json_under_both_old_raw_names(tmp_path):
  """The benchmark JSON is served at the root and under docs/ by its old raw name."""
  _, public_root = _prepare_docs(tmp_path)
  record = (DOCS / "benchmark.json").read_bytes()
  assert (public_root / "benchmarks.json").read_bytes() == record
  assert (public_root / "docs" / "benchmarks.json").read_bytes() == record


def test_docstrings_of_this_file_carry_no_ac_id():
  """No docstring in this file names an acceptance-criterion id."""
  tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
  docs = [ast.get_docstring(n) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))]
  assert [d for d in docs if d and re.search(r"AC[0-9]", d)] == []


SITE = "https://marcoaureliomenezes.github.io/rand_engine/"
README = ROOT / "README.md"
ISO = r"\d{4}-\d{2}-\d{2}"


def _text(path: Path) -> str:
  return path.read_text(encoding="utf-8")


def _readme_landing():
  text = _text(README)
  title_match = re.search(r"^# .*$", text, re.M)
  assert title_match is not None, "README.md: no '# ' title line"
  title = title_match.end()
  pitch_match = re.search(r"^(?!\s*$)(?!#)(?!\[?!\[).+$", text[title:], re.M)
  assert pitch_match is not None, "README.md: no pitch line after the title"
  pitch = pitch_match.start() + title
  at = lambda pattern: (m.start() if (m := re.search(pattern, text, re.M | re.I)) else -1)
  runs = [m.start() for m in re.finditer(r"^```python\s*$", text, re.M)] + [-1] * 3
  order = [("pitch", pitch), ("badges", at(r"img\.shields\.io")), ("install", at(r"^pip install rand-engine\b")),
           *[(f"example {n}", runs[n - 1]) for n in (1, 2, 3)], ("which tool", at(r"^\|\s*Tool\s*\|")),
           ("cases", at(r"^## .*get-started")), ("docs link", text.rfind(SITE))]
  assert min(pos for _, pos in order) >= 0
  assert [name for name, pos in sorted(order, key=lambda o: o[1])] == [name for name, _ in order]
  assert not re.search(r"\d|\]\(|https?:", text[pitch:].split("\n", 1)[0])
  badges = set(re.findall(r"https://img\.shields\.io/(pypi/v|pypi/pyversions|pypi/l|github/actions)/", text))
  assert badges == {"pypi/v", "pypi/pyversions", "pypi/l", "github/actions"}
  assert [slug for slug in CASES if f"`{slug}`" not in text[order[-2][1]:]] == []
  assert SITE in text and "skills/rand-engine/SKILL.md" in text
  assert "derived-from" not in text
  assert re.findall(r"^\|\s*Method\s*\|", text, re.M) == []


def _pip_installs():
  """Every `pip install` target in README, docs pages and SKILL.md that is not the third-party Kafka client."""
  extras = set(TEST_TOML.loads(_text(ROOT / "pyproject.toml")).get("project", {}).get("optional-dependencies", {}))
  docs = [README, SKILL, *DOCS.glob("**/*.md")]
  found = [(p.name, m) for p in docs for m in re.findall(r"pip install (.+?)(?:`|\s{2,}#|$)", _text(p), re.M)]
  bad = [(n, m) for n, m in found if m.strip() != "kafka-python"
         and not re.fullmatch(rf'"?rand-engine(\[({"|".join(extras)})\])?"?', m.strip())]
  assert bad == []


def _changelog():
  text = _text(ROOT / "CHANGELOG.md")
  headers = re.findall(r"^## \[(\d+\.\d+\.\d+)\](.*)$", text, re.M)
  assert [rest for v, rest in headers if v == "0.8.0"] == [" - 2026-10-18"]
  assert "## [0.8.2]" not in text
  assert text.count("## [Unreleased]") == 1
  assert text.index("## [Unreleased]") < text.index(f"## [{headers[0][0]}]")
  assert [v for v, rest in headers if v != "0.8.0" and not re.fullmatch(rf" - {ISO}", rest)] == []
  assert "## [0.7.0] - 2026-10-14" in text
  match = re.search(r"^## \[0\.8\.0\] - 2026-10-18\n(.*?)(?=^## \[)", text, re.M | re.S)
  assert match is not None, "CHANGELOG.md: no 0.8.0 section"
  section = match.group(1)
  added, fixed = (re.search(rf"^### {h}\n(.*?)(?=^###|\Z)", section, re.M | re.S) for h in ("Added", "Fixed"))
  assert added is not None, "CHANGELOG.md: 0.8.0 section has no ### Added"
  assert fixed is not None, "CHANGELOG.md: 0.8.0 section has no ### Fixed"
  assert 'pip install "rand-engine[faker]"' in added.group(1)


def _llms():
  text = _text(ROOT / "rand_engine" / "llms.txt")
  links = LINK.findall(text)
  pages = [u[len(SITE):] for u in links if u.startswith(SITE)]
  assert pages and [u for u in links if u.startswith(REPO_BLOB) and "/docs/" in u] == []
  assert [p for p in pages if not (DOCS / (p.removesuffix("/").removesuffix(".md") or "index")).with_suffix(".md").is_file()] == []
  assert f"{REPO_BLOB}{PRINCIPAL}/skills/rand-engine/SKILL.md" in links
  cases = runnable_cases()
  assert set(cases) == RUNNABLE_SLUGS
  assert [slug for slug, case in cases.items()
          if f"{REPO_BLOB}{PRINCIPAL}/rand_engine/cases/{case.resource}" not in links] == []
  assert f"{REPO_BLOB}{PRINCIPAL}/rand_engine/cases/{agent_case().resource}" in links


def test_llms_points_agents_at_the_api_writer_error_builder_domain_and_case_destinations():
  """llms.txt advertises rendered destinations for each discovery route and every runnable case file."""
  links = set(LINK.findall(_text(ROOT / "rand_engine" / "llms.txt")))
  assert {
      f"{SITE}reference/",
      f"{SITE}writing-files/",
      f"{SITE}errors/",
      f"{SITE}recipes/",
      f"{SITE}data-generator/",
      f"{SITE}spark-generator/",
  } <= links
  cases = runnable_cases()
  assert set(cases) == RUNNABLE_SLUGS
  assert {f"{REPO_BLOB}{PRINCIPAL}/rand_engine/cases/{case.resource}" for case in cases.values()} <= links
  assert f"{REPO_BLOB}{PRINCIPAL}/rand_engine/cases/{agent_case().resource}" in links


@pytest.mark.parametrize("check", [
  pytest.param(_readme_landing, id="README.md"),
  pytest.param(_pip_installs, id="pip-install"),
  pytest.param(_changelog, id="CHANGELOG.md"),
  pytest.param(_llms, id="llms.txt"),
])
def test_landing_contract(check):
  """Each landing file (README, install lines, CHANGELOG, llms.txt) meets its release contract."""
  check()


REPO_MASTER = f"{REPO_BLOB}{PRINCIPAL}/"


def _prepare_docs(tmp_path):
  """Prepare one isolated documentation input and its public raw resources."""
  output = tmp_path / "prepared"
  result = subprocess.run(
      [sys.executable, str(ROOT / "scripts" / "docs_site.py"), "--output", str(output)],
      cwd=ROOT,
      capture_output=True,
      text=True,
      env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
  )
  assert result.returncode == 0, result.stderr
  return output / "input", output / "public"


def _prepared_texts(input_root: Path, public_root: Path) -> dict[str, str]:
  paths = [*sorted((input_root / "docs").glob("**/*.md")), public_root / "llms.txt",
           *sorted((public_root / "docs").glob("**/*.md")),
           public_root / "skills" / "rand-engine" / "SKILL.md"]
  assert all(path.is_file() for path in paths)
  return {path.relative_to(input_root if path.is_relative_to(input_root) else public_root).as_posix(): _text(path)
          for path in paths}


def test_docs_preparation_stable_keeps_ordinary_install_and_principal_routes(tmp_path):
  """Stable preparation retains ordinary package installation and the principal source authority."""
  source_paths = [README, ROOT / "rand_engine" / "llms.txt", SKILL, ROOT / "mkdocs.yml", *sorted(DOCS.glob("**/*.md"))]
  before = {path: path.read_bytes() for path in source_paths}
  input_root, public_root = _prepare_docs(tmp_path)
  assert {path: path.read_bytes() for path in source_paths} == before
  texts = _prepared_texts(input_root, public_root)
  assert {path.name for path in (public_root / "rand_engine" / "cases").glob("*")} == {
      case.resource for case in CASES.values()}
  assert any("pip install rand-engine" in text for text in texts.values())
  assert any(REPO_MASTER in text for text in texts.values())
  mirror = public_root / "skills" / "rand-engine" / "SKILL.md"
  assert mirror.read_bytes() == SKILL.read_bytes()
  assert (public_root / "llms.txt").read_bytes() == (ROOT / "rand_engine" / "llms.txt").read_bytes()


def test_docs_preparation_gives_every_page_a_share_card(tmp_path):
  """The prepared site overrides the theme head with a title, a description and a card type, and no image."""
  input_root, _ = _prepare_docs(tmp_path)
  config = _text(input_root / "mkdocs.yml")
  custom = re.search(r"^theme:\n  custom_dir: (\S+)$", config, re.M)
  assert custom is not None, "prepared mkdocs.yml: no theme custom_dir"
  head = _text(input_root / custom.group(1) / "main.html")
  assert set(re.findall(r'(?:property|name)="((?:og|twitter):\w+)"', head)) == {"og:title", "og:description", "twitter:card"}
  # the home page is the README, without front matter: its `page.meta` is empty and still gets the tags
  assert "{% if page and page.meta is defined %}" in head
  # a double quote ends no attribute; `|` binds tighter than `or`, so the whole value is in parentheses
  assert len(re.findall(r'content="\{\{ \([^{}]*\)(?: \| striptags)? \| e \}\}"', head)) == 2


def test_context7_json_scopes_the_indexed_folders():
  """`context7.json` at the root names the project and indexes docs only."""
  config = json.loads((ROOT / "context7.json").read_text(encoding="utf-8"))
  assert config["projectTitle"] == "rand-engine"
  assert "docs" in config["folders"]
  assert {"specs", "tests", "benchmarks", "evals"} <= set(config["excludeFolders"])


def test_docs_site_preparation_works_without_tomllib_or_tomli(tmp_path):
  """Preparation needs no TOML parser: it runs from the standard library alone when `tomllib` and `tomli` cannot be imported."""
  output = tmp_path / "prepared"
  script = textwrap.dedent(f"""
      import builtins
      import runpy
      from pathlib import Path

      original_import = builtins.__import__
      def without_toml_parser(name, *args, **kwargs):
          if name in {{"tomllib", "tomli"}}:
              raise ModuleNotFoundError(name)
          return original_import(name, *args, **kwargs)
      builtins.__import__ = without_toml_parser
      module = runpy.run_path({str(ROOT / "scripts" / "docs_site.py")!r})
      target = Path({str(output)!r})
      module["prepare"](target)
      assert (target / "input" / "mkdocs.yml").is_file()
  """)
  result = subprocess.run(
      [sys.executable, "-S", "-c", script], cwd=ROOT, capture_output=True, text=True, check=False)
  assert result.returncode == 0, result.stderr


def test_compatibility_docs_state_the_supported_bounds():
  """compatibility.md and spark-generator.md state the Python range, the dependency bounds, the Spark legs and the refused methods."""
  words = lambda path: " ".join(_text(path).split())
  page = words(DOCS / "compatibility.md")
  for expected in [
      "requires Python 3.11 or newer", "tests Python 3.11 through 3.14",
      "pandas `>=2.2,<4`", "pyarrow `>=19`", "numpy `>=1.26`", "Faker is uncapped",
      "Spark 3.5 and 4.x", "Windows Spark skip",
      "`choice_map`, `weighted_choice_map`, `choice_levels`, and `compose` are refused"]:
    assert expected in page
  assert "Python 3.10" not in page
  spark = words(DOCS / "spark-generator.md")
  assert "Python 3.11–3.14" in spark and "Python 3.10" not in spark


def test_docs_workflow_deploys_pages_from_master_only():
  """The deploy job's gate and the whole workflow name master as the only deploying branch."""
  text = _text(ROOT / ".github" / "workflows" / "docs.yml")
  match = re.search(r"^  deploy:\n(?:    .*\n|\n)*", text, re.M)
  assert match is not None, "docs.yml: no deploy job"
  deploy = match.group(0)
  match = re.search(r"^    if: (.*)$", deploy, re.M)
  assert match is not None, "docs.yml: deploy job has no if gate"
  gate = match.group(1)
  assert gate == "github.event_name == 'push' && github.ref == 'refs/heads/master'"
  assert set(re.findall(r"refs/heads/[\w./-]+", text)) == {"refs/heads/master"}


SPEED_SCAN = ["README.md", "rand_engine/llms.txt", "rand_engine/cli.py", "rand_engine/cases/faker.py.txt", "docs/benchmark.md",
              "docs/explanation.md", "docs/recipes.md", "docs/why.md", "mkdocs.yml",
              "skills/rand-engine/SKILL.md", "pyproject.toml", "rand_engine/__init__.py", "AGENTS.md"]
SPEED_WORDS = re.compile(r"\bfastest\b|\bvery fast\b|\bfast\b|numpy speed|\bslow\b", re.I)


def test_public_texts_carry_no_unmeasured_speed_claim():
  hits = []
  for name in SPEED_SCAN:
    prose = re.sub(r"`[^`\n]*`", "", re.sub(r"^```.*?^```", lambda m: "\n" * m.group(0).count("\n"), _text(ROOT / name), flags=re.M | re.S))
    hits += [f"{name}:{n}: {line.strip()}" for n, line in enumerate(prose.splitlines(), 1) if SPEED_WORDS.search(line)]
  assert hits == []


def test_every_navigation_entry_is_a_page_or_a_web_address():
  """Each nav entry of mkdocs.yml is a page of docs/ (or the generated Home) or an https address; a page path carries no anchor."""
  nav = re.search(r"^nav:\n((?:[ \t]+.*\n)+)", (ROOT / "mkdocs.yml").read_text(encoding="utf-8"), re.M)
  assert nav is not None, "mkdocs.yml: no nav block"
  targets = re.findall(r"^\s+- [^:\n]+: (\S+)$", nav.group(1), re.M)
  assert targets
  assert [t for t in targets if not (t.startswith("https://") or t == "index.md" or (DOCS / t).is_file())] == []


def nav_pages() -> list[str]:
  text = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
  return sorted(set(re.findall(r"^\s+- [^:\n]+: ([\w/-]+\.md)(?:#\S*)?$", text, re.M)) - {"index.md"})


def test_every_nav_page_but_home_has_its_own_search_description():
  match = re.search(r"^site_description: (.+)$", (ROOT / "mkdocs.yml").read_text(encoding="utf-8"), re.M)
  assert match is not None, "mkdocs.yml: no site_description line"
  site = match.group(1)
  pages = nav_pages()
  assert len(pages) == 22
  descriptions = {}
  for page in pages:
    match = re.match(r"---\n(.*?)\n---\n", (DOCS / page).read_text(encoding="utf-8"), re.S)
    assert match is not None, f"{page}: no front matter"
    front = match.group(1)
    description = re.search(r"^description: (.+)$", front, re.M)
    assert description is not None, f"{page}: no description line in front matter"
    value = description.group(1)
    assert value[0] in "\"'" or not re.search(r": | #", value), f"{page}: an unquoted description holding ': ' or ' #' is not one YAML value"
    descriptions[page] = value.strip("\"'")
  assert {page: 50 <= len(text) <= 160 for page, text in descriptions.items()} == dict.fromkeys(pages, True)
  assert len(set(descriptions.values()) | {site}) == 23


GENERATOR = ROOT / "scripts" / "catalog_artifacts.py"
SCHEMA = ROOT / "rand_engine" / "randspec.schema.json"
MARKED = {
    "docs/data-generator.md": "methods",
    "docs/spark-generator.md": "spark-methods",
    "skills/rand-engine/SKILL.md": "skill-methods",
    "rand_engine/llms.txt": "grammar",
    "docs/methods.md": "reference",
}
ARTIFACTS = ["rand_engine/randspec_types.py", "rand_engine/randspec.schema.json", *MARKED]


@pytest.fixture(scope="module")
def drifted():
  """The repo-relative artifact paths `catalog_artifacts.py --check` reports."""
  result = subprocess.run([sys.executable, str(GENERATOR), "--check"], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
  assert result.returncode in (0, 1), result.stderr
  assert (result.returncode == 1) == bool(result.stdout.strip()), result.stdout
  return result.stdout.split()


@pytest.mark.parametrize("artifact", ARTIFACTS)
def test_generated_artifact_equals_the_generators_output(artifact, drifted):
  """Each committed artifact exists and is not among the paths `--check` reports as drifted."""
  assert (ROOT / artifact).is_file()
  assert artifact not in drifted


@pytest.mark.parametrize("artifact, name", MARKED.items())
def test_marker_block_has_exactly_one_begin_and_one_end_line(artifact, name):
  """A file holds one `begin` and one `end` line of its catalog block."""
  lines = [line.strip() for line in _text(ROOT / artifact).splitlines()]
  assert lines.count(f"<!-- catalog:{name}:begin -->") == 1
  assert lines.count(f"<!-- catalog:{name}:end -->") == 1


def test_catalog_method_summary_is_one_unique_line_and_the_skill_produces_cell_equals_it():
  """Each catalog method has a one-line summary of at most 60 characters, no two share one, and each SKILL row's Produces cell is that summary."""
  from rand_engine.validators.catalog import METHOD_CATALOG

  summaries = {name: method.summary for name, method in METHOD_CATALOG.items()}
  for name, summary in summaries.items():
    assert isinstance(summary, str) and summary, name
    assert "\n" not in summary and len(summary) <= 60 and not summary.endswith("."), name
  assert len(set(summaries.values())) == len(summaries)
  rows = _table_rows(SKILL, ("Method", "Required parameters", "Optional parameters", "Column fields", "Produces", "Spark"))
  produces = {name: cells[4] for cells in rows for name in re.findall(r"`(\w+)`", cells[0])}
  assert produces
  for name, cell in produces.items():
    assert cell == summaries[name], name


HUMAN_HEADERS = ("Method", "Required parameters", "Optional parameters", "Column fields")
SKILL_HEADERS = (*HUMAN_HEADERS, "Produces", "Spark")


def _cell_names(cell: str) -> set[str]:
  """The parameter names of a table cell: the backticked word that opens each comma-separated item."""
  return set(re.findall(r"(?:^|, )`(\w+)` \(", cell))


def _card_params(line: str) -> tuple[set[str], set[str]]:
  """The (required, optional) names a llms.txt card line lists after its description; parentheses hold no names."""
  body = re.sub(r"\([^()]*\)", "", line.split(": ", 1)[1])
  required, optional = set(), set()
  for part in body.split("; "):
    kind, _, items = part.partition(" ")
    if kind in ("requires", "optional"):
      (required if kind == "requires" else optional).update(item.strip() for item in items.split(","))
  return required, optional


def test_generated_tables_and_card_list_every_method_once_with_the_catalog_parameters():
  """data-generator.md's table, SKILL.md's table and the llms.txt card name each catalog method exactly once; each table row's required, optional and column-fields cells, and each card's parameter names, are the catalog's."""
  from rand_engine.validators.catalog import METHOD_CATALOG

  expected = {name: ({p.name for p in m.params if p.required}, {p.name for p in m.params if not p.required},
                     "`cols`" if m.cols_required else "—")
              for name, m in METHOD_CATALOG.items()}
  for path, headers in ((DOCS / "data-generator.md", HUMAN_HEADERS), (SKILL, SKILL_HEADERS)):
    rows = _table_rows(path, headers)
    assert sorted(cells[0].strip("`") for cells in rows) == sorted(METHOD_CATALOG), path.name
    assert {cells[0].strip("`"): (_cell_names(cells[1]), _cell_names(cells[2]), cells[3]) for cells in rows} == expected, path.name
  cards = [(line.split(": ", 1)[0], line) for line in _text(ROOT / "rand_engine" / "llms.txt").splitlines()
           if line.split(": ", 1)[0] in METHOD_CATALOG]
  assert sorted(name for name, _ in cards) == sorted(METHOD_CATALOG)
  for name, line in cards:
    required, optional, column_fields = expected[name]
    assert _card_params(line) == (required | ({"cols"} if column_fields != "—" else set()), optional), name


def test_skill_constant_and_pk_rows_state_only_what_the_library_accepts():
  """The `constant` row says its value is a scalar and the `pk` row prints no default for `domain` and `key`."""
  lines = {line.strip() for line in _text(SKILL).splitlines()}
  assert "| `constant` | `value` (scalar) | — | — | the same scalar in every row | refused |" in lines
  assert ("| `pk` | — | `style` (text, default `sequence`), `start` (int, default `0`), `step` (int, default `1`), "
          "`domain` (int), `key` (int), `format` (text) | — | unique keys | yes |") in lines


def _schema() -> dict:
  return json.loads(SCHEMA.read_text(encoding="utf-8"))


def _column_schema(schema: dict) -> dict:
  return schema["$defs"]["column"]


def test_schema_states_the_draft_2020_12_grammar_of_a_spec():
  """A spec is an object of columns; a column needs a method from the catalog's names, and each method has one if/then."""
  from rand_engine.validators.catalog import METHOD_CATALOG

  schema = _schema()
  assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
  assert schema["type"] == "object"
  column = _column_schema(schema)
  assert column["type"] == "object"
  assert "method" in column["required"]
  assert sorted(column["properties"]["method"]["enum"]) == sorted(METHOD_CATALOG)
  assert column.get("additionalProperties") is False or column.get("unevaluatedProperties") is False
  branches = column["allOf"]
  assert sorted(b["if"]["properties"]["method"]["const"] for b in branches) == sorted(METHOD_CATALOG)
  assert all("then" in b for b in branches)


def _json_rows(rows):
  return [row for row in rows if _is_json(row["spec"])]


def _is_json(spec) -> bool:
  try:
    return json.loads(json.dumps(spec, allow_nan=False)) == spec
  except (TypeError, ValueError):
    return False


def _node_at(row):
  """The node the row's path ends in, its method's parameters, and the last path name; None when the path leaves the data."""
  from rand_engine.validators.catalog import COLUMN_KEYS, COLUMN_PARAMS, METHOD_CATALOG

  spec, column = row["spec"], row["column"]
  node = spec.get(column) if isinstance(spec, dict) else None
  *walk, last = row["path"].split(".")[1:] or [None]
  if last is None or not isinstance(node, dict):
    return None
  params = ()
  for segment in (*walk, None):
    method = METHOD_CATALOG.get(node.get("method")) if isinstance(node.get("method"), str) and not params else None
    if method is not None:
      known = {p.name: p for p in (*method.params, *COLUMN_PARAMS)}
    else:
      known = {p.name: p for p in params}
    if segment is None:
      return node, method, known, last, bool(method) and method.cols_required, set(COLUMN_KEYS) if method else set()
    name, index = re.fullmatch(r"(\w+)(?:\[(\d+)\])?", segment).groups()
    child = node.get(name)
    if index is not None and isinstance(child, list) and int(index) < len(child):
      child = child[int(index)]
    if not isinstance(child, dict):
      return None
    params = known[name].fields if name in known else ()
    node = child


def _expressible(row) -> bool:
  """True when the catalog, read on the value at the row's path, says the schema can refuse the row; spec-level codes stay as the code says."""
  from rand_engine.validators.catalog import METHOD_CATALOG
  from rand_engine.validators.spec_validator import BOUNDS, _type_ok

  code = row["code"]
  if code == "wrong_type" and row["path"] == row["column"]:
    return not isinstance(row["spec"][row["column"]], dict)
  if code == "wrong_type" and row["path"].endswith(".method") and row["path"].count(".") == 1:
    return not isinstance(row["spec"][row["column"]]["method"], str)
  if code not in ("missing_param", "unknown_method", "unknown_param", "wrong_type", "out_of_domain"):
    return code in ("not_a_dict", "empty_spec", "missing_method", "unknown_key", "renamed", "legacy_kwargs")
  found = _node_at(row)
  if found is None:
    return False
  node, method, known, name, cols_required, keys = found
  if code == "missing_param":
    param = known.get(name)
    return name not in node and (name == "method" or (param is not None and param.required) or (name == "cols" and cols_required))
  if code == "unknown_method":
    return name == "method" and not (isinstance(node.get("method"), str) and node["method"] in METHOD_CATALOG)
  if code == "unknown_param":
    return name in node and name not in known and name not in keys
  param, value = known.get(name), node.get(name)
  if param is None or name not in node or param.type is object:
    return False
  typed = _type_ok(value, param.type)
  if code == "wrong_type":
    return not typed
  if not typed:
    return False
  return any(getattr(param, attr) is not None and bad(value, getattr(param, attr)) for attr, _, bad in BOUNDS) or (
    param.enum is not None and value not in param.enum)


def test_schema_accepts_a_right_json_corpus_spec_exactly_when_it_needs_no_parent_table():
  """The schema accepts each right row whose spec is JSON data and holds no fk, and refuses the rows that need their `parents`."""
  from tests.fixtures.f1_corpus_right import RIGHT

  rows = _json_rows(RIGHT)
  assert len(rows) >= 73
  validator = jsonschema.Draft202012Validator(_schema())
  assert [row["id"] for row in rows if validator.is_valid(row["spec"]) != (not row["parents"])] == []


def test_schema_refuses_every_wrong_json_corpus_spec_whose_code_it_can_express():
  """The schema refuses each wrong row whose spec is JSON data and whose NumPy code is a shape, type, key or declared-domain refusal."""
  from tests.fixtures.f1_corpus_wrong import WRONG

  rows = [row for row in _json_rows(WRONG) if _expressible(row)]
  assert len(rows) >= 111
  validator = jsonschema.Draft202012Validator(_schema())
  assert [row["id"] for row in rows if validator.is_valid(row["spec"])] == []


def test_schema_accepts_an_empty_apply_list_and_refuses_a_named_function_like_the_library():
  """`apply: []` is valid for the schema and the library alike; `apply: ["upper"]` is refused by both, the library with `apply_invalid`."""
  from rand_engine.validators.spec_validator import check

  column = {"method": "integer", "min": 0, "max": 9}
  empty, named = {"c": {**column, "apply": []}}, {"c": {**column, "apply": ["upper"]}}
  validator = jsonschema.Draft202012Validator(_schema())
  assert validator.is_valid(empty) and not validator.is_valid(named)
  assert check(empty, "numpy") == []
  assert "apply_invalid" in [record["code"] for record in check(named, "numpy")]


_PK = {"method": "pk"}


def _table(**extra) -> dict:
  return {"rows": 3, "columns": {"id": _PK}, **extra}




# (document, accepted by the library and the schema alike); the documents whose defect lives in data a schema cannot read
# (a reference to no table or to a non-pk, a permuted domain below rows, two names with one case or stream key,
# a bound between two params) and `rows: 3.0`, which JSON Schema reads as the integer 3, are left out.
DATASET_DOCS = {
  "two_tables": ({"tables": {"customers": {"rows": 5, "columns": {"id": _PK}},
                             "orders": {"rows": 8, "columns": {"id": _PK, "c": {"method": "fk", "references": "customers.id"}}}}}, True),
  "table_named_method": ({"tables": {"method": _table()}}, True),
  **{f"name_{n}": ({"tables": {n: _table()}}, True) for n in ("orders", "Order_2", "order-items", "console", "COM10")},
  **{f"name_{i}": ({"tables": {n: _table()}}, False) for i, n in enumerate(("", "a.b", "..", "a/b", "a\\b", "a:b", "a b", "pedidos_ç"))},
  **{f"device_{n}": ({"tables": {n: _table()}}, False) for n in ("CON", "nul", "Prn", "aUx", "COM1", "com9", "Lpt3", "LPT9")},
  **{f"near_device_{n}": ({"tables": {n: _table()}}, True) for n in ("CON1", "con_2", "COM0", "COM01", "LPT0", "lpt10", "NULL", "AUXX", "PRN-1", "my_PRN")},
  "name_trailing_newline": ({"tables": {"t\n": _table()}}, False),
  "not_a_dict": ([1], False),
  "no_tables": ({}, False),
  "tables_not_dict": ({"tables": [1]}, False),
  "tables_empty": ({"tables": {}}, False),
  "top_key": ({"tables": {"t": _table()}, "k": 1}, False),
  "table_not_dict": ({"tables": {"t": 3}}, False),
  "table_key": ({"tables": {"t": _table(x=1)}}, False),
  "no_rows": ({"tables": {"t": {"columns": {"id": _PK}}}}, False),
  "no_columns": ({"tables": {"t": {"rows": 3}}}, False),
  "rows_text": ({"tables": {"t": _table(rows="3")}}, False),
  "rows_bool": ({"tables": {"t": _table(rows=True)}}, False),
  "rows_zero": ({"tables": {"t": _table(rows=0)}}, False),
  "rows_negative": ({"tables": {"t": _table(rows=-4)}}, False),
  "columns_empty": ({"tables": {"t": _table(columns={})}}, False),
  "column_no_method": ({"tables": {"t": _table(columns={"c": {"min": 1}})}}, False),
  "references_not_text": ({"tables": {"t": _table(columns={"f": {"method": "fk", "references": 5}})}}, False),
  "fk_parent_key": ({"tables": {"t": _table(columns={"f": {"method": "fk", "references": "t.id", "parent": _PK}})}}, False),
}

# (document, is a dataset): the `if` of the schema and `is_dataset` decide alike on each.
DATASET_TEST_DOCS = [
  *[(doc, True) for name, (doc, _) in DATASET_DOCS.items() if name in ("two_tables", "table_named_method", "tables_empty", "top_key")],
  ({"tables": {"method": 5}}, True),
  ({"tables": {"method": "pk"}}, False),
  ({"tables": {"method": "pk", "start": 1}}, False),
  ({"tables": 3}, False),
  ({"tables": [1]}, False),
  ({"id": _PK}, False),
  ({}, False),
  ([{"tables": {}}], False),
  (None, False),
]


@pytest.mark.parametrize("doc,accepted", DATASET_DOCS.values(), ids=list(DATASET_DOCS))
def test_schema_judges_a_dataset_document_as_check_dataset_does(doc, accepted):
  """The schema and `check_dataset` give each document the verdict the table states."""
  from rand_engine.validators.dataset import check_dataset

  assert jsonschema.Draft202012Validator(_schema()).is_valid(doc) is accepted
  assert (check_dataset(doc, "numpy") == []) is accepted


@pytest.mark.parametrize("doc,expected", DATASET_TEST_DOCS, ids=range(len(DATASET_TEST_DOCS)))
def test_schema_if_and_is_dataset_agree_on_every_document(doc, expected):
  """The root `if` of the schema is true exactly where `is_dataset` is."""
  from rand_engine.validators.dataset import is_dataset

  assert jsonschema.Draft202012Validator(_schema()["if"]).is_valid(doc) is expected
  assert is_dataset(doc) is expected


_CATALOG_EDITS = {
  "TABLE": ('TABLE = (Param("rows", int, True, min=1), Param("columns", dict, True))',
            'TABLE = (Param("rows", int, True, min=2), Param("seed", int, False), Param("columns", dict, True))',
            lambda node: node["then"]["properties"]["tables"]["additionalProperties"], "TableSpec",
            {"rows": "Required[int]", "seed": "NotRequired[int]", "columns": "Required[RandSpec]"},
            {"rows": {"type": "integer", "minimum": 2}, "seed": {"type": "integer"}, "columns": None}, ["rows", "columns"]),
  "DATASET": ('DATASET = (Param("tables", dict, True),)',
              'DATASET = (Param("tables", dict, True), Param("seed", int, False))',
              lambda node: node["then"], "DatasetSpec",
              {"tables": "Required[Mapping[str, TableSpec]]", "seed": "NotRequired[int]"},
              {"tables": None, "seed": {"type": "integer"}}, ["tables"]),
}


@pytest.mark.parametrize("rule", _CATALOG_EDITS)
def test_generator_derives_the_table_and_dataset_nodes_and_types_from_the_catalog(rule, tmp_path):
  """Under a copy whose `TABLE` or `DATASET` is changed, the generated schema node and the generated TypedDict state the changed parameters."""
  old, new, node_of, cls, annotations, properties, required = _CATALOG_EDITS[rule]
  script = _generator_copy(tmp_path)
  catalog = tmp_path / "rand_engine" / "validators" / "catalog.py"
  text = catalog.read_text(encoding="utf-8")
  assert old in text
  catalog.write_text(text.replace(old, new), encoding="utf-8")
  written = _run_generator(script)
  assert written.returncode == 0, written.stderr
  node = node_of(json.loads((tmp_path / "rand_engine" / "randspec.schema.json").read_text(encoding="utf-8")))
  assert {k: v for k, v in node["properties"].items() if properties[k]} == {k: v for k, v in properties.items() if v}
  assert (set(node["properties"]), node["required"]) == (set(properties), required)
  tree = ast.parse((tmp_path / "rand_engine" / "randspec_types.py").read_text(encoding="utf-8"))
  body = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls).body
  assert {n.target.id: ast.unparse(n.annotation) for n in body if isinstance(n, ast.AnnAssign)} == annotations


def _copy_with(tmp_path, module: str, old: str, new: str) -> Path:
  """A generator copy whose `rand_engine/validators/<module>.py` has `old` replaced by `new`, already run; returns the copy's root."""
  script = _generator_copy(tmp_path)
  path = tmp_path / "rand_engine" / "validators" / module
  text = path.read_text(encoding="utf-8")
  assert text.count(old) == 1
  path.write_text(text.replace(old, new), encoding="utf-8")
  written = _run_generator(script)
  assert written.returncode == 0, written.stderr
  return tmp_path


def test_schema_name_rule_follows_the_librarys_alphabet(tmp_path):
  """With the hyphen removed from the library's table-name alphabet, the regenerated schema refuses `order-items` and still accepts `orders_1`."""
  root = _copy_with(tmp_path, "dataset.py", "[A-Za-z0-9_-]", "[A-Za-z0-9_]")
  validator = jsonschema.Draft202012Validator(json.loads((root / "rand_engine" / "randspec.schema.json").read_text(encoding="utf-8")))
  assert validator.is_valid({"tables": {"orders_1": _table()}})
  assert not validator.is_valid({"tables": {"order-items": _table()}})


def test_optional_table_columns_flip_the_schema_required_and_the_typed_dict_together(tmp_path):
  """With `columns` optional in `TABLE`, the schema requires only `rows` and `TableSpec.columns` is `NotRequired`; the type is still `RandSpec`."""
  root = _copy_with(tmp_path, "catalog.py", 'Param("rows", int, True, min=1), Param("columns", dict, True))', 'Param("rows", int, True, min=1), Param("columns", dict, False))')
  node = json.loads((root / "rand_engine" / "randspec.schema.json").read_text(encoding="utf-8"))["then"]["properties"]["tables"]["additionalProperties"]
  assert node["required"] == ["rows"]
  tree = ast.parse((root / "rand_engine" / "randspec_types.py").read_text(encoding="utf-8"))
  body = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TableSpec").body
  assert {n.target.id: ast.unparse(n.annotation) for n in body if isinstance(n, ast.AnnAssign)} == {
    "rows": "Required[int]", "columns": "NotRequired[RandSpec]"}


def test_schema_refuses_an_fk_in_a_plain_column_map_as_check_does():
  """A column map holding an fk is refused by `check` and by the schema."""
  from rand_engine.validators.spec_validator import check

  plain = {"id": _PK, "a": {"method": "fk", "references": "x.y"}}
  assert check(plain, "numpy") != []
  assert not jsonschema.Draft202012Validator(_schema()).is_valid(plain)


def test_schema_fk_has_references_skew_and_born_before_and_no_parent():
  """The fk branch names `references` (text), `skew` and `born_before`, and neither `parent` nor `parent_size`."""
  branch = next(b for b in _column_schema(_schema())["allOf"] if b["if"]["properties"]["method"]["const"] == "fk")
  props = branch["then"]["properties"]
  assert props["references"] == {"type": "string"}
  assert {"skew", "born_before"} <= set(props)
  assert not {"parent", "parent_size"} & set(props)


def _generator_copy(tmp_path) -> Path:
  """A `tmp_path` copy of `rand_engine/`, `scripts/` and the marked files outside them; returns its generator script."""
  shutil.copytree(ROOT / "rand_engine", tmp_path / "rand_engine", ignore=shutil.ignore_patterns("__pycache__"))
  shutil.copytree(ROOT / "scripts", tmp_path / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
  for name in MARKED:
    (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / name, tmp_path / name)
  return tmp_path / "scripts" / "catalog_artifacts.py"


def _run_generator(script: Path, *args: str) -> subprocess.CompletedProcess:
  return subprocess.run([sys.executable, str(script), *args], cwd=script.parents[1], capture_output=True, text=True,
                        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def test_schema_refuses_a_column_with_no_method_with_exactly_one_error():
  """`{"c": {"min": 1}}` gives one schema error: the missing `method`, whichever `if` branch applies."""
  errors = list(jsonschema.Draft202012Validator(_schema()).iter_errors({"c": {"min": 1}}))
  assert len(errors) == 1


@pytest.mark.parametrize("name", MARKED)
@pytest.mark.parametrize("mode", [[], ["--check"]])
def test_generator_exits_1_and_prints_the_path_of_a_target_without_its_marker_block(name, mode, tmp_path):
  """A target file without its marker block makes write mode and `--check` exit 1, the path on stdout."""
  script = _generator_copy(tmp_path)
  (tmp_path / name).write_text("no marker block here\n", encoding="utf-8")
  result = _run_generator(script, *mode)
  assert (result.returncode, name in result.stdout.split()) == (1, True), result.stderr


@pytest.mark.parametrize("state", ["absent", "not compiling"])
def test_generator_rebuilds_the_types_file_when_it_is_absent_or_does_not_compile(state, tmp_path):
  """With `randspec_types.py` absent or not compiling, the script regenerates it and `--check` then exits 0."""
  script = _generator_copy(tmp_path)
  types = tmp_path / "rand_engine" / "randspec_types.py"
  types.unlink()
  state == "absent" or types.write_text("def (:\n", encoding="utf-8")
  written = _run_generator(script)
  assert written.returncode == 0, written.stderr
  assert _run_generator(script, "--check").returncode == 0
  compile(types.read_text(encoding="utf-8"), str(types), "exec")
