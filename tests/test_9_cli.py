import ast
import importlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
from importlib import resources
from pathlib import Path

try:
  import tomllib
except ModuleNotFoundError:
  import tomli as tomllib

import pytest

from rand_engine import DataGenerator, RandSpecs
from rand_engine.file_handlers._writer_batch import FileBatchWriter
from rand_engine.cli import CASES
from tests.conftest import ARROW_CONF

RUNNABLE_SLUGS = ["test-data", "lake", "kafka", "databricks", "faker"]
ALL_SLUGS = [*RUNNABLE_SLUGS, "agent"]
RESOURCES = {
  "test-data": "test-data.py.txt",
  "lake": "lake.py.txt",
  "kafka": "kafka.py.txt",
  "databricks": "databricks.py.txt",
  "faker": "faker.py.txt",
  "agent": "agent.md.txt",
}
TARGETS = {
  "test-data": "test-data-example.py",
  "lake": "lake-example.py",
  "kafka": "kafka-example.py",
  "databricks": "databricks-example.py",
  "faker": "faker-example.py",
  "agent": "AGENTS.md",
}
ROOT = Path(__file__).resolve().parent.parent


def run(argv):
  from rand_engine.cli import main
  try:
    code = main(argv)
  except SystemExit as e:
    code = e.code
  return code or 0


def case_bytes(slug):
  return (resources.files("rand_engine") / "cases" / CASES[slug].resource).read_bytes()


def test_case_descriptor_matches_the_literal_starter_contract():
  assert list(CASES) == ALL_SLUGS
  assert {slug: case.resource for slug, case in CASES.items()} == RESOURCES
  assert {slug: case.filename for slug, case in CASES.items()} == TARGETS
  assert [slug for slug, case in CASES.items() if case.kind == "runnable"] == RUNNABLE_SLUGS
  assert [slug for slug, case in CASES.items() if case.kind == "agent"] == ["agent"]


class NoStdin:
  def read(self, *a): raise AssertionError("stdin read")
  def readline(self, *a): raise AssertionError("stdin read")
  def readlines(self, *a): raise AssertionError("stdin read")
  def fileno(self): raise AssertionError("stdin read")
  def __iter__(self): raise AssertionError("stdin read")


def test_list_prints_six_slugs_in_order_with_descriptions(capsys):
  assert run(["list"]) == 0
  lines = capsys.readouterr().out.splitlines()
  assert len(lines) == 6
  assert lines[:5] == [
    "test-data  a DataFrame for pipeline tests with null_rate and anomaly_rate",
    "lake  pk/fk related tables written to a Parquet lake",
    "kafka  an event stream for Kafka: JSON lines to stdout by default, a producer block ready",
    "databricks  a Spark/Databricks notebook on native SparkGenerator",
    "faker  Faker pools drawn once and sampled by NumPy through RandSpecs.faker_pool",
  ]
  for line, slug in zip(lines, ALL_SLUGS):
    assert line.startswith(slug)
    assert line[len(slug):].strip() != ""


def test_list_is_byte_identical_across_runs(capsys):
  run(["list"])
  first = capsys.readouterr().out
  run(["list"])
  assert capsys.readouterr().out == first != ""


@pytest.mark.parametrize("slug", RUNNABLE_SLUGS)
def test_get_started_writes_exact_file_and_creates_dir(slug, tmp_path, capsys):
  out = tmp_path / "new" / "deeper"
  assert run(["get-started", slug, "--out", str(out)]) == 0
  assert [p.name for p in out.iterdir()] == [f"{slug}-example.py"]
  assert (out / f"{slug}-example.py").read_bytes() == case_bytes(slug)
  assert str(out / f"{slug}-example.py") in capsys.readouterr().out


def test_get_started_agent_writes_only_agents_context_bytes(tmp_path, capsys):
  out = tmp_path / "project"
  target = out / "AGENTS.md"
  assert run(["get-started", "agent", "--out", str(out)]) == 0
  assert [path.name for path in out.iterdir()] == ["AGENTS.md"]
  assert target.read_bytes() == case_bytes("agent")
  assert capsys.readouterr().out == f"{target}\n"


def test_get_started_default_out_is_current_directory(tmp_path, monkeypatch):
  monkeypatch.chdir(tmp_path)
  assert run(["get-started", "lake"]) == 0
  assert [p.name for p in tmp_path.iterdir()] == ["lake-example.py"]
  assert (tmp_path / "lake-example.py").read_bytes() == case_bytes("lake")


