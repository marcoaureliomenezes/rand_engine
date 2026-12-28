import json
import os
import sys
import time
from pathlib import Path

import pytest

import benchmarks.speed as speed
from benchmarks.speed import baseline, check_tree, compare, parse_reply, plan_keys, run, Worker
from rand_engine.validators.catalog import METHOD_CATALOG

BASE = [
  {"method": "integer", "rows": 10**6, "get_df_s": 1.0},
  {"sink": "csv", "rows": 10**6, "sink_s": 2.0},
]


@pytest.mark.parametrize("head, failed", [
  ([{"method": "integer", "rows": 10**6, "get_df_s": 1.29}], []),
  ([{"method": "integer", "rows": 10**6, "get_df_s": 1.3}], []),
  ([{"method": "integer", "rows": 10**6, "get_df_s": 1.31}], [("integer", 10**6)]),
  ([{"sink": "csv", "rows": 10**6, "sink_s": 2.58}], []),
  ([{"sink": "csv", "rows": 10**6, "sink_s": 2.62}], [("csv", 10**6)]),
])
def test_compare_fails_only_head_over_base_ratio_above_1_3(head, failed):
  assert compare(head, BASE) == (failed, [])


def test_compare_reports_row_the_base_lacks_without_failing():
  head = [{"method": "uuid4", "rows": 10**7, "get_df_s": 99.0}]
  assert compare(head, BASE) == ([], [("uuid4", 10**7)])


def test_compare_gates_ab_records_on_their_own_base_times():
  records = [{"method": "integer", "rows": 10, "get_df_s": 1.31, "base_get_df_s": 1.0},
             {"sink": "csv", "rows": 10, "sink_s": 1.29, "base_sink_s": 1.0},
             {"method": "uuid4", "rows": 10, "get_df_s": 5.0}]
  assert compare(records, baseline(records)) == ([("integer", 10)], [("uuid4", 10)])


@pytest.mark.parametrize("method, rows, failed", [
  ("weighted_choice", 10**6, False), ("weighted_choice", 10**7, False),
  ("weighted_choice_map", 10**6, False), ("weighted_choice_map", 10**7, False),
  ("integer", 10**6, True), ("integer", 10**7, True), ("choice_map", 10**7, True), ("poisson", 10**6, True),
])
def test_a_row_of_the_named_set_passes_at_twice_its_base_and_a_row_outside_it_fails(method, rows, failed):
  record = {"method": method, "rows": rows, "get_df_s": 2.0, "base_get_df_s": 1.0}
  assert compare([record], baseline([record])) == ([(method, rows)] if failed else [], [])


def test_render_states_the_exempt_set():
  record = {"method": "weighted_choice", "rows": 10**6, "get_df_s": 2.0, "base_get_df_s": 1.0, "rows_per_us": 0.5}
  md = speed.render({"commit": "h", "base_commit": "b", "python": "3", "numpy": "2", "runner": "r", "records": [record]}, {}, None)
  assert "`weighted_choice`, `weighted_choice_map`" in md and "exempt from the base gate until the 1.0.0 tag" in md


def test_existing_same_method_regression_limit_remains_1_3():
  assert speed.LIMIT == 1.3


def test_benchmark_inventory_covers_every_numpy_catalog_method():
  expected = {name for name, spec in METHOD_CATALOG.items() if "numpy" in spec.engines}
  assert set(speed.SAMPLE_KWARGS) == expected


def test_modifier_benchmark_inventory_is_literal():
  assert getattr(speed, "MODIFIERS", None) == {
    "null_rate": {"method": "integer", "null_rate": 0.1},
    "anomaly_rate": {
      "method": "integer",
      "anomaly_rate": 0.1,
      "anomaly_values": [-1],
    },
    "fk_null_rate": {"method": "fk", "null_rate": 0.1},
  }
  assert getattr(speed, "MODIFIER_LIMIT", None) == {"null_rate": 1.75, "anomaly_rate": 2.5, "fk_null_rate": 1.75}


