"""The public benchmark: every tool writes the same six columns, each cell in its own process.

python benchmarks/endtoend.py --out out/
Writes ``benchmark.json`` after every cell, then the page and its charts. benchmarks.yml runs the whole grid;
``--small`` runs rand-engine and NumPy at the smallest size.
"""
import argparse
import binascii
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from itertools import islice
from pathlib import Path

try:
  import resource
except ImportError:  # Windows
  resource = None

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from speed import SINK_SPEC  # noqa: E402

TOOLS = ("rand-engine", "duckdb", "numpy", "faker", "mimesis")
OUTPUTS = ("parquet", "csv", "json", "records")
SIZES = (10**6, 10**7, 10**8)
CHUNKS = (10_000, 100_000, 1_000_000, None)
CURVE_ROWS = 10**7
CELL_TIMEOUT_S = 1800
CITIES = SINK_SPEC["city"]["values"]
SPENT = "not run: the run's time budget was spent"
LABELS = {"rand-engine": "rand-engine", "duckdb": "DuckDB SQL", "numpy": "hand-written NumPy + pyarrow",
          "faker": "Faker", "mimesis": "Mimesis"}
TITLES = {"parquet": "Parquet", "csv": "CSV", "json": "JSON Lines", "records": "Records (Python dicts)"}
REPOSITORY = "https://github.com/marcoaureliomenezes/rand_engine/blob/master"


def grid() -> list[tuple[str, str, int, str | None]]:
  """Return every (tool, output, rows, reason); a ``None`` reason means the cell is run."""
  def reason(tool, output, rows):
    if tool in ("faker", "mimesis") and rows > 10**6:
      if output == "records":
        return "measured at 1,000,000 rows only"
      return "makes every value in Python, so it takes much longer; not run above 1,000,000 rows"
    if rows == 10**8 and tool == "numpy" and output != "records":
      return "builds the whole table in memory; not run at this size"
    if rows == 10**8 and output == "json":
      return "the file does not fit the runner's disk"
    return None
  return [(t, o, n, reason(t, o, n)) for t in TOOLS for o in OUTPUTS for n in SIZES]


# The tools. Each imports its libraries and returns ``work()``, which writes ``path`` or returns the records.

def _rand_engine(output, rows, chunk, path, extra):
  from rand_engine import DataGenerator

  def work():
    generator = DataGenerator(SINK_SPEC, seed=42)
    if output == "records":
      return islice(generator.size(10_000).stream_dict(), rows)
    writer = generator.size(rows).write.format(output)
    (writer.option("maxRowsPerBatch", chunk) if chunk else writer).save(path)
  return work


def _duckdb(output, rows, chunk, path, extra):
  import duckdb
  cities = ", ".join(f"'{city}'" for city in CITIES)
  # A table scan is split among the threads, ``range()`` is not; the records are read by one Python thread either way.
  source = f"range({rows})" if output == "records" else "row_numbers"
  query = f"""select uuid()::varchar customer_id,
    (18 + floor(random() * 63))::int age,
    [{cities}][1 + floor(random() * 7)::int] city,
    round(1500 + 500 * sqrt(-2 * ln(1 - random())) * cos(2 * pi() * random()), 2) total_spent,
    random() < 0.15 is_premium,
    strftime(date '2020-01-01' + floor(random() * 2130)::int, '%Y-%m-%d') registration_date
    from {source}"""

  def work():
    database = duckdb.connect()
    database.execute("set memory_limit='1GB'")
    database.execute("set preserve_insertion_order=false")
    database.execute(f"set temp_directory='{os.path.dirname(path)}'")
    database.execute("select setseed(0.42)")
    extra["threads"] = database.execute("select current_setting('threads')").fetchone()[0]
    if output != "records":
      database.execute(f"create temp table row_numbers as select range from range({rows})")
      database.execute(f"copy ({query}) to '{path}' (format {output})")
      return None
    result = database.execute(query)
    names = [column[0] for column in result.description]

    def records():
      while batch := result.fetchmany(10_000):
        for row in batch:
          yield dict(zip(names, row))
    return records()
  return work