def test_get_started_escapes_path_characters_the_console_cannot_encode(tmp_path, monkeypatch):
  console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
  monkeypatch.setattr(sys, "stdout", console)
  out = tmp_path / "ds_日本"
  assert run(["get-started", "test-data", "--out", str(out)]) == 0
  console.flush()
  assert (out / "test-data-example.py").read_bytes() == case_bytes("test-data")
  assert console.buffer.getvalue() == (str(out / "test-data-example.py").replace("日本", r"\u65e5\u672c") + "\n").encode("cp1252")


def test_generate_escapes_path_characters_the_console_cannot_encode(tmp_path, monkeypatch):
  out = tmp_path / "ds_日本"
  console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
  monkeypatch.setattr(sys, "stdout", console)
  spec = tmp_path / "spec.json"
  spec.write_text(json.dumps({"tables": {"customers": {"rows": 2, "columns": {"id": {"method": "pk"}}}, "orders": {"rows": 2, "columns": {"id": {"method": "pk"}}}}}))
  assert run(["generate", str(spec), "--out", str(out), "--format", "csv"]) == 0
  console.flush()
  assert sorted(p.name for p in out.iterdir()) == ["customers.csv", "orders.csv"]
  expected = "".join(str(out / f"{t}.csv").replace("日本", r"\u65e5\u672c") + "\n" for t in ("customers", "orders"))
  assert console.buffer.getvalue() == expected.encode("cp1252")


def test_get_started_twice_yields_identical_bytes(tmp_path):
  run(["get-started", "kafka", "--out", str(tmp_path / "a")])
  run(["get-started", "kafka", "--out", str(tmp_path / "b")])
  assert (tmp_path / "a" / "kafka-example.py").read_bytes() == (tmp_path / "b" / "kafka-example.py").read_bytes()


def check_test_data(ns, out, tmp_path):
  df = ns["df"]
  assert 0 < len(df) <= 10**4
  assert df.isna().sum().sum() > 0
  numeric = df.select_dtypes("number")
  spread = [(c.dropna() - c.dropna().median()).abs().max() / max(c.quantile(.75) - c.quantile(.25), 1e-9) for _, c in numeric.items()]
  assert max(spread) > 10


def check_lake(ns, out, tmp_path):
  import pandas as pd
  tables, relations = ns["tables"], ns["relations"]
  assert len(tables) >= 2 and relations
  frames = {}
  for name, path in tables.items():
    assert Path(path).resolve().is_relative_to(tmp_path.resolve())
    frames[name] = pd.read_parquet(path)
    assert 0 < len(frames[name]) <= 10**4
  for child, fk, parent, pk in relations:
    assert set(frames[child][fk]) <= set(frames[parent][pk])
    assert frames[child][fk].notna().all()


def check_kafka(ns, out, tmp_path):
  lines = [l for l in out.splitlines() if l.strip()]
  assert 0 < len(lines) <= 10**4
  assert all(isinstance(json.loads(l), dict) for l in lines)


def check_databricks(ns, out, tmp_path):
  assert 0 < ns["df"].count() <= 10**4
  assert "netty" not in (tmp_path / "databricks-example.py").read_text(encoding="utf-8")


def check_faker(ns, out, tmp_path):
  assert 0 < len(ns["df"]) <= 10**4


CHECKS = {"test-data": check_test_data, "lake": check_lake, "kafka": check_kafka, "databricks": check_databricks, "faker": check_faker}


@pytest.fixture
def spark_guard(request):
  if not request.param:
    return None
  return request.getfixturevalue("arrow_conf_restored")


NOTEBOOK_ROWS = [
  ("test-data", "plain", False),
  ("lake", "notebook", False),
  ("kafka", "notebook", False),
  ("databricks", "notebook", True),
  ("faker", "notebook", False),
]