def mod_records(null_s, anomaly_s):
  # overhead = modified - unmodified integer (2.0 s); limit = factor * 2.0: null 3.5, anomaly 5.0, exact in binary
  return [
    {"method": "integer", "rows": 10**4, "get_df_s": 2.0},
    {"modifier": "null_rate", "method": "integer", "rows": 10**4, "get_df_s": null_s},
    {"modifier": "anomaly_rate", "method": "integer", "rows": 10**4, "get_df_s": anomaly_s},
  ]


def test_modifier_overhead_passes_at_its_limit_times_the_unmodified_column_and_fails_only_over():
  assert speed.compare_modifiers(mod_records(5.5, 7.0)) == []
  assert speed.compare_modifiers(mod_records(5.501, 7.0)) == [("null_rate", 10**4)]
  assert speed.compare_modifiers(mod_records(5.5, 7.001)) == [("anomaly_rate", 10**4)]


@pytest.mark.parametrize("null_s, flagged", [(5.5, []), (5.501, [("fk_null_rate", 10**4)])])
def test_a_nullable_fk_is_flagged_only_over_its_limit_times_the_unmodified_fk(null_s, flagged):
  records = [{"method": "fk", "rows": 10**4, "get_df_s": 2.0},
             {"modifier": "fk_null_rate", "method": "fk", "rows": 10**4, "get_df_s": null_s}]
  assert speed.compare_modifiers(records) == flagged


def test_serve_gives_the_fk_row_its_modifier_fields_on_the_fk_column(monkeypatch):
  built = []

  class Stub:
    @classmethod
    def from_dataset(cls, doc, table, seed=None):
      built.append((doc["tables"]["c"]["columns"]["c"], seed))
      return cls()
    def get_df(self): return None

  monkeypatch.setattr("rand_engine.main.data_generator.DataGenerator", Stub)
  assert speed.serve({"row": "fk", "rows": 1000, "modifier": "fk_null_rate"})["s"] >= 0
  assert built == [({"method": "fk", "references": "p.k", "null_rate": 0.1}, 42)]


def test_official_run_exits_non_zero_naming_the_modifier_over_the_unmodified_column(tmp_path):
  class ModifierWorker:
    keys = ("integer",)
    returncode = None

    def ask(self, request):
      if "extra" in request: return {**request, "core_s": 0.5, "peak_mib": 2.0}
      if "modifier" not in request: return {**request, "s": 1.0}
      return {**request, "s": {"null_rate": 2.75, "anomaly_rate": 3.501}[request["modifier"]]}

    def reason(self):
      return "unexpected worker failure"

  with pytest.raises(SystemExit) as caught:
    speed.run(ModifierWorker(), None, [10**4], tmp_path, "no base tree")
  report = json.loads((tmp_path / "benchmarks.json").read_text(encoding="utf-8"))
  modifiers = [r for r in report["records"] if "modifier" in r]
  assert [(r["modifier"], r["get_df_s"]) for r in modifiers] == [("null_rate", 2.75), ("anomaly_rate", 3.501)]
  assert all("draws_s" not in r for r in modifiers)
  message = str(caught.value)
  assert "anomaly_rate" in message and "null_rate" not in message and "modifier" in message and "2.5" in message


def test_check_tree_exits_3_on_a_foreign_rand_engine():
  with pytest.raises(SystemExit) as e:
    check_tree("/head/rand_engine/__init__.py", "/base")
  assert e.value.code == 3


def test_check_tree_accepts_the_expected_tree():
  check_tree("/base/rand_engine/__init__.py", "/base")


def test_check_tree_accepts_a_relative_expected_tree(tmp_path, monkeypatch):
  (tmp_path / "head").mkdir()
  monkeypatch.chdir(tmp_path / "head")
  check_tree(f"{tmp_path}/base/rand_engine/__init__.py", "../base")


def test_plan_keys_marks_base_only_deleted_and_head_only_added():
  assert plan_keys(["integer", "uuid4"], ["integer", "uuid4"], ["integer", "gone"]) == (
    ["integer", "uuid4"], {"gone": "deleted in head", "uuid4": "added in head"})