def _numpy(output, rows, chunk, path, extra):
  import numpy as np
  import pandas  # noqa: F401  (``to_pandas`` would import it inside the clock)
  import pyarrow as pa
  import pyarrow.csv
  import pyarrow.parquet

  def uuid4(rng, n):
    raw = np.frombuffer(rng.bytes(16 * n), np.uint8).reshape(n, 16).copy()
    raw[:, 6] = raw[:, 6] & 0x0F | 0x40
    raw[:, 8] = raw[:, 8] & 0x3F | 0x80
    digits = np.frombuffer(binascii.hexlify(raw), np.uint8).reshape(n, 32)
    text = np.full((n, 36), ord("-"), np.uint8)
    for to, start, width in ((0, 0, 8), (9, 8, 4), (14, 12, 4), (19, 16, 4), (24, 20, 12)):
      text[:, to:to + width] = digits[:, start:start + width]
    offsets = np.arange(0, 36 * n + 1, 36, dtype=np.int32)
    return pa.StringArray.from_buffers(n, pa.py_buffer(offsets), pa.py_buffer(text))

  def table(rng, n, cities, days):
    return pa.table({
      "customer_id": uuid4(rng, n),
      "age": rng.integers(18, 81, n, dtype=np.int32),
      "city": cities.take(rng.integers(0, len(cities), n)),
      "total_spent": np.round(rng.normal(1500, 500, n), 2),
      "is_premium": rng.random(n) < 0.15,
      "registration_date": days.take(rng.integers(0, len(days), n)),
    })

  def work():
    rng = np.random.default_rng(42)
    pools = pa.array(CITIES), pa.array(np.datetime64("2020-01-01") + np.arange(2130)).cast(pa.string())
    if output == "records":
      return (row for start in range(0, rows, 10_000)
              for row in table(rng, min(10_000, rows - start), *pools).to_pylist())
    whole = table(rng, rows, *pools)
    if output == "parquet":
      pyarrow.parquet.write_table(whole, path)
    elif output == "csv":
      pyarrow.csv.write_csv(whole, path)
    else:
      whole.to_pandas(use_threads=False).to_json(path, orient="records", lines=True)
  return work


def _by_column(output, rows, path, uuid4, ages, choose, gauss):
  """
  Faker and Mimesis, one recipe over each one's own ``uuid4()``, ``ages(n)``, ``choose(items, n)`` and ``gauss``.

  Records come in batches of 10,000; a file is one DataFrame written by pandas.
  """
  import pandas as pd
  days = [(date(2020, 1, 1) + timedelta(days=day)).isoformat() for day in range(2130)]
  premium = [True] * 3 + [False] * 17  # 15% true

  def columns(n):
    return {
      "customer_id": [uuid4() for _ in range(n)],
      "age": ages(n),
      "city": choose(CITIES, n),
      "total_spent": [round(gauss(1500, 500), 2) for _ in range(n)],
      "is_premium": choose(premium, n),
      "registration_date": choose(days, n),
    }

  def records():
    for start in range(0, rows, 10_000):
      batch = columns(min(10_000, rows - start))
      for row in zip(*batch.values()):
        yield dict(zip(batch, row))
  if output == "records":
    return records()
  frame = pd.DataFrame(columns(rows)).astype({"age": "int32"})
  if output == "parquet":
    frame.to_parquet(path)
  elif output == "csv":
    frame.to_csv(path, index=False)
  else:
    frame.to_json(path, orient="records", lines=True)


def _faker(output, rows, chunk, path, extra):
  import pandas  # noqa: F401
  import pyarrow.parquet  # noqa: F401
  from faker import Faker

  def work():
    fake = Faker(use_weighting=False)  # Faker's documented speed option
    Faker.seed(42)
    # Bound once: ``fake`` is a proxy that looks a method up on every access.
    uuid4, integer, choices = fake.uuid4, fake.random_int, fake.random_choices
    return _by_column(output, rows, path, uuid4, lambda n: [integer(18, 80) for _ in range(n)],
                      lambda items, n: choices(items, length=n), fake.random.gauss)
  return work