@pytest.mark.parametrize(("slug", "expectation", "spark_guard"), NOTEBOOK_ROWS, indirect=["spark_guard"], ids=[r[0] for r in NOTEBOOK_ROWS])
def test_starter_runs_producing_its_promise_with_its_notebook_expectation(slug, expectation, spark_guard, tmp_path, monkeypatch, capsys):
  assert run(["get-started", slug, "--out", str(tmp_path)]) == 0
  capsys.readouterr()
  lines = (tmp_path / f"{slug}-example.py").read_text(encoding="utf-8").splitlines()
  if expectation == "notebook":
    assert lines[0] == "# Databricks notebook source"
    assert "# COMMAND ----------" in lines
  else:
    assert not [l for l in lines if l.startswith(("# Databricks notebook source", "# COMMAND ----------", "# MAGIC"))]
  monkeypatch.chdir(tmp_path)
  monkeypatch.setitem(sys.modules, "kafka", None)
  monkeypatch.setitem(sys.modules, "confluent_kafka", None)
  ns = runpy.run_path(str(tmp_path / f"{slug}-example.py"), run_name="__main__")
  if spark_guard is not None:
    assert spark_guard.conf.get(ARROW_CONF) == "true"
  CHECKS[slug](ns, capsys.readouterr().out, tmp_path)


def test_databricks_tutorial_page_carries_no_netty_text():
  assert "netty" not in (ROOT / "docs" / "tutorials" / "databricks.md").read_text(encoding="utf-8")