def test_plan_keys_exits_naming_a_head_method_sample_kwargs_lacks():
  with pytest.raises(SystemExit) as e:
    plan_keys(["integer"], ["integer", "new_method"], ["integer"])
  assert e.value.code == "SAMPLE_KWARGS lacks map_methods keys: ['new_method']"


@pytest.mark.parametrize("line, reply", [
  ('{"row": "csv", "rows": 10, "s": 1.5}\n', {"row": "csv", "rows": 10, "s": 1.5}),
  ('{"row": "csv", "rows": 11, "s": 1.5}\n', None),
  ('{"row": "json", "rows": 10, "s": 1.5}\n', None),
  ("Segmentation fault\n", None),
  ("", None),
])
def test_parse_reply_treats_unparseable_or_unechoed_lines_as_death(line, reply):
  assert parse_reply({"row": "csv", "rows": 10}, line) == reply


class Fake:
  """An in-process worker: logs every request, answers s from bases (base) or heads (head), extras {core_s, peak_mib}."""

  def __init__(self, name, log, keys=("integer",), fail=None, returncode=None, heads=(1.2, 1.2, 3.0), bases=(1.0, 1.0, 1.0)):
    self.name, self.log, self.keys, self.fail, self.returncode, self.heads, self.bases = name, log, keys, fail or {}, returncode, heads, bases

  def ask(self, req):
    if "modifier" not in req: self.log.append((self.name, req))
    if (len(self.log), self.name) in self.fail: return self.fail[(len(self.log), self.name)]
    if "extra" in req: return {**req, "core_s": 0.5, "peak_mib": 2.0}
    side, times = ("B", self.bases) if self.name == "B" else ("H", self.heads)
    return {**req, "s": times[sum(n == side and r == req for n, r in self.log) % 3]}

  def reason(self):
    return "MemoryError: boom"


@pytest.mark.parametrize("bases, heads, failure", [
  ((1.0, 1.0, 1.0), (1.0, 1.5, 1.5), None),
  ((1.0, 1.0, 1.0), (1.4, 1.5, 1.6), "over 1.3x base: [('integer', 10)]"),
  ((1.0, 3.0, 3.0), (1.4, 1.5, 1.6), "over 1.3x base: [('integer', 10)]"),
])
def test_run_judges_a_row_by_its_quickest_base_and_head_samples(tmp_path, monkeypatch, bases, heads, failure):
  log = []
  monkeypatch.setattr("benchmarks.speed.SINKS", ())
  monkeypatch.setattr("benchmarks.speed.MODIFIERS", {})
  if failure is None: ab(log, Fake("B", log, bases=bases), Fake("H", log, heads=heads), out=tmp_path)
  else:
    with pytest.raises(SystemExit) as e: ab(log, Fake("B", log, bases=bases), Fake("H", log, heads=heads), out=tmp_path)
    assert e.value.code == failure


def ab(log, base=None, head=None, error=None, out=None, sizes=(10,)):
  run(head or Fake("H", log), base, list(sizes), out, error)
  report = json.loads((out / "benchmarks.json").read_text(encoding="utf-8"))
  # Legacy A/B protocol tests inspect ordinary rows; modifier tests read the raw artifact directly.
  report["records"] = [record for record in report["records"] if "modifier" not in record]
  return report, (out / "BENCHMARKS.md").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def shas(monkeypatch):
  monkeypatch.setenv("HEAD_SHA", "h1"); monkeypatch.setenv("BASE_SHA", "b1"); monkeypatch.setenv("RUNNER_NAME", "r")