def _mimesis(output, rows, chunk, path, extra):
  import pandas  # noqa: F401
  import pyarrow.parquet  # noqa: F401
  from mimesis import Generic, Locale

  def work():
    provider = Generic(Locale.EN, seed=42)
    return _by_column(output, rows, path, provider.cryptographic.uuid,
                      lambda n: provider.numeric.integers(start=18, end=81, n=n),  # ``integers`` leaves ``end`` out
                      lambda items, n: provider.choice(items=items, length=n), provider.random.gauss)
  return work


def _count(output: str, path: str) -> int:
  if output == "parquet":
    import pyarrow.parquet
    return pyarrow.parquet.read_metadata(path).num_rows
  with open(path, "rb") as file:
    lines = sum(block.count(b"\n") for block in iter(lambda: file.read(1 << 20), b""))
  return lines - (output == "csv")


def _peak_bytes() -> int | None:
  """Return this process's peak resident memory in bytes, ``None`` where the platform does not report it."""
  if not resource:
    return None
  # ru_maxrss counts kilobytes on Linux and bytes on macOS.
  return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def _child(tool: str, output: str, rows: int, folder: str, chunk: int | None) -> None:
  """Run one sample and print its JSON line; the clock covers generating and writing or reading, not imports."""
  path, extra = os.path.join(folder, f"data.{output}"), {}
  tools = {"rand-engine": _rand_engine, "duckdb": _duckdb, "numpy": _numpy, "faker": _faker, "mimesis": _mimesis}
  work = tools[tool](output, rows, chunk, path, extra)
  start = time.perf_counter()
  records = work()
  count = sum(1 for _ in records) if output == "records" else None
  seconds = time.perf_counter() - start
  peak = _peak_bytes()
  if count is None:
    count = _count(output, path)
  if count != rows:
    raise ValueError(f"wrote {count} rows, not {rows}")
  print(json.dumps({"seconds": seconds, "peak_bytes": peak, "rows": count, **extra}))


def _entry(tool: str, output: str, rows: int, chunk: int | None, reason: str | None) -> dict:
  return {"tool": tool, "output": output, "rows": rows, "chunk_rows": chunk, "samples": [], "reason": reason}


def run_cell(tool: str, output: str, rows: int, chunk: int | None = None, runs: int = 1) -> dict:
  """Return the cell of ``runs`` samples, one child each; a child that fails leaves no sample and its ``reason``."""
  cell, samples = _entry(tool, output, rows, chunk, None), []
  path = os.pathsep.join(filter(None, [str(ROOT), os.environ.get("PYTHONPATH")]))
  env = {**os.environ, "PYTHONPATH": path, "PYTHONIOENCODING": "utf-8"}
  for _ in range(runs):
    with tempfile.TemporaryDirectory() as folder:
      command = [sys.executable, __file__, "--cell", tool, output, str(rows), "--dir", folder]
      command += ["--chunk", str(chunk)] if chunk else []
      try:
        child = subprocess.run(command, env=env, capture_output=True, encoding="utf-8", errors="replace",
                               timeout=CELL_TIMEOUT_S)
      except subprocess.TimeoutExpired:
        return {**cell, "reason": f"stopped: no result after {CELL_TIMEOUT_S:,} seconds"}
      if child.returncode:
        lines = child.stderr.strip().splitlines()
        # A negative code is a signal. Signal 9 gives the child no chance to say why; an abort does.
        if child.returncode == -9:
          reason = "the system stopped it (signal 9), most often for lack of memory"
        elif lines:
          reason = lines[-1]
        elif child.returncode < 0:
          reason = f"it ended on signal {-child.returncode} with no message"
        else:
          reason = f"it ended with exit code {child.returncode} and no message"
        return {**cell, "reason": reason.replace(folder, "(temporary folder)").replace(str(ROOT), "(repository)")}
    samples.append(json.loads(child.stdout.splitlines()[-1]))
  return {**cell, "samples": samples}