def test_test_data_scaffold_runs_under_plain_python(tmp_path):
  assert run(["get-started", "test-data", "--out", str(tmp_path)]) == 0
  env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
  done = subprocess.run([sys.executable, str(tmp_path / "test-data-example.py")], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
  assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("tail", [["nope", "--out", "OUT"], []])
def test_bad_slug_or_missing_argument_exits_2_with_slugs_on_stderr(tail, tmp_path, capsys):
  argv = ["get-started"] + [str(tmp_path / "x") if a == "OUT" else a for a in tail]
  assert run(argv) == 2
  captured = capsys.readouterr()
  assert captured.out == ""
  for slug in ALL_SLUGS:
    assert slug in captured.err
  assert not (tmp_path / "x").exists()


def test_existing_target_is_left_unchanged_and_exit_1_names_it(tmp_path, capsys):
  target = tmp_path / "faker-example.py"
  target.write_bytes(b"mine\r\n")
  assert run(["get-started", "faker", "--out", str(tmp_path)]) == 1
  assert target.read_bytes() == b"mine\r\n"
  captured = capsys.readouterr()
  assert str(target) in captured.out + captured.err


def test_existing_agent_context_is_left_unchanged_with_no_stdout(tmp_path, capsys):
  target = tmp_path / "AGENTS.md"
  target.write_bytes(b"project rules\r\n")
  assert run(["get-started", "agent", "--out", str(tmp_path)]) == 1
  assert target.read_bytes() == b"project rules\r\n"
  captured = capsys.readouterr()
  assert captured.out == ""
  assert captured.err == f"error: {target} already exists, not overwriting\n"


@pytest.mark.parametrize("slug", ALL_SLUGS)
def test_get_started_preserves_target_created_at_write_boundary(slug, tmp_path, monkeypatch, capsys):
  target = tmp_path / TARGETS[slug]
  original_open = Path.open
  raced = False

  def open_with_competitor(path, mode="r", *args, **kwargs):
    nonlocal raced
    if path == target and mode in ("wb", "xb") and not raced:
      raced = True
      with original_open(target, "xb") as competitor:
        competitor.write(b"competitor")
    return original_open(path, mode, *args, **kwargs)

  monkeypatch.setattr(Path, "open", open_with_competitor)
  assert run(["get-started", slug, "--out", str(tmp_path)]) == 1
  assert target.read_bytes() == b"competitor"
  captured = capsys.readouterr()
  assert captured.out == ""
  assert captured.err == f"error: {target} already exists, not overwriting\n"


def test_get_started_out_that_is_a_file_gives_one_error_line_and_exit_1(tmp_path, capsys):
  blocker = tmp_path / "out"
  blocker.write_text("x")
  assert run(["get-started", "kafka", "--out", str(blocker)]) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error: ")
  assert blocker.read_text() == "x"


def test_get_started_refused_write_gives_one_error_line_and_exit_1(tmp_path, monkeypatch, capsys):
  original_open = Path.open

  def refuse(path, mode="r", *args, **kwargs):
    if mode == "xb":
      raise PermissionError(13, "Permission denied")
    return original_open(path, mode, *args, **kwargs)

  monkeypatch.setattr(Path, "open", refuse)
  assert run(["get-started", "kafka", "--out", str(tmp_path)]) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error: ")
  assert not (tmp_path / TARGETS["kafka"]).exists()


def test_cli_never_reads_stdin(tmp_path, monkeypatch):
  monkeypatch.setattr(sys, "stdin", NoStdin())
  assert run(["list"]) == 0
  assert run(["get-started", "lake", "--out", str(tmp_path)]) == 0
  assert run(["get-started", "lake", "--out", str(tmp_path)]) == 1
  assert run(["get-started", "agent", "--out", str(tmp_path)]) == 0
  assert run(["get-started", "nope"]) == 2


def test_top_level_help_describes_commands_and_lists_slugs(capsys):
  assert run(["--help"]) == 0
  out = capsys.readouterr().out
  assert "list" in out and "get-started" in out
  for slug in ALL_SLUGS:
    assert slug in out


def test_get_started_help_describes_every_argument_and_lists_slugs(capsys):
  assert run(["get-started", "--help"]) == 0
  out = capsys.readouterr().out
  assert "--out" in out and "slug" in out.lower()
  for slug in ALL_SLUGS:
    assert slug in out


def test_python_dash_m_runs_main(monkeypatch, capsys):
  run(["list"])
  expected = capsys.readouterr().out
  monkeypatch.setattr(sys, "argv", ["rand_engine", "list"])
  with pytest.raises(SystemExit) as e:
    runpy.run_module("rand_engine", run_name="__main__")
  assert (e.value.code or 0) == 0
  assert capsys.readouterr().out == expected != ""


def test_python_dash_m_writes_agent_context(tmp_path, monkeypatch, capsys):
  target = tmp_path / "AGENTS.md"
  monkeypatch.setattr(sys, "argv", ["rand_engine", "get-started", "agent", "--out", str(tmp_path)])
  with pytest.raises(SystemExit) as exit_code:
    runpy.run_module("rand_engine", run_name="__main__")
  assert (exit_code.value.code or 0) == 0
  assert target.read_bytes() == case_bytes("agent")
  assert capsys.readouterr().out == f"{target}\n"


def test_cli_imports_only_stdlib_and_rand_engine():
  module = importlib.import_module("rand_engine.cli")
  tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
  roots = set()
  for node in ast.walk(tree):
    if isinstance(node, ast.Import):
      roots |= {a.name.split(".")[0] for a in node.names}
    elif isinstance(node, ast.ImportFrom) and node.level == 0:
      roots.add(node.module.split(".")[0])
  assert roots - set(sys.stdlib_module_names) <= {"rand_engine"}


def test_pyproject_declares_open_python_and_the_four_dependencies():
  pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
  data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
  assert data.get("project", {}).get("requires-python") == ">=3.11"
  assert data["tool"]["poetry"]["dependencies"] == {
    "numpy": ">=1.26",
    "pandas": ">=2.2,<4",
    "pyarrow": ">=19.0.0",
    "faker": {"version": ">=28.4.1", "optional": True},
  }


PK = {"method": "pk"}
DATASET = {"tables": {
  "customers": {"rows": 5, "columns": {"id": PK, "name": {"method": "choice", "values": ["a", "b"]}}},
  "orders": {"rows": 8, "columns": {"id": PK, "c": {"method": "fk", "references": "customers.id"}}},
}}
EXTS = {"parquet": "parquet", "csv": "csv", "json": "json"}


def write_doc(tmp_path, doc, name="spec.json"):
  path = tmp_path / name
  path.write_text(json.dumps(doc))
  return path


def read_back(path, fmt):
  import pandas as pd
  if fmt == "parquet":
    return pd.read_parquet(path)
  return pd.read_csv(path) if fmt == "csv" else pd.read_json(path, lines=True)


def generate(tmp_path, doc, *extra, out="out"):
  spec = write_doc(tmp_path, doc)
  return run(["generate", str(spec), "--out", str(tmp_path / out), *extra])


@pytest.mark.parametrize("fmt", ["parquet", "csv", "json"])
def test_generate_dataset_writes_one_file_per_table_and_lists_each_path(fmt, tmp_path, capsys):
  assert generate(tmp_path, DATASET, "--format", fmt, "--seed", "3") == 0
  out = tmp_path / "out"
  assert sorted(p.name for p in out.iterdir()) == [f"customers.{fmt}", f"orders.{fmt}"]
  assert capsys.readouterr().out.splitlines() == [str(out / f"customers.{fmt}"), str(out / f"orders.{fmt}")]
  assert len(read_back(out / f"customers.{fmt}", fmt)) == 5
  assert len(read_back(out / f"orders.{fmt}", fmt)) == 8


def test_generate_defaults_to_parquet(tmp_path):
  assert generate(tmp_path, DATASET, "--seed", "3") == 0
  assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["customers.parquet", "orders.parquet"]


@pytest.mark.parametrize("fmt", ["parquet", "csv", "json"])
def test_generate_files_equal_from_dataset_frames_for_the_same_seed(fmt, tmp_path):
  from rand_engine import DataGenerator
  assert generate(tmp_path, DATASET, "--format", fmt, "--seed", "7") == 0
  for table in DATASET["tables"]:
    expected = DataGenerator.from_dataset(DATASET, table, seed=7).get_df()
    got = read_back(tmp_path / "out" / f"{table}.{fmt}", fmt)
    assert got.columns.tolist() == expected.columns.tolist()
    assert got.astype(str).values.tolist() == expected.astype(str).values.tolist()


@pytest.mark.parametrize("literal", ["São Paulo", "Árvore"])
def test_generate_reads_a_utf8_document_whatever_the_locale_encoding(literal, tmp_path, monkeypatch):
  import io
  doc = {"city": {"method": "choice", "values": [literal]}}
  path = tmp_path / "spec.json"
  path.write_bytes(json.dumps(doc, ensure_ascii=False).encode("utf-8"))
  monkeypatch.setattr(io, "text_encoding", lambda encoding, stacklevel=2: "cp1252" if encoding is None else encoding)
  assert run(["generate", str(path), "--rows", "2", "--format", "csv", "--out", str(tmp_path / "out")]) == 0
  assert read_back(tmp_path / "out" / "spec.csv", "csv")["city"].tolist() == [literal, literal]


def test_generate_same_seed_gives_byte_identical_csv_and_json_and_equal_parquet(tmp_path):
  import pandas as pd
  for fmt in ("csv", "json", "parquet"):
    assert generate(tmp_path, DATASET, "--format", fmt, "--seed", "5", out=f"a-{fmt}") == 0
    assert generate(tmp_path, DATASET, "--format", fmt, "--seed", "5", out=f"b-{fmt}") == 0
  for table in DATASET["tables"]:
    for fmt in ("csv", "json"):
      assert (tmp_path / f"a-{fmt}" / f"{table}.{fmt}").read_bytes() == (tmp_path / f"b-{fmt}" / f"{table}.{fmt}").read_bytes()
    pd.testing.assert_frame_equal(pd.read_parquet(tmp_path / "a-parquet" / f"{table}.parquet"),
                                  pd.read_parquet(tmp_path / "b-parquet" / f"{table}.parquet"))


def test_generate_dataset_with_rows_exits_2_and_writes_nothing(tmp_path):
  assert generate(tmp_path, DATASET, out="plain") == 0
  assert generate(tmp_path, DATASET, "--rows", "4") == 2
  assert not (tmp_path / "out").exists()


def test_generate_rows_minus_one_exits_1_with_one_error_line_and_no_out_directory(tmp_path, capsys):
  assert generate(tmp_path, COLUMN_MAP, "--rows", "2", out="ok") == 0
  capsys.readouterr()
  assert generate(tmp_path, COLUMN_MAP, "--rows", "-1") == 1
  lines = capsys.readouterr().err.splitlines()
  assert len(lines) == 1 and lines[0].startswith("error:")
  assert not (tmp_path / "out").exists()


def test_generate_replaces_same_named_files_and_deletes_nothing(tmp_path):
  out = tmp_path / "out"
  out.mkdir()
  stranger = out / "notes.txt"
  stranger.write_bytes(b"keep me\n")
  other_format = out / "orders.json"
  other_format.write_bytes(b'{"old": 1}\n')
  stale = out / "customers.csv"
  stale.write_bytes(b"junk")
  assert generate(tmp_path, DATASET, "--format", "csv", "--seed", "2") == 0
  first = {p.name: p.read_bytes() for p in out.iterdir()}
  assert first["notes.txt"] == b"keep me\n"
  assert first["orders.json"] == b'{"old": 1}\n'
  assert first["customers.csv"] != b"junk"
  assert generate(tmp_path, DATASET, "--format", "csv", "--seed", "2") == 0
  assert {p.name: p.read_bytes() for p in out.iterdir()} == first


def test_generate_writes_a_table_named_method_as_a_dataset(tmp_path):
  doc = {"tables": {"method": {"rows": 3, "columns": {"id": PK}}}}
  assert generate(tmp_path, doc, "--format", "csv", "--seed", "1") == 0
  assert [p.name for p in (tmp_path / "out").iterdir()] == ["method.csv"]
  assert read_back(tmp_path / "out" / "method.csv", "csv")["id"].tolist() == [0, 1, 2]


def test_generate_takes_a_column_named_tables_down_the_column_map_path(tmp_path):
  doc = {"tables": {"method": "integer", "min": 1, "max": 1}}
  assert generate(tmp_path, doc, "--rows", "4", "--format", "csv", "--seed", "1") == 0
  assert read_back(tmp_path / "out" / "spec.csv", "csv")["tables"].tolist() == [1, 1, 1, 1]


COLUMN_MAP = {"v": {"method": "integer", "min": 1, "max": 9}, "id": PK}


def refusal(capsys):
  err = capsys.readouterr().err
  assert "Traceback" not in err
  return err.splitlines()


def tree(root):
  return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


@pytest.mark.parametrize("fmt", ["parquet", "csv", "json"])
def test_generate_column_map_with_rows_writes_n_rows_equal_to_the_generator(fmt, tmp_path):
  from rand_engine import DataGenerator
  assert generate(tmp_path, COLUMN_MAP, "--rows", "6", "--format", fmt, "--seed", "4") == 0
  assert [p.name for p in (tmp_path / "out").iterdir()] == [f"spec.{EXTS[fmt]}"]
  expected = DataGenerator(COLUMN_MAP, seed=4).size(6).get_df()
  got = read_back(tmp_path / "out" / f"spec.{EXTS[fmt]}", fmt)
  assert len(got) == 6
  assert got.columns.tolist() == expected.columns.tolist()
  assert got.astype(str).values.tolist() == expected.astype(str).values.tolist()


def test_generate_column_map_without_rows_exits_2_and_writes_nothing(tmp_path):
  assert generate(tmp_path, COLUMN_MAP, "--rows", "2", out="ok") == 0
  assert generate(tmp_path, COLUMN_MAP) == 2
  assert not (tmp_path / "out").exists()


def name_records(stem):
  from rand_engine.validators.dataset import check_dataset
  doc = {"tables": {stem: {"rows": 1, "columns": {"id": PK}}}}
  return [r for r in check_dataset(doc, "numpy") if r["path"] == f"tables.{stem}"]


@pytest.mark.parametrize("name", ["CON.json", "con.json", "orders.v2.json"])
def test_generate_column_map_stem_prints_the_record_the_dataset_check_gives_that_table_name(name, tmp_path, capsys):
  from rand_engine.validators.exceptions import SpecValidationError
  spec = write_doc(tmp_path, COLUMN_MAP, name)
  assert run(["generate", str(spec), "--out", str(tmp_path / "out"), "--rows", "2"]) == 1
  records = name_records(spec.stem)
  assert len(records) == 1
  assert refusal(capsys) == str(SpecValidationError(records)).splitlines()
  assert not (tmp_path / "out").exists()


def test_a_device_stem_and_an_alphabet_stem_are_refused_with_different_fixes():
  assert name_records("CON")[0]["fix"] != name_records("orders.v2")[0]["fix"]


@pytest.mark.parametrize("doc", [[1, 2], None, {}, {"tables": []}, {"tables": None}])
def test_generate_non_dataset_document_without_rows_exits_1_with_the_records_of_check(doc, tmp_path, capsys):
  from rand_engine.validators.dataset import check_dataset
  from rand_engine.validators.exceptions import SpecValidationError
  assert generate(tmp_path, doc) == 1
  records = check_dataset(doc, "numpy")
  assert records
  assert refusal(capsys) == str(SpecValidationError(records)).splitlines()
  assert not (tmp_path / "out").exists()


DEFECTIVE_MAPS = [
  {"v": {"method": "integer", "min": 9, "max": 0}, "id": PK},
  {"v": {"method": "nope"}},
  {"v": 5},
]


@pytest.mark.parametrize("doc", [*DEFECTIVE_MAPS, {"tables": {"method": "integer", "min": 1, "max": 1}}])
def test_generate_defective_column_map_without_rows_exits_2_like_a_valid_one(doc, tmp_path, capsys):
  assert generate(tmp_path, doc) == 2
  assert refusal(capsys)[-1] == "rand-engine: error: a column map needs --rows"
  assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("doc", DEFECTIVE_MAPS)
def test_generate_defective_column_map_with_rows_exits_1_with_records(doc, tmp_path, capsys):
  assert generate(tmp_path, doc, "--rows", "2") == 1
  assert "rand-engine: error: a column map needs --rows" not in refusal(capsys)
  assert not (tmp_path / "out").exists()


def test_generate_valid_column_map_without_rows_still_exits_2(tmp_path):
  assert generate(tmp_path, COLUMN_MAP) == 2
  assert not (tmp_path / "out").exists()


def test_generate_file_of_invalid_utf8_bytes_exits_1_with_one_error_line(tmp_path, capsys):
  bad = tmp_path / "bad.json"
  bad.write_bytes(b'{"tables": \xff\xfe}')
  assert run(["generate", str(bad), "--out", str(tmp_path / "out")]) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error:")
  assert not (tmp_path / "out").exists()


def test_generate_refused_dataset_exits_1_writes_no_file_and_prints_one_line_per_record(tmp_path, capsys):
  from rand_engine import DataGenerator
  from rand_engine.validators.exceptions import SpecValidationError
  doc = {"tables": {**DATASET["tables"], "customers": {"rows": 5, "columns": {"id": PK, "name": {"method": "nope"}}}}}
  assert generate(tmp_path, DATASET, out="ok") == 0
  capsys.readouterr()
  assert generate(tmp_path, doc) == 1
  lines = refusal(capsys)
  with pytest.raises(SpecValidationError) as e:
    DataGenerator.from_dataset(doc, "customers", seed=1)
  assert lines == str(e.value).splitlines()
  assert lines[0].startswith("unknown_method at tables.customers.columns.name.method: ")
  assert not (tmp_path / "out").exists()
  assert generate(tmp_path, {"tables": {}}) == 1
  assert refusal(capsys)[0].startswith("empty_spec at tables: ")
  assert not (tmp_path / "out").exists()


def test_generate_refusal_found_only_when_a_later_table_is_built_writes_no_file(tmp_path, capsys):
  born = {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1}
  doc = {"tables": {"parents": {"rows": 10, "columns": {"id": {"method": "pk", "start": 1}}},
                    "children": {"rows": 1, "columns": {"parent_id": {"method": "fk", "references": "parents.id", "born_before": born}}}}}
  assert generate(tmp_path, doc) == 1
  assert refusal(capsys)[0].startswith("cannot_generate at parent_id: ")
  assert not (tmp_path / "out").exists()


def test_generate_refused_column_map_fk_exits_1_one_line_per_record(tmp_path, capsys):
  doc = {"id": PK, "a": {"method": "fk", "references": "x.y"}}
  assert generate(tmp_path, COLUMN_MAP, "--rows", "2", out="ok") == 0
  capsys.readouterr()
  assert generate(tmp_path, doc, "--rows", "3") == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("key_rule at a: ")
  assert not (tmp_path / "out").exists()


def test_generate_unreadable_and_non_json_files_exit_1_with_one_error_line(tmp_path, capsys, monkeypatch):
  assert generate(tmp_path, DATASET, out="ok") == 0
  capsys.readouterr()
  bad = tmp_path / "bad.json"
  bad.write_text("not json {")
  for spec in (tmp_path / "missing.json", bad):
    assert run(["generate", str(spec), "--out", str(tmp_path / "out")]) == 1
    lines = refusal(capsys)
    assert len(lines) == 1 and lines[0].startswith("error:")
  def too_deep(*args, **kwargs):
    raise RecursionError("maximum recursion depth exceeded")
  monkeypatch.setattr(json, "loads", too_deep)
  assert generate(tmp_path, DATASET) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error:")
  assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("extra", [("--format", "xml"), ("--rows", "x")])
def test_generate_usage_errors_exit_2_and_write_nothing(extra, tmp_path):
  assert generate(tmp_path, DATASET, out="ok") == 0
  assert generate(tmp_path, DATASET, *extra) == 2
  assert not (tmp_path / "out").exists()


def test_generate_without_out_exits_2(tmp_path):
  assert generate(tmp_path, DATASET, out="ok") == 0
  assert run(["generate", str(tmp_path / "spec.json")]) == 2
  assert run(["generate"]) == 2


@pytest.mark.parametrize("name", ["../escape", "a/b", "a\\b"])
def test_generate_table_name_with_path_characters_exits_1_and_creates_no_file_anywhere(name, tmp_path, capsys):
  work = tmp_path / "work"
  work.mkdir()
  doc = {"tables": {name: {"rows": 2, "columns": {"id": PK}}}}
  spec = write_doc(tmp_path, doc)
  before = tree(tmp_path)
  assert run(["generate", str(spec), "--out", str(work / "out"), "--format", "csv"]) == 1
  lines = refusal(capsys)
  assert lines and lines[0].startswith(f"out_of_domain at tables.{name}: ")
  assert tree(tmp_path) == before


@pytest.mark.parametrize("stdin_bytes", [None, "junk\n"])
def test_generate_reads_no_stdin(stdin_bytes, tmp_path, monkeypatch):
  import io
  stdin = NoStdin() if stdin_bytes is None else io.StringIO(stdin_bytes)
  monkeypatch.setattr(sys, "stdin", stdin)
  assert generate(tmp_path, DATASET, "--format", "csv", "--seed", "1") == 0
  assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["customers.csv", "orders.csv"]
  if stdin_bytes is not None:
    assert stdin.tell() == 0


@pytest.mark.parametrize("budget", ["151MB", "256MB"])
def test_benchmark_prints_one_line_per_format_with_the_chunk_rows_of_plan_and_leaves_no_file(budget, tmp_path, monkeypatch, capsys):
  monkeypatch.setattr("rand_engine.cli.BENCHMARK_ROWS", {"parquet": 200_000, "csv": 200_000, "json": 200_000})
  monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
  monkeypatch.chdir(tmp_path)
  written, save = [], FileBatchWriter.save

  def record(self, path):
    save(self, path)
    written.append((Path(path).name, Path(path).stat().st_size > 0))

  monkeypatch.setattr(FileBatchWriter, "save", record)
  assert run(["benchmark", "--max-memory", budget]) == 0
  assert written == [("benchmark.parquet", True), ("benchmark.csv", True), ("benchmark.json", True)]
  lines = [line.split() for line in capsys.readouterr().out.splitlines()]
  assert [len(fields) for fields in lines] == [5, 5, 5]
  assert [fields[0] for fields in lines] == ["parquet", "csv", "json"]
  gen = DataGenerator(RandSpecs.customers(), seed=42, max_memory=budget).size(200_000)
  for fmt, rows, chunk_rows, rate, peak in lines:
    assert rows == "rows=200000"
    assert chunk_rows == f"chunk_rows={gen.plan(fmt)['chunk_rows']}"
    assert rate.startswith("rows_per_us=") and float(rate.removeprefix("rows_per_us=")) > 0
    assert peak == f"est_peak_mb={gen.plan(fmt)['peak_bytes'] // 10**6}"
  assert list(tmp_path.iterdir()) == []


def test_benchmark_budget_that_is_not_a_size_exits_1_with_one_error_line(capsys):
  assert run(["benchmark", "--max-memory", "abc"]) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error: max_memory must be ")


def test_benchmark_does_not_print_a_library_defect_as_a_user_error(monkeypatch):
  from rand_engine.cli import main

  def defect(self, path):
    raise ValueError("x")

  monkeypatch.setattr(FileBatchWriter, "save", defect)
  with pytest.raises(ValueError):
    main(["benchmark"])


def test_benchmark_that_cannot_make_its_folder_exits_1_with_one_error_line(tmp_path, monkeypatch, capsys):
  monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "missing"))
  assert run(["benchmark"]) == 1
  lines = refusal(capsys)
  assert len(lines) == 1 and lines[0].startswith("error: ")


def test_benchmark_help_states_the_units_of_the_budget(capsys):
  assert run(["benchmark", "--help"]) == 0
  assert "<n>KB, <n>MB or <n>GB" in " ".join(capsys.readouterr().out.split())