def test_run_alternates_six_timed_calls_per_row_then_head_extras_after_the_last_row(tmp_path):
  log = []
  report, md = ab(log, Fake("B", log), out=tmp_path)
  m, c = {"row": "integer", "rows": 10}, {"row": "csv", "rows": 10}
  assert log[:12] == [("B", m), ("H", m), ("B", m), ("H", m), ("B", m), ("H", m),
                      ("H", c), ("B", c), ("H", c), ("B", c), ("H", c), ("B", c)]
  assert len(log) == 5 * 6 + 1 and log[30] == ("H", {"extra": "integer", "rows": 10})
  assert report["commit"] == "h1" and report["base_commit"] == "b1"
  assert report["records"][0] == {"method": "integer", "rows": 10, "get_df_s": 1.2, "rows_per_us": 10 / 1.8e6,
                                  "base_get_df_s": 1.0, "core_s": 0.5, "peak_mib": 2.0}
  assert report["records"][1] == {"sink": "csv", "rows": 10, "sink_s": 1.2, "rows_per_us": 10 / 1.8e6, "base_sink_s": 1.0}
  assert "base rows 5/5\n" in md


def test_rendered_report_starts_with_front_matter_holding_a_50_to_160_character_description(tmp_path):
  _, md = ab([], Fake("B", []), out=tmp_path)
  head, sep, _ = md.removeprefix("---\n").partition("\n---\n")
  assert md.startswith("---\ndescription: ") and sep
  description = head.removeprefix("description: ").strip("\"'")
  assert "\n" not in head and 50 <= len(description) <= 160


def test_run_times_a_head_only_key_after_every_shared_row_with_no_base_request(tmp_path, monkeypatch):
  log = []
  monkeypatch.setattr("benchmarks.speed.SINKS", ())
  report, md = ab(log, Fake("B", log, keys=("integer", "boolean")), Fake("H", log, keys=("integer", "uuid4", "boolean")),
                  out=tmp_path)
  i, b, u = ({"row": k, "rows": 10} for k in ("integer", "boolean", "uuid4"))
  assert log == [("B", i), ("H", i), ("B", i), ("H", i), ("B", i), ("H", i),
                 ("H", b), ("B", b), ("H", b), ("B", b), ("H", b), ("B", b),
                 ("H", u), ("H", u), ("H", u),
                 ("H", {"extra": "integer", "rows": 10}), ("H", {"extra": "boolean", "rows": 10}),
                 ("H", {"extra": "uuid4", "rows": 10})]
  assert "base_get_df_s" not in report["records"][2] and report["records"][2]["core_s"] == 0.5
  assert "- `uuid4`: added in head\n" in md


def test_base_error_reply_leaves_that_row_absent_and_the_next_row_alternating(tmp_path):
  log = []
  report, md = ab(log, Fake("B", log, fail={(1, "B"): {"row": "integer", "rows": 10, "error": "ValueError: x"}}), out=tmp_path)
  assert [s for s, _ in log[:11]] == ["B", "H", "H", "H", "H", "B", "H", "B", "H", "B", "B"]
  assert "base_get_df_s" not in report["records"][0] and report["records"][1]["base_sink_s"] == 1.0
  assert "base rows 4/5\n- `integer`: base raised ValueError: x\n" in md


def test_a_row_the_base_refuses_keeps_one_line_of_its_multi_line_error(tmp_path):
  banner = "SpecValidationError: \n=====\nSPEC VALIDATION ERROR\n=====\n\n❌ Column 'c': unknown column key 'min'\n   Accepted keys: method\n"
  refusal = {"row": "integer", "rows": 10, "error": banner}
  log = []
  _, md = ab(log, Fake("B", log, fail={(1, "B"): refusal}), out=tmp_path)
  assert "base rows 4/5\n- `integer`: base raised ❌ Column 'c': unknown column key 'min'\n\n" in md


def test_base_eof_leaves_every_remaining_row_absent_with_base_pass_failed(tmp_path):
  log = []
  report, md = ab(log, Fake("B", log, fail={(8, "B"): None}), out=tmp_path)
  assert [s for s, _ in log].count("B") == 4
  assert [("base_get_df_s" in r or "base_sink_s" in r) for r in report["records"]] == [True, False, False, False, False]
  assert "base rows 1/5 · base pass failed: MemoryError: boom\n" in md


