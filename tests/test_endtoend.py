import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

import benchmarks.endtoend as harness

DOCS = Path(__file__).parents[1] / "docs"

ALL = ("parquet", "csv", "json", "records")
PLANNED = {
  "rand-engine": {10**6: ALL, 10**7: ALL, 10**8: ("parquet", "csv", "records")},
  "duckdb": {10**6: ALL, 10**7: ALL, 10**8: ("parquet", "csv", "records")},
  "numpy": {10**6: ALL, 10**7: ALL, 10**8: ("records",)},
  "faker": {10**6: ALL, 10**7: (), 10**8: ()},
  "mimesis": {10**6: ALL, 10**7: (), 10**8: ()},
}


@pytest.mark.parametrize("output", ALL)
@pytest.mark.parametrize("tool", ["rand-engine", "numpy"])
def test_a_cell_is_timed_weighed_and_counted_in_its_own_child(tool, output):
  cell = harness.run_cell(tool, output, 1000)
  assert cell["reason"] is None
  [sample] = cell["samples"]
  assert sample["seconds"] > 0 and sample["rows"] == 1000
  assert sample["peak_bytes"] > 0 if harness.resource else sample["peak_bytes"] is None


def test_a_child_that_fails_gives_a_reason_and_the_run_still_writes_its_json(tmp_path):
  harness.run([("nope", "csv", 10, None)], [], tmp_path, 5)
  [cell] = json.loads((tmp_path / "benchmark.json").read_text(encoding="utf-8"))["cells"]
  assert cell["samples"] == [] and cell["reason"] == "KeyError: 'nope'"


def test_a_spent_budget_names_every_cell_it_did_not_start(tmp_path):
  harness.run([("rand-engine", "csv", 10, None)], [None], tmp_path, 0)
  data = json.loads((tmp_path / "benchmark.json").read_text(encoding="utf-8"))
  spent = "not run: the run's time budget was spent"
  assert [(c["samples"], c["reason"]) for c in data["cells"] + data["curve"]] == [([], spent)] * 2


def test_the_planned_grid_is_every_tool_output_and_size_with_a_reason_for_each_gap():
  grid = harness.grid()
  assert len(grid) == 60
  assert {(tool, output, rows) for tool, output, rows, _ in grid} == {
    (tool, output, rows) for tool in PLANNED for output in ALL for rows in (10**6, 10**7, 10**8)}
  assert {(tool, output, rows) for tool, output, rows, reason in grid if reason is None} == {
    (tool, output, rows) for tool, sizes in PLANNED.items() for rows, outputs in sizes.items() for output in outputs}
  assert all(reason for tool, output, rows, reason in grid if output not in PLANNED[tool][rows])


def _cell(tool, output, seconds=None, reason=None, rows=10**6, chunk=None):
  samples = [] if seconds is None else [{"seconds": seconds, "peak_bytes": 250_000_000, "rows": rows}]
  return {"tool": tool, "output": output, "rows": rows, "chunk_rows": chunk, "samples": samples, "reason": reason}


def test_the_page_prints_who_was_quicker_each_gap_the_settings_and_the_machine():
  data = {
    "commit": "abc123",
    "machine": {"cpu": "Example CPU 9000", "cores": 4, "memory_bytes": 16_000_000_000, "os": "Linux-x", "runner": "local"},
    "versions": {"python": "3.12.0", "rand-engine": "0.8.2", "duckdb": "2.0.1"},
    "tools": {"rand-engine": {"threads": 1, "memory_limit": "1GB"}, "duckdb": {"threads": 4, "memory_limit": "1GB"}},
    "cells": [_cell("rand-engine", "parquet", 3.0), _cell("duckdb", "parquet", 1.0),
              _cell("numpy", "parquet", reason="killed (exit -9)")],
    "curve": [_cell("rand-engine", "parquet", 3.0, chunk=10_000)],
  }
  page = harness.render(data)["benchmark.md"]
  assert "| DuckDB SQL | 1,000,000 | 1 | 1.00 | 1.000 | 250 |" in page
  assert "DuckDB SQL was 3.0× quicker than rand-engine at 1,000,000 rows." in page
  assert "- hand-written NumPy + pyarrow, 1,000,000 rows: killed (exit -9)" in page
  assert "| rand-engine | 1 | 1GB |" in page and "| DuckDB SQL | 4 | 1GB |" in page
  for text in ("abc123", "Example CPU 9000", "16.0 GB", "3.12.0", "0.8.2", "2.0.1"):
    assert text in page


@pytest.mark.parametrize("platform, peak", [("linux", 2_048_000), ("darwin", 2_000)])
def test_peak_memory_is_in_bytes_where_the_system_counts_kilobytes_and_where_it_counts_bytes(monkeypatch, platform, peak):
  usage = SimpleNamespace(ru_maxrss=2_000)
  monkeypatch.setattr(harness, "resource", SimpleNamespace(RUSAGE_SELF=0, getrusage=lambda who: usage))
  monkeypatch.setattr(harness.sys, "platform", platform)
  assert harness._peak_bytes() == peak


