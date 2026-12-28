import argparse
import json
import sys
import tempfile
import time
from typing import NamedTuple
from importlib import resources
from pathlib import Path

from rand_engine import DataGenerator, RandSpecs
from rand_engine.validators import arguments
from rand_engine.validators.dataset import check_dataset, is_dataset
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError


class Case(NamedTuple):
  """One get-started starter's user-facing contract."""

  description: str
  resource: str
  filename: str
  kind: str


CASES = {
  "test-data": Case("a DataFrame for pipeline tests with null_rate and anomaly_rate", "test-data.py.txt", "test-data-example.py", "runnable"),
  "lake": Case("pk/fk related tables written to a Parquet lake", "lake.py.txt", "lake-example.py", "runnable"),
  "kafka": Case("an event stream for Kafka: JSON lines to stdout by default, a producer block ready", "kafka.py.txt", "kafka-example.py", "runnable"),
  "databricks": Case("a Spark/Databricks notebook on native SparkGenerator", "databricks.py.txt", "databricks-example.py", "runnable"),
  "faker": Case("Faker pools drawn once and sampled by NumPy through RandSpecs.faker_pool", "faker.py.txt", "faker-example.py", "runnable"),
  "agent": Case("a project AGENTS.md with rand-engine package-use guidance", "agent.md.txt", "AGENTS.md", "agent"),
}

BENCHMARK_ROWS = {"parquet": 2_000_000, "csv": 2_000_000, "json": 500_000}


def _parser():
  parser = argparse.ArgumentParser(prog="rand-engine", description="rand-engine onboarding: scaffold a starter. Slugs: " + ", ".join(CASES))
  commands = parser.add_subparsers(dest="command", required=True)
  commands.add_parser("list", help="print the available slugs and what each teaches")
  get = commands.add_parser("get-started", help="write the example for a slug to a file")
  get.add_argument("slug", choices=list(CASES), help="slug of the starter to write: " + ", ".join(CASES))
  get.add_argument("--out", default=".", help="directory to write the starter into, created if missing (default: current directory)")
  gen = commands.add_parser("generate", help="write the files of a JSON dataset or column-map document", description="Write one file per table of a dataset document, or one file of a column map (needs --rows), into --out. A same-named file is replaced; nothing is deleted.")
  gen.add_argument("file", help="JSON document: a dataset {tables: ...} or a column map")
  gen.add_argument("--out", required=True, help="directory to write into, created if missing; a same-named file is replaced, nothing is deleted")
  gen.add_argument("--format", choices=["parquet", "csv", "json"], default="parquet", help="file format (default: parquet)")
  gen.add_argument("--seed", type=int, help="seed for a reproducible run")
  gen.add_argument("--rows", type=int, help="row count of a column map; refused for a dataset")
  bench = commands.add_parser("benchmark", help="time parquet, csv and json writes on this machine under a memory budget")
  bench.add_argument("--max-memory", default="1GB", help="memory budget as <n>KB, <n>MB or <n>GB, such as 512MB (default: 1GB)")
  return parser


def _benchmark(args):
  with tempfile.TemporaryDirectory() as folder:
    for fmt, rows in BENCHMARK_ROWS.items():
      gen = DataGenerator(RandSpecs.customers(), seed=42, max_memory=args.max_memory).size(rows)
      plan = gen.plan(fmt)
      start = time.perf_counter()
      gen.write.format(fmt).save(str(Path(folder) / f"benchmark.{fmt}"))
      seconds = time.perf_counter() - start
      print(f"{fmt} rows={rows} chunk_rows={plan['chunk_rows']} rows_per_us={rows / seconds / 1e6:.2f} est_peak_mb={plan['peak_bytes'] // 10**6}")


def _generate(args, parser):
  doc = json.loads(Path(args.file).read_bytes())
  if is_dataset(doc):
    if args.rows is not None:
      parser.error("--rows applies to a column map, not a dataset")
    if errors := check_dataset(doc, "numpy"):
      raise SpecValidationError(errors)
    gens = {table: DataGenerator.from_dataset(doc, table, args.seed) for table in doc["tables"]}
  else:
    if args.rows is None:
      if not (isinstance(doc, dict) and doc and isinstance(doc.get("tables", {}), dict)):
        raise SpecValidationError(check_dataset(doc, "numpy"))
      parser.error("a column map needs --rows")
    arguments.size(args.rows)
    stem = Path(args.file).stem
    if errors := [r for r in check_dataset({"tables": {stem: {}}}, "numpy") if r["path"] == f"tables.{stem}"]:
      raise SpecValidationError(errors)
    gens = {stem: DataGenerator(doc, args.seed).size(args.rows)}
  Path(args.out).mkdir(parents=True, exist_ok=True)
  for name, gen in gens.items():
    target = Path(args.out) / f"{name}.{args.format}"
    gen.write.format(args.format).save(str(target))
    print(target)


def _get_started(args) -> int:
  case = CASES[args.slug]
  target = Path(args.out) / case.filename
  data = (resources.files("rand_engine") / "cases" / case.resource).read_bytes()
  target.parent.mkdir(parents=True, exist_ok=True)
  try:
    with target.open("xb") as scaffold:
      scaffold.write(data)
  except FileExistsError:
    print(f"error: {target} already exists, not overwriting", file=sys.stderr)
    return 1
  print(target)
  return 0


def main(argv=None) -> int:
  parser = _parser()
  args = parser.parse_args(argv)
  if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")
  if args.command in ("get-started", "generate", "benchmark"):
    user_errors = (RandEngineError, OSError) + ((ValueError, RecursionError) if args.command == "generate" else ())
    try:
      if args.command == "generate":
        _generate(args, parser)
      elif args.command == "benchmark":
        _benchmark(args)
      else:
        return _get_started(args)
    except SpecValidationError as exc:
      print(exc, file=sys.stderr)
      return 1
    except user_errors as exc:
      print(f"error: {exc}", file=sys.stderr)
      return 1
    return 0
  if args.command == "list":
    for slug, case in CASES.items():
      print(f"{slug}  {case.description}")
    return 0