def _machine() -> dict:
  try:
    cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    cpu = next(line.split(":", 1)[1].strip() for line in cpuinfo.splitlines() if line.startswith("model name"))
  except (OSError, StopIteration):
    cpu = platform.processor()
  memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") if hasattr(os, "sysconf") else None
  return {"cpu": cpu, "cores": os.cpu_count(), "memory_bytes": memory, "os": platform.platform(),
          "runner": os.environ.get("RUNNER_NAME", "local")}


def _version(package: str) -> str:
  try:
    return importlib.metadata.version(package)
  except importlib.metadata.PackageNotFoundError:
    return "not installed"


def run(cells: list, chunks: list, out, budget_minutes: float) -> dict:
  """
  Run ``cells`` (as ``grid()``'s) and the chunk curve into ``out``, and return the data.

  ``benchmark.json`` is rewritten after every cell, the page and charts at the end. A cell not
  started within ``budget_minutes`` gets a reason instead.
  """
  out = Path(out)
  out.mkdir(parents=True, exist_ok=True)
  deadline = time.monotonic() + budget_minutes * 60
  commit = os.environ.get("GITHUB_SHA") or subprocess.run(
    ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
  unreached = "not run: the run stopped before this cell"
  data = {
    "commit": commit,
    "machine": _machine(),
    "versions": {"python": platform.python_version(),
                 **{p: _version(p) for p in ("rand-engine", "numpy", "pandas", "pyarrow", "duckdb", "mimesis", "faker")}},
    "tools": {tool: {"threads": None if tool == "duckdb" else 1,
                     "memory_limit": "1GB" if tool in ("rand-engine", "duckdb") else None} for tool in TOOLS},
    "cells": [_entry(t, o, n, None, reason or unreached) for t, o, n, reason in cells],
    "curve": [_entry("rand-engine", "parquet", CURVE_ROWS, chunk, unreached) for chunk in chunks],
  }
  todo = [(data["cells"], i, reason) for i, (*_, reason) in enumerate(cells)]
  todo += [(data["curve"], i, None) for i in range(len(chunks))]
  # The 1M cells first, then the curve, then the larger sizes: a short budget loses the longest cells.
  curve = data["curve"]
  todo.sort(key=lambda job: (SIZES[0], 1) if job[0] is curve else (job[0][job[1]]["rows"], 0))
  for entries, index, gap in todo:
    entry = entries[index]
    tool, output, rows, chunk = (entry[key] for key in ("tool", "output", "rows", "chunk_rows"))
    if gap is None and time.monotonic() >= deadline:
      entry["reason"] = SPENT
    elif gap is None:
      # The curve's "one frame" is a batch of every row: with no batch size, rand-engine cuts by its memory budget.
      batch = chunk or rows if entries is curve else None
      entries[index] = {**run_cell(tool, output, rows, batch, 1 if rows >= 10**8 else 3), "chunk_rows": chunk}
      for sample in entries[index]["samples"]:
        if "threads" in sample:
          data["tools"][tool]["threads"] = sample["threads"]
      print(f"{tool} {output} {rows:,} chunk={chunk}: "
            f"{entries[index]['reason'] or [round(s['seconds'], 2) for s in entries[index]['samples']]}", flush=True)
    (out / "benchmark.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
  _write_page(data, out)
  return data


def _write_page(data: dict, out: Path) -> None:
  out.mkdir(parents=True, exist_ok=True)
  for name, text in render(data).items():
    (out / name).write_text(text, encoding="utf-8", newline="\n")


def _figures(cell: dict) -> tuple:
  """Return (runs, mean seconds, rows per microsecond, peak MB or None) of a cell with samples."""
  seconds = sum(s["seconds"] for s in cell["samples"]) / len(cell["samples"])
  peaks = [s["peak_bytes"] for s in cell["samples"] if s["peak_bytes"] is not None]
  return len(cell["samples"]), seconds, cell["rows"] / seconds / 1e6, max(peaks) / 1e6 if peaks else None


def _row(first: str, cell: dict) -> str:
  runs, seconds, rate, peak = _figures(cell)
  return f"| {first} | {cell['rows']:,} | {runs} | {seconds:.2f} | {rate:.3f} | {'—' if peak is None else f'{peak:.0f}'} |"


def _loss(cell: dict, ours: dict) -> str:
  """Return the line of a tool quicker than rand-engine's cell ``ours``; under 5% apart, or under 10% from a single run, no ratio."""
  ratio = _figures(ours)[1] / _figures(cell)[1]
  if 1.05 <= ratio < 1.10 and min(len(cell["samples"]), len(ours["samples"])) == 1:
    return f"- {LABELS[cell['tool']]} and rand-engine were close at {cell['rows']:,} rows (one run each)."
  by = "quicker than rand-engine by less than 5%" if ratio < 1.05 else f"{ratio:.1f}× quicker than rand-engine"
  return f"- {LABELS[cell['tool']]} was {by} at {cell['rows']:,} rows."


def _table(first: str, rows: list[str]) -> list[str]:
  return [f"| {first} | rows | runs | seconds | rows/µs | peak MB |", "|---|--:|--:|--:|--:|--:|", *rows, ""]


def _bars(title: str, bars: list[tuple]) -> str:
  """Return one SVG of horizontal bars; a ``None`` value is written as not measured."""
  top = max((value for _, value in bars if value), default=1)
  height = 40 + 22 * len(bars)
  parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" font-family="sans-serif" font-size="13">',
           f'<rect width="760" height="{height}" fill="#ffffff"/>',
           f'<text x="10" y="20" font-weight="bold">{title}</text>']
  for index, (label, value) in enumerate(bars):
    y, width = 32 + 22 * index, round(360 * (value or 0) / top)
    parts.append(f'<text x="10" y="{y + 13}">{label}</text>'
                 f'<rect x="300" y="{y}" width="{width}" height="16" fill="#3f6fb5"/>'
                 f'<text x="{306 + width}" y="{y + 13}">{"not measured" if value is None else f"{value:,}"}</text>')
  return "\n".join(parts + ["</svg>", ""])


def render(data: dict) -> dict[str, str]:
  """Return the benchmark page and its three charts, by file name, from the data of one run."""
  cells = sorted(data["cells"], key=lambda c: c["rows"])
  planned = {(tool, output) for tool, output, rows, reason in grid() if rows == CURVE_ROWS and reason is None}
  at_10m = [c for c in data["cells"] if c["rows"] == CURVE_ROWS and (c["tool"], c["output"]) in planned]

  def bars(figure, digits):
    return [(f"{TITLES[c['output']].split(' (')[0]}: {LABELS.get(c['tool'], c['tool'])}",
             round(_figures(c)[figure], digits) if c["samples"] and _figures(c)[figure] is not None else None)
            for o in OUTPUTS for c in at_10m if c["output"] == o]

  def chunk_name(chunk):
    return "one frame" if chunk is None else f"{chunk:,}"

  curve = [c for c in data["curve"] if c["samples"]]
  machine, versions = data["machine"], data["versions"]
  memory = machine["memory_bytes"]
  page = [
    "---",
    "description: Measured rows per microsecond and peak memory of rand-engine, DuckDB, NumPy, Faker and Mimesis, "
    "with hardware, settings, losses and gaps.",
    "---",
    "", "# Benchmark", "",
    "## What was run", "",
    "Each tool builds a table with the same six columns, then writes it to a file or hands it to Python one record at a time:", "",
    "- `customer_id`: a random UUID (version 4), as text",
    "- `age`: a whole number from 18 to 80",
    "- `city`: one of seven Brazilian city names",
    "- `total_spent`: a normally distributed number (mean 1500, standard deviation 500) with two decimals",
    "- `is_premium`: true or false, true about 15% of the time",
    "- `registration_date`: a date between 2020-01-01 and 2025-10-30, as `YYYY-MM-DD` text", "",
    "The tools are rand-engine (this library), DuckDB SQL (one `SELECT`), hand-written NumPy + pyarrow "
    "(code written for this test, with no data generator library), and Faker and Mimesis (Python libraries of "
    "realistic fake data, which make every value in Python). Faker and Mimesis are asked for a column at a time: "
    "their own methods give the ids, ages and cities, and their own choice method picks days and true/false values "
    "from a prepared list (the NumPy code takes its days from such a list too). `total_spent` comes from each "
    "library's random generator.", "",
    "Each tool draws its own random values, so the files differ in content but not in columns or ranges. "
    "Parquet files are Snappy-compressed. In CSV, rand-engine and the NumPy code put quotes around text; the others do "
    "not, so their files are a little smaller.", "",
    "Every measurement runs in a new Python process. The clock starts after the libraries are imported and stops when "
    "the file is closed or the last record has been read. Peak memory is the most memory that process held, "
    "imports included (every process imports NumPy). Seconds are the mean of the runs; `100,000,000` rows are run once. "
    "rows/µs is rows per microsecond (millionths of a second): higher is quicker. 1 MB is 1,000,000 bytes.", "",
    "In the records test, each row is a Python dict that is read and dropped. rand-engine's records carry one key "
    "more than the others, `timestamp_created`, so it does a little more work there.", "",
    "To repeat the run, clone the repository, install it with DuckDB, Mimesis and Faker, and run "
    "`python benchmarks/endtoend.py --out out/`. For a run of minutes, `python benchmarks/endtoend.py --small --out out/` "
    "times only rand-engine and the NumPy code at 1,000,000 rows, without the chunk size curve, and needs no DuckDB, "
    "Faker or Mimesis. To time rand-engine on your own machine, run `rand-engine benchmark`.", "",
    "## Machine and versions", "",
    "| item | value |", "|---|---|",
    f"| commit | `{data['commit']}` |",
    f"| CPU | {machine['cpu']} |",
    f"| cores | {machine['cores']} |",
    f"| memory | {'—' if memory is None else f'{memory / 1e9:.1f} GB'} |",
    f"| operating system | {machine['os']} |",
    f"| runner | {machine['runner']} |",
    *[f"| {name} | {version} |" for name, version in versions.items()], "",
    "## Settings", "",
    "| tool | threads | memory limit |", "|---|--:|--:|",
    *[f"| {LABELS[tool]} | {s['threads'] or '—'} | {s['memory_limit'] or '—'} |" for tool, s in data["tools"].items()], "",
    "DuckDB may use every thread of the runner; rand-engine uses one. To write a file, DuckDB first creates a table "
    "of row numbers, inside the timed part, and runs with `preserve_insertion_order` off: the query then spreads over "
    "its threads. In the records test one Python thread reads the rows, so more threads help little.", "",
    "`—` means no limit was set. rand-engine's 1GB is its default: it writes a larger table in chunks.", "",
  ]
  if at_10m:
    page += [
      "The two charts compare the tools at 10,000,000 rows. Their figures are in the tables below.", "",
      "![Rows per microsecond of each tool at 10,000,000 rows, by output](bench-rows-per-us.svg)", "",
      "![Peak memory in MB of each tool at 10,000,000 rows, by output](bench-peak-memory.svg)", "",
    ]
  for output in OUTPUTS:
    mine = [c for c in cells if c["output"] == output]
    measured = sorted((c for c in mine if c["samples"]), key=lambda c: (c["rows"], list(LABELS).index(c["tool"])))
    ours = {c["rows"]: c for c in measured if c["tool"] == "rand-engine"}
    losses = [_loss(c, ours[c["rows"]]) for c in measured
              if c["rows"] in ours and _figures(c)[1] < _figures(ours[c["rows"]])[1]]
    page += [f"## {TITLES[output]}", "", *_table("tool", [_row(LABELS[c["tool"]], c) for c in measured])]
    if ours:
      page += [*(losses or ["No other tool was quicker than rand-engine."]), ""]
    gaps = [f"- {LABELS.get(c['tool'], c['tool'])}, {c['rows']:,} rows: {c['reason']}" for c in mine if not c["samples"]]
    if gaps:
      page += ["Not measured:", "", *gaps, ""]
  if data["curve"]:
    page += [
      "## Chunk size", "",
      "`maxRowsPerBatch` is how many rows rand-engine generates and writes at a time; `one frame` is the whole table "
      "at once. Here rand-engine writes 10,000,000 rows to Parquet. The tables above set no chunk size: rand-engine "
      "picks one from its memory limit.", "",
      "![Rows per microsecond of rand-engine by chunk size](bench-chunk-curve.svg)", "",
      *_table("maxRowsPerBatch", [_row(chunk_name(c["chunk_rows"]), c) for c in curve]),
      *[f"- {chunk_name(c['chunk_rows'])}: {c['reason']}" for c in data["curve"] if not c["samples"]], "",
    ]
  page += [
    "## Raw data", "",
    "- [benchmark.json](benchmark.json): every run of every cell on this page.",
    f"- [Internal speed record]({REPOSITORY}/benchmarks/record/BENCHMARKS.md): rand-engine against its own "
    "previous release, on the methods that release can run.",
    f"- [speed.py]({REPOSITORY}/benchmarks/speed.py): the program that writes that record.", "",
  ]
  return {
    "benchmark.md": "\n".join(page),
    "bench-rows-per-us.svg": _bars("Rows per microsecond at 10,000,000 rows (longer is quicker)", bars(2, 3)),
    "bench-peak-memory.svg": _bars("Peak memory in MB at 10,000,000 rows (shorter is less)", bars(3, None)),
    "bench-chunk-curve.svg": _bars("Rows per microsecond by chunk size (longer is quicker)",
                                   [(chunk_name(c["chunk_rows"]), round(_figures(c)[2], 3) if c["samples"] else None)
                                    for c in data["curve"]]),
  }


def main(argv=None) -> None:
  """Run the grid into ``--out``, render a stored JSON (``--render``), or run one sample (``--cell``)."""
  p = argparse.ArgumentParser(description=main.__doc__)
  p.add_argument("--out", default="out/")
  p.add_argument("--small", action="store_true", help="only rand-engine and NumPy at 1,000,000 rows, no chunk curve")
  p.add_argument("--budget-minutes", type=float, default=90, help="no cell is started after this")
  p.add_argument("--render", metavar="FILE", help="render this benchmark.json into --out")
  p.add_argument("--cell", nargs=3, metavar=("TOOL", "OUTPUT", "ROWS"), help=argparse.SUPPRESS)
  p.add_argument("--dir", help=argparse.SUPPRESS)
  p.add_argument("--chunk", type=int, help=argparse.SUPPRESS)
  a = p.parse_args(argv)
  if a.cell:
    try:
      _child(a.cell[0], a.cell[1], int(a.cell[2]), a.dir, a.chunk)
    except Exception as error:  # one line: the parent records it as the cell's reason
      sys.exit(f"{type(error).__name__}: {(str(error).strip().splitlines() or [''])[0]}")
  elif a.render:
    _write_page(json.loads(Path(a.render).read_text(encoding="utf-8")), Path(a.out))
  else:
    cells = [c for c in grid() if not a.small or (c[0] in ("rand-engine", "numpy") and c[2] == SIZES[0])]
    run(cells, [] if a.small else list(CHUNKS), a.out, a.budget_minutes)


if __name__ == "__main__":
  main()