@pytest.mark.parametrize("code, stderr, reason", [
  (-9, "a warning\n", "the system stopped it (signal 9), most often for lack of memory"),
  (-6, "a warning\nassertion failed\n", "assertion failed"),
  (-15, "", "it ended on signal 15 with no message"),
  (3, "", "it ended with exit code 3 and no message"),
])
def test_a_stopped_child_keeps_its_last_message_unless_the_system_killed_it(monkeypatch, code, stderr, reason):
  monkeypatch.setattr(harness.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=code, stderr=stderr, stdout=""))
  assert harness.run_cell("numpy", "csv", 10)["reason"] == reason


@pytest.mark.parametrize("tool, output, rows, reason", [
  ("numpy", "parquet", 10**8, "builds the whole table in memory; not run at this size"),
  ("faker", "csv", 10**7, "makes every value in Python, so it takes much longer; not run above 1,000,000 rows"),
  ("mimesis", "records", 10**8, "measured at 1,000,000 rows only"),
  ("faker", "records", 10**7, "measured at 1,000,000 rows only"),
])
def test_a_gap_reason_says_what_is_true_of_that_tool_and_output(tool, output, rows, reason):
  assert (tool, output, rows, reason) in harness.grid()


@pytest.mark.parametrize("seconds, sentence", [
  (0.96, "DuckDB SQL was quicker than rand-engine by less than 5% at 1,000,000 rows."),
  (0.8, "DuckDB SQL was 1.2× quicker than rand-engine at 1,000,000 rows."),
])
def test_a_near_tie_is_not_printed_as_a_ratio(seconds, sentence):
  data = {
    "commit": "abc", "machine": {"cpu": "c", "cores": 4, "memory_bytes": None, "os": "o", "runner": "local"},
    "versions": {}, "tools": {}, "curve": [],
    "cells": [_cell("rand-engine", "csv", 1.0), _cell("duckdb", "csv", seconds)],
  }
  assert sentence in harness.render(data)["benchmark.md"]


@pytest.mark.parametrize("seconds, samples, sentence", [
  (0.93, 1, "- DuckDB SQL and rand-engine were close at 100,000,000 rows (one run each)."),
  (0.93, 3, "- DuckDB SQL was 1.1× quicker than rand-engine at 100,000,000 rows."),
  (0.9, 1, "- DuckDB SQL was 1.1× quicker than rand-engine at 100,000,000 rows."),
])
def test_a_small_lead_from_one_run_is_written_as_close(seconds, samples, sentence):
  cells = [_cell("rand-engine", "parquet", 1.0, rows=10**8), _cell("duckdb", "parquet", seconds, rows=10**8)]
  for cell in cells:
    cell["samples"] *= samples
  data = {
    "commit": "abc", "machine": {"cpu": "c", "cores": 4, "memory_bytes": None, "os": "o", "runner": "local"},
    "versions": {}, "tools": {}, "curve": [], "cells": cells,
  }
  assert sentence in harness.render(data)["benchmark.md"]


def test_the_page_says_the_record_compares_only_what_the_previous_release_can_run():
  page = (DOCS / "benchmark.md").read_text(encoding="utf-8")
  assert "against its own previous release, on the methods that release can run." in page


def test_the_small_mode_runs_rand_engine_and_numpy_at_1000000_rows_and_no_curve(monkeypatch, tmp_path):
  ran = []

  def run_cell(tool, output, rows, chunk=None, runs=1):
    ran.append((tool, output, rows, chunk, runs))
    return _cell(tool, output, 1.0, rows=rows)

  monkeypatch.setattr(harness, "run_cell", run_cell)
  harness.main(["--small", "--out", str(tmp_path)])
  assert sorted(ran) == sorted((tool, output, 10**6, None, 3) for tool in ("rand-engine", "numpy") for output in ALL)
  data = json.loads((tmp_path / "benchmark.json").read_text(encoding="utf-8"))
  assert len(data["cells"]) == 8 and data["curve"] == []
  page = (tmp_path / "benchmark.md").read_text(encoding="utf-8")
  assert "python benchmarks/endtoend.py --small --out out/" in page
  for absent in ("The two charts", "![", "## Chunk size", "maxRowsPerBatch"):
    assert absent not in page


def test_the_committed_json_renders_the_committed_page_and_charts_byte_for_byte():
  rendered = harness.render(json.loads((DOCS / "benchmark.json").read_text(encoding="utf-8")))
  for name, text in rendered.items():
    assert text == (DOCS / name).read_text(encoding="utf-8"), name


def test_the_page_links_the_program_that_writes_the_record():
  page = (DOCS / "benchmark.md").read_text(encoding="utf-8")
  assert re.search(r"\]\([^)\s]*benchmarks/speed\.py\)", page)