def test_no_base_tree_renders_every_row_absent(tmp_path):
  log = []
  with pytest.raises(SystemExit) as e:
    ab(log, None, error="no base tree for commit ''", out=tmp_path, sizes=(10, 20))
  assert e.value.code == "no row compared with the base"
  report = json.loads((tmp_path / "benchmarks.json").read_text(encoding="utf-8"))
  report["records"] = [record for record in report["records"] if "modifier" not in record]
  md = (tmp_path / "BENCHMARKS.md").read_text(encoding="utf-8")
  assert {s for s, _ in log} == {"H"}
  assert [(r.get("method") or r["sink"], r["rows"]) for r in report["records"]] == [
    ("integer", 10), ("integer", 20), ("csv", 10), ("parquet", 10), ("json", 10), ("stream_dict", 10)]
  assert "base rows 0/6 · base pass failed: no base tree for commit ''\n" in md


def test_base_returncode_3_exits_3_after_writing_the_table(tmp_path):
  log = []
  with pytest.raises(SystemExit) as e:
    ab(log, Fake("B", log, keys=None, returncode=3), out=tmp_path)
  assert e.value.code == 3
  assert "base pass failed: MemoryError: boom" in (tmp_path / "BENCHMARKS.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("head", [{"fail": {(2, "H"): None}}, {"keys": None}, {"keys": None, "returncode": 1},
                                  {"fail": {(2, "H"): {"row": "integer", "rows": 10, "error": "ValueError: x"}}}])
def test_head_error_or_eof_exits_non_zero(tmp_path, head):
  log = []
  with pytest.raises(SystemExit) as e:
    ab(log, Fake("B", log), Fake("H", log, **head), out=tmp_path)
  assert e.value.code not in (0, None, 3)
  assert not (tmp_path / "benchmarks.json").exists()


@pytest.mark.parametrize("head", [{"keys": None}, {"fail": {(2, "H"): None}}])
def test_head_worker_exit_3_exits_3(tmp_path, head):
  log = []
  with pytest.raises(SystemExit) as e:
    ab(log, Fake("B", log), Fake("H", log, returncode=3, **head), out=tmp_path)
  assert e.value.code == 3


def test_worker_on_a_foreign_rand_engine_exits_3_naming_the_tree(tmp_path):
  (tmp_path / "rand_engine").symlink_to(Path(__file__).parents[1] / "rand_engine")
  w = Worker(tmp_path)
  assert w.keys is None
  assert w.reason().endswith(f"expected tree {tmp_path}")
  assert w.returncode == 3


def test_worker_crashing_on_import_reports_its_last_stderr_line_and_exit_1(tmp_path):
  (tmp_path / "rand_engine").mkdir()
  (tmp_path / "rand_engine" / "__init__.py").write_text('raise RuntimeError("boom")\n', encoding="utf-8")
  w = Worker(tmp_path)
  assert (w.keys, w.reason(), w.returncode) == (None, "RuntimeError: boom", 1)


@pytest.mark.parametrize("row", ["integer", "fk"])
def test_serve_refuses_a_modifier_name_it_does_not_hold(row):
  assert "nope" not in speed.MODIFIERS
  with pytest.raises(KeyError):
    speed.serve({"row": row, "rows": 10, "modifier": "nope"})


def test_worker_hung_past_the_cap_is_killed_at_the_cap(tmp_path, monkeypatch):
  monkeypatch.setattr("benchmarks.speed.CAP_S", 1)
  (tmp_path / "rand_engine").mkdir()
  (tmp_path / "rand_engine" / "__init__.py").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
  t = time.monotonic()
  w = Worker(tmp_path)
  assert (w.keys, w.returncode) == (None, -9 if os.name != "nt" else 1)  # Windows kill = TerminateProcess(1)
  assert time.monotonic() - t < 10


def test_serve_times_a_plain_row_on_a_tree_without_the_catalog_module(monkeypatch):
  monkeypatch.setitem(sys.modules, "rand_engine.validators.catalog", None)
  assert speed.serve({"row": "uuid4", "rows": 10})["s"] > 0


def test_serve_times_the_fk_row_on_this_tree():
  assert speed.serve({"row": "fk", "rows": 1000})["s"] > 0


def test_serve_builds_the_hand_fk_form_when_the_class_has_no_from_dataset(monkeypatch):
  built = []

  class Stub:
    def __init__(self, spec, seed=None): built.append((spec, seed))
    def size(self, n): return self
    def get_df(self): return None

  monkeypatch.setattr("rand_engine.main.data_generator.DataGenerator", Stub)
  assert speed.serve({"row": "fk", "rows": 1000})["s"] >= 0
  assert built == [({"c": {"method": "fk", "parent": speed.PK, "parent_size": 1000}}, 42)]


def test_serve_resolves_the_date_text_time_variant_to_its_method_plus_the_override(monkeypatch):
  built = []

  class Stub:
    def __init__(self, spec, seed=None): built.append((spec, seed))
    def size(self, n): return self
    def get_df(self): return None

  monkeypatch.setattr("rand_engine.main.data_generator.DataGenerator", Stub)
  assert speed.serve({"row": "date_text_time", "rows": 1000})["s"] >= 0
  assert built == [({"c": {"method": "date_text", "start": "2020-01-01", "end": "2025-12-31",
                           "date_format": "%Y-%m-%d %H:%M:%S"}}, 42)]


def test_plan_keys_accepts_a_variant_whose_method_is_a_head_key():
  assert plan_keys(["date_text", "date_text_time"], ["date_text"], ["date_text"]) == (["date_text", "date_text_time"], {})


def test_run_times_a_variant_on_the_base_tree_when_base_has_the_method_but_not_the_variant(tmp_path, monkeypatch):
  log = []
  monkeypatch.setattr("benchmarks.speed.SINKS", ())
  monkeypatch.setattr("benchmarks.speed.MODIFIERS", {})
  report, _ = ab(log, Fake("B", log, keys=("date_text",)), Fake("H", log, keys=("date_text",)), out=tmp_path)
  v = {"row": "date_text_time", "rows": 10}
  assert ("B", v) in log
  assert [r["base_get_df_s"] for r in report["records"] if r["method"] == "date_text_time"] == [1.0]
  assert speed.compare([{"method": "date_text_time", "rows": 10, "get_df_s": 1.31, "base_get_df_s": 1.0}],
                       [{"method": "date_text_time", "rows": 10, "get_df_s": 1.0}]) == ([("date_text_time", 10)], [])


TERMINAL_HEAD = "e1bc55f103d4bc58b5afb006a4e06fcbec096c1d"
TERMINAL_BASE = "46ce1b1508406b7f071d45f5ad0d7c606106d116"


@pytest.fixture(scope="module")
def committed_report():
  return json.loads((Path(__file__).parents[1] / "benchmarks" / "record" / "benchmarks.json").read_text(encoding="utf-8"))


def test_committed_benchmark_artifact_names_the_final_feature_and_base_commits(committed_report):
  assert (committed_report["commit"], committed_report["base_commit"]) == (TERMINAL_HEAD, TERMINAL_BASE)


UNRECORDED = frozenset()  # (row, rows) keys added since the recorded head; a job that adds a row adds its key here


def inventory():
  sizes = (10**6, 10**7)
  return ({(m, n) for m in speed.SAMPLE_KWARGS for n in sizes}
          | {(s, sizes[0]) for s in speed.SINKS}
          | {(m, n) for m in speed.MODIFIERS for n in sizes}
          | {(v, n) for v in speed.VARIANTS for n in sizes})


def test_committed_benchmark_artifact_has_every_inventory_row_at_1m_and_10m(committed_report):
  assert sorted(map(speed.key, committed_report["records"])) == sorted(inventory() - UNRECORDED)


def test_every_unrecorded_key_is_an_inventory_key():
  assert UNRECORDED <= inventory()


def test_committed_benchmark_artifact_passes_every_repo_decider(committed_report):
  records = committed_report["records"]
  assert (speed.compare(records, speed.baseline(records))[0],
          speed.compare_modifiers(records)) == ([], [])
