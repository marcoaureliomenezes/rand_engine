import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from rand_engine.core._keys import Keys
from rand_engine.main.data_generator import DataGenerator
from tests.fixtures.f2_seed_oracle import null_rows, table_seed
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError

PK = {"method": "pk", "style": "sequence", "start": 1, "step": 1}


@pytest.mark.parametrize("size, start, step", [
  (10**4, 1, 1), (10**3, 10, 3), pytest.param(10**6, 1, 1, marks=pytest.mark.stress)])
def test_pk_sequence_is_start_plus_row_index(size, start, step):
  spec = {"id": {"method": "pk", "style": "sequence", "start": start, "step": step}}
  df = DataGenerator(spec).size(size).get_df()
  assert np.issubdtype(df["id"].dtype, np.integer)
  assert np.array_equal(df["id"].to_numpy(), start + np.arange(size) * step)


@pytest.mark.parametrize("parent_size, child_size", [(10**3, 10**4), pytest.param(10**4, 10**6, marks=pytest.mark.stress)])
def test_fk_values_sit_in_the_parent_pk_set(parent_size, child_size):
  dataset = {"tables": {"parent": {"rows": parent_size, "columns": {"id": PK}},
                        "child": {"rows": child_size, "columns": {"parent_id": {"method": "fk", "references": "parent.id"}}}}}
  parent = DataGenerator.from_dataset(dataset, "parent", seed=1).get_df()
  child = DataGenerator.from_dataset(dataset, "child", seed=2).get_df()
  assert child["parent_id"].isin(parent["id"]).all()
  assert child["parent_id"].nunique() > 1


def test_fk_depends_on_the_generator_seed():
  dataset = {"tables": {"parent": {"rows": 100, "columns": {"id": PK}},
                        "child": {"rows": 1000, "columns": {"parent_id": {"method": "fk", "references": "parent.id"}}}}}
  one, two = (DataGenerator.from_dataset(dataset, "child", seed=s).get_df()["parent_id"] for s in (1, 2))
  assert not one.equals(two)


def test_two_get_df_calls_return_identical_keys():
  spec = _keys(1000)
  generator = DataGenerator.from_dataset(spec, "child")
  first, second = generator.get_df(), generator.get_df()
  assert first["id"].equals(second["id"])
  assert first["parent_id"].equals(second["parent_id"])


PERMUTED = {"style": "permuted", "domain": 10**5, "start": 0}


def _pk(kwargs, size, seed=None):
  return DataGenerator({"id": {"method": "pk", **kwargs}}, seed=seed).size(size).get_df()["id"]


def test_pk_permuted_is_unique_inside_the_domain_and_not_monotone():
  ids = _pk(PERMUTED, 10**4).to_numpy()
  assert np.unique(ids).size == 10**4
  assert ids.min() >= 0 and ids.max() < 10**5
  assert not (np.all(np.diff(ids) > 0) or np.all(np.diff(ids) < 0))


@pytest.mark.parametrize("domain, key, head", [
  (10**5, 7, [82034, 95789, 91538, 47114, 29996, 52242]),
  (2000, 3, [482, 1695, 1486, 1257, 722, 1526])])
def test_pk_permuted_heads_are_pinned_by_domain_and_key(domain, key, head):
  assert _pk({"style": "permuted", "domain": domain, "key": key}, 6).tolist() == head


def test_pk_permuted_over_its_whole_domain_is_a_permutation_of_it():
  ids = _pk({"style": "permuted", "domain": 2000, "start": 5}, 2000).to_numpy()
  assert np.array_equal(np.sort(ids), np.arange(5, 2005))


@pytest.mark.stress
def test_pk_permuted_at_stress_size():
  ids = _pk({"style": "permuted", "domain": 10**7}, 10**6).to_numpy()
  assert np.unique(ids).size == 10**6 and ids.min() >= 0 and ids.max() < 10**7


def test_pk_permuted_near_int64_does_not_overflow():
  start, domain = 7, 10**15
  head = Keys.gen_pk(10**4, style="permuted", domain=domain, start=start)
  last = Keys.gen_pk(1, offset=10**15 - 1, style="permuted", domain=domain, start=start)
  ids = np.concatenate([head, last])
  assert np.unique(ids).size == 10**4 + 1
  assert ids.min() >= 7 and ids.max() < 7 + 10**15


@pytest.mark.parametrize("params", [
  {"style": "sequence", "start": 1, "format": "C-{:08d}"},
  {**PERMUTED, "format": "C-{:08d}"}])
def test_pk_format_renders_unique_strings(params):
  ids = _pk(params, 10**4)
  assert ids.nunique() == 10**4
  assert ids.str.fullmatch(r"C-\d{8}").all()


@pytest.mark.stress
@pytest.mark.parametrize("params", [{"start": 1}, {"style": "permuted", "domain": 10**7}])
def test_pk_format_at_stress_size(params):
  assert _pk({**params, "format": "C-{:08d}"}, 10**6).nunique() == 10**6


def test_pk_format_over_sequence_renders_the_literal_template():
  assert _pk({"start": 1, "format": "C-{:08d}"}, 3).tolist() == ["C-00000001", "C-00000002", "C-00000003"]


def test_pk_ignores_the_generator_seed_and_depends_on_the_key():
  seeded, unseeded = _pk(PERMUTED, 1000, seed=1), _pk(PERMUTED, 1000, seed=None)
  assert seeded.equals(unseeded)
  assert not seeded.equals(_pk({**PERMUTED, "key": 1}, 1000))


def test_pk_permuted_is_identical_across_processes():
  code = ("from rand_engine.main.data_generator import DataGenerator;"
          f"print(DataGenerator({{'id': {{'method': 'pk', **{PERMUTED!r}}}}}).size(1000).get_df()['id'].tolist())")
  other = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
  assert other.strip() == str(_pk(PERMUTED, 1000, seed=3).tolist())


def test_pk_permuted_past_its_domain_raises_naming_column_and_domain():
  with pytest.raises(RandEngineError, match=r"(?s)'id'.*domain 10\b"):
    _pk({"style": "permuted", "domain": 10}, 11)


@pytest.mark.parametrize("offset, start, step", [(2, 2**62, 2**61), (0, 2**63 + 10, -100), (0, 2**63 - 2, 1), (0, -2**63 + 1, -1), (np.int64(2), 2**62, 2**61)])
def test_pk_sequence_leaving_int64_raises(offset, start, step):
  with pytest.raises(RandEngineError, match="int64"):
    Keys.gen_pk(3, offset=offset, start=start, step=step)


SEQ, PERM = {"start": 1}, {"style": "permuted", "domain": 10**5, "key": 9}
FMT = {"start": 1, "format": "C-{:08d}"}


def _fk(parent_kwargs, parent_size, size, seed=2, skew=None, col="parent_id", born_before=None):
  kw = {"references": "parent.id"}
  if skew is not None:
    kw["skew"] = skew
  if born_before is not None:
    kw["born_before"] = born_before
  dataset = {"tables": {
    "parent": {"rows": parent_size, "columns": {"id": {"method": "pk", **parent_kwargs}}},
    "orders": {"rows": size, "columns": {col: {"method": "fk", **kw}}},
  }}
  return DataGenerator.from_dataset(dataset, "orders", seed=seed).get_df()[col]


EVENT_TIME = {
  "parent_start": 0,
  "parent_rate": 2,
  "child_start": 0.5,
  "child_rate": 1,
}


@pytest.mark.parametrize("parent_kwargs, skew, expected", [
  ({"start": 10}, None, [10, 10, 14]),
  ({"style": "permuted", "domain": 10, "key": 7}, None, [6, 0, 6]),
  ({"start": 10, "format": "P-{:03d}"}, None, ["P-010", "P-013", "P-012"]),
  ({"start": 10}, 1.2, [10, 11, 10]),
  ({"style": "permuted", "domain": 10, "key": 7}, 1.2, [6, 3, 0]),
  ({"start": 10, "format": "P-{:03d}"}, 1.2, ["P-011", "P-012", "P-014"]),
])
def test_event_time_fk_only_selects_parents_born_by_each_child(parent_kwargs, skew, expected):
  """An exactly coincident parent is eligible; later parent keys are not."""
  parent = _pk(parent_kwargs, 10)
  child = _fk(parent_kwargs, 10, 3, skew=skew, born_before=EVENT_TIME)
  assert all(value in parent.iloc[:limit].tolist() for value, limit in zip(child, [2, 4, 6]))
  assert child.tolist() == expected


def test_event_time_fk_accepts_the_first_parent_at_an_exactly_coincident_birth_time():
  first_parent_only = {
    "parent_start": 0,
    "parent_rate": 2,
    "child_start": 0,
    "child_rate": 1,
  }
  assert _fk({"start": 10}, 10, 1, born_before=first_parent_only).tolist() == [10]


@pytest.mark.parametrize("skew", [None, 1.2])
def test_event_time_fk_clamp_to_all_parents_preserves_the_ordinary_fk_vector(skew):
  all_parents_born = {
    "parent_start": 0,
    "parent_rate": 1,
    "child_start": 100,
    "child_rate": 1,
  }
  assert _fk(SEQ, 10, 6, skew=skew, born_before=all_parents_born).equals(_fk(SEQ, 10, 6, skew=skew))


def test_event_time_fk_refuses_a_child_with_no_eligible_parent_by_output_column():
  born_after_child = {
    "parent_start": 10,
    "parent_rate": 1,
    "child_start": 0,
    "child_rate": 1,
  }
  with pytest.raises(SpecValidationError) as error:
    _fk(SEQ, 10, 1, born_before=born_after_child)
  assert [(e["code"], e["path"]) for e in error.value.errors] == [("cannot_generate", "parent_id")]


def test_event_time_fk_is_seeded_and_continuous_through_parts_and_streams(tmp_path):
  """Uneven files and stream microbatches use the same source row indexes as one frame."""
  dataset = {"tables": {
    "parent": {"rows": 10, "columns": {"id": PK}},
    "orders": {"rows": 7, "columns": {"id": PK, "parent_id": {"method": "fk", "references": "parent.id", "born_before": EVENT_TIME}}},
  }}
  expected = DataGenerator.from_dataset(dataset, "orders", seed=31).get_df()
  assert expected.equals(DataGenerator.from_dataset(dataset, "orders", seed=31).get_df())

  path = tmp_path / "event-time-parts"
  DataGenerator.from_dataset(dataset, "orders", seed=31).write.format("parquet").option("numFiles", 3).save(str(path))
  _, written = _read_dir(path)
  assert written.equals(expected)

  small = {"tables": {**dataset["tables"], "orders": {**dataset["tables"]["orders"], "rows": 2}}}
  stream = DataGenerator.from_dataset(small, "orders", seed=31).stream_dict(10**6, 10**6)
  records = [next(stream) for _ in range(7)]
  assert [record["id"] for record in records] == expected["id"].tolist()
  assert [record["parent_id"] for record in records] == expected["parent_id"].tolist()


def test_event_time_fk_handles_huge_finite_inputs_and_row_indexes_without_overflow():
  """Finite public values remain valid when a far-offset child has every parent eligible."""
  huge_but_finite = {
    "parent_start": 0.0,
    "parent_rate": 1e-308,
    "child_start": 0.0,
    "child_rate": 1e-308,
  }
  parent = _pk({"start": 1}, 3)
  dataset = {"tables": {
    "parent": {"rows": 3, "columns": {"id": PK}},
    "orders": {"rows": 1, "columns": {"parent_id": {"method": "fk", "references": "parent.id", "born_before": huge_but_finite}}},
  }}
  frame = DataGenerator.from_dataset(dataset, "orders", seed=17)._batch_def(1, 2**62)()
  assert frame["parent_id"].iloc[0] in parent.tolist()


def test_event_time_fk_accepts_arbitrarily_large_builtin_integer_times():
  """A finite builtin integer time stays valid through validation and generation."""
  huge_integer = 10**400
  born_before = {
    "parent_start": -huge_integer,
    "parent_rate": 1,
    "child_start": 0,
    "child_rate": 1,
  }
  values = _fk({"start": 1}, 3, 4, born_before=born_before)
  assert set(values) <= {1, 2, 3}


def test_fk_without_event_time_keeps_its_pinned_values():
  assert _fk({"start": 0}, 1000, 6, seed=5, col="c").tolist() == [588, 980, 923, 156, 82, 874]


@pytest.mark.parametrize("parent_kwargs, parent_size, child_size", [
  (PERM, 10**3, 10**4), ({"style": "permuted", "domain": 10**3}, 10**3, 10**4), ({**PERM, "format": "C-{:08d}"}, 10**3, 10**4), (FMT, 10**3, 10**4),
  pytest.param(PERM, 10**4, 10**6, marks=pytest.mark.stress)])
def test_fk_over_permuted_and_string_parents_sits_in_the_parent_pk_set(parent_kwargs, parent_size, child_size):
  """An fk over permuted and formatted parents sits in the parent pk set."""
  parent = _pk(parent_kwargs, parent_size, seed=1)
  child = _fk(parent_kwargs, parent_size, child_size)
  assert child.isin(parent).all() and child.nunique() > 1


@pytest.mark.parametrize("parent_kwargs", [SEQ, PERM, FMT])
@pytest.mark.parametrize("parent_seed, child_seed", [(1, 2), (None, 2), (1, None)])
def test_fk_holds_across_generator_seeds(parent_kwargs, parent_seed, child_seed):
  assert _fk(parent_kwargs, 500, 10**4, seed=child_seed).isin(_pk(parent_kwargs, 500, seed=parent_seed)).all()


@pytest.mark.parametrize("parent_size, child_size", [(10**2, 10**4), pytest.param(10**3, 10**6, marks=pytest.mark.stress)])
def test_fk_uniform_references_every_parent(parent_size, child_size):
  assert set(_fk(SEQ, parent_size, child_size)) == set(range(1, parent_size + 1))


@pytest.mark.parametrize("parent_size, child_size, uniform_max", [
  (10**3, 10**4, 0.03), pytest.param(10**4, 10**6, 0.02, marks=pytest.mark.stress)])
def test_fk_skew_sends_children_to_scattered_hot_parents(parent_size, child_size, uniform_max):
  """Skew puts at least 20% of children on the top 1% of parents, scattered over the range; uniform stays under uniform_max."""
  top = parent_size // 100
  skewed = _fk(SEQ, parent_size, child_size, skew=1.2).value_counts()
  uniform = _fk(SEQ, parent_size, child_size).value_counts()
  assert skewed.iloc[:top].sum() >= 0.20 * child_size
  assert uniform.iloc[:top].sum() <= uniform_max * child_size
  hot_index = skewed.index[:top].to_numpy() - 1
  assert (hot_index < top).sum() < top / 2
  assert set(skewed.index) <= set(range(1, parent_size + 1))


def test_two_fk_columns_with_identical_kwargs_differ():
  """Two fk columns with identical kwargs pick different parents: the column name is hashed in."""
  kw = {"references": "parent.id"}
  dataset = {"tables": {"parent": {"rows": 1000, "columns": {"id": PK}},
                        "child": {"rows": 1000, "columns": {"a": {"method": "fk", **kw}, "b": {"method": "fk", **dict(kw)}}}}}
  df = DataGenerator.from_dataset(dataset, "child", seed=1).get_df()
  assert (df["a"] != df["b"]).mean() > 0.9


@pytest.mark.parametrize("skew, head", [(0, [267, 786, 227, 987, 287, 297]), (1.2, [927, 6, 6, 46, 580, 6]), (1.0, [1, 427, 657, 992, 566, 392])])
def test_fk_heads_are_pinned_by_seed_and_skew(skew, head):
  """Pins the gen_fk heads by seed and skew: the parent index and the seed crc32(key_seed/column/canonical kwargs)."""
  parent = {"method": "pk", "kwargs": {"start": 0}}
  assert Keys.gen_fk(6, parent=parent, parent_size=1000, skew=skew, key_seed=5, column="c").tolist() == head


@pytest.mark.parametrize("n, rank", [(1, 0), (2, 1), (10, 9)])
def test_zipf_rank_at_the_top_uniform_stays_inside_the_domain(n, rank):
  """Pins the top-of-domain rank literal: at u = 1 - 2**-53 the rank stays inside [0, n)."""
  assert Keys._zipf_rank(np.array([2**53 - 1], dtype=np.int64), n, 1.2).tolist() == [rank]


def test_fk_seed_mixes_the_fk_kwargs():
  """Parents differing only in start: without the kwargs in the seed, every value would shift by exactly 1."""
  zero, one = (Keys.gen_fk(1000, parent={"method": "pk", "kwargs": {"start": s}}, parent_size=1000, key_seed=5, column="c") for s in (0, 1))
  assert ((one - zero) != 1).mean() > 0.9


def test_fk_child_from_a_second_process_joins_the_parent_parquet(tmp_path):
  """A child generated in a second process joins the parent Parquet written by the first."""
  pk = {"method": "pk", **{**PERM, "format": "C-{:08d}"}}
  dataset = {"tables": {"parent": {"rows": 1000, "columns": {"id": pk}},
                        "child": {"rows": 10**4, "columns": {"pid": {"method": "fk", "references": "parent.id", "skew": 1.2}}}}}
  head = "from rand_engine.main.data_generator import DataGenerator as G;"
  for name in ("parent", "child"):
    code = head + f"G.from_dataset({dataset!r}, {name!r}, seed=1).get_df().to_parquet({str(tmp_path / name)!r})"
    subprocess.run([sys.executable, "-c", code], check=True)
  import pandas as pd
  parent, child = pd.read_parquet(tmp_path / "parent")["id"], pd.read_parquet(tmp_path / "child")["pid"]
  assert len(child) == 10**4 and child.isin(parent).all()


def test_pk_permuted_empty_batch_past_the_domain_is_empty():
  assert Keys.gen_pk(0, offset=20, style="permuted", domain=10).tolist() == []


def test_pk_sequence_empty_batch_at_the_int64_edge_is_empty():
  assert Keys.gen_pk(0, start=-2**63).tolist() == []


def test_pk_sequence_reaches_the_int64_minimum_exactly():
  assert Keys.gen_pk(3, start=-2**63 + 2, step=-1).tolist() == [-2**63 + 2, -2**63 + 1, -2**63]


def test_pk_sequence_numpy_int_size_leaving_int64_raises():
  with pytest.raises(RandEngineError, match="int64"):
    DataGenerator({"id": {"method": "pk", "start": 2**63 - 2}}).size(np.int64(3)).get_df()


def test_fk_over_a_parent_leaving_int64_raises():
  with pytest.raises(RandEngineError, match="int64"):
    _fk({"start": 2**63 - 5}, 100, 10)


def _keys(rows):
  return {"tables": {
    "parent": {"rows": 100, "columns": {"id": PK}},
    "child": {"rows": rows, "columns": {"id": PK, "parent_id": {"method": "fk", "references": "parent.id"}}},
  }}


def _fake_clock(monkeypatch):
  from types import SimpleNamespace
  from rand_engine.file_handlers import _writer_stream
  clock = {"now": 0.0}
  def sleep(seconds): clock["now"] += seconds
  monkeypatch.setattr(_writer_stream, "time", SimpleNamespace(time=lambda: clock["now"], monotonic=lambda: clock["now"], sleep=sleep))


def _read_dir(path):
  import glob
  import pandas as pd
  files = glob.glob(f"{path}/*")
  return len(files), pd.concat([pd.read_parquet(f) for f in files]).sort_values("id", ignore_index=True)


def test_stream_dict_keys_continue_across_microbatches():
  """Ten stream_dict microbatches of 100 records carry the keys of one 1000-row get_df."""
  generator = DataGenerator.from_dataset(_keys(100), "child", seed=7)
  stream = generator.stream_dict(min_throughput=10**6, max_throughput=10**6)
  records = [next(stream) for _ in range(1000)]
  batch = DataGenerator.from_dataset(_keys(1000), "child", seed=7).get_df()
  assert [r["id"] for r in records] == list(range(1, 1001))
  assert [r["parent_id"] for r in records] == batch["parent_id"].tolist()


def test_write_stream_keys_continue_across_microbatches(tmp_path, monkeypatch):
  """writeStream into 10 files carries ids 1..1000 and the parent_id of one 1000-row get_df"""
  _fake_clock(monkeypatch)
  path = tmp_path / "stream"
  DataGenerator.from_dataset(_keys(100), "child", seed=7).writeStream.format("parquet").option("timeout", 9.5).trigger(1).start(str(path))
  num_files, written = _read_dir(f"{path}")
  batch = DataGenerator.from_dataset(_keys(1000), "child", seed=7).get_df()
  assert num_files == 10
  assert written["id"].tolist() == list(range(1, 1001))
  assert written["parent_id"].tolist() == batch["parent_id"].tolist()


def test_streamed_child_fk_sits_in_the_parent_pk_set():
  """A streamed child's fk values past its first microbatch stay in parent rows [0, 100)."""
  child = DataGenerator.from_dataset(_keys(50), "child", seed=3).stream_dict(min_throughput=10**6, max_throughput=10**6)
  values = {next(child)["parent_id"] for _ in range(500)}
  assert values <= set(range(1, 101)) and len(values) > 50


def test_save_over_num_files_continues_keys_across_files(tmp_path):
  """One save split into 4 uneven files, read back, holds pks 1..1003 once each; the child's fks sit in the parent set."""
  path = tmp_path / "keys"
  DataGenerator.from_dataset(_keys(1003), "child", seed=7).write.format("parquet").option("numFiles", 4).save(str(path))
  num_files, written = _read_dir(f"{path}")
  assert num_files == 4
  assert written["id"].tolist() == list(range(1, 1004))
  assert written["parent_id"].isin(range(1, 101)).all()


def test_spec_with_keys_is_unchanged_by_generation(tmp_path):
  """get_df, a stream_dict microbatch and a batch write leave the input spec dict unchanged."""
  import copy
  spec = {"tables": {
    "parent": {"rows": 100, "columns": {"id": PK}},
    "child": {"rows": 10, "columns": {"id": {"method": "pk", "style": "permuted", "domain": 10**4, "format": "C-{:05d}"},
                                      "parent_id": {"method": "fk", "references": "parent.id"}}},
  }}
  before = copy.deepcopy(spec)
  generator = DataGenerator.from_dataset(spec, "child", seed=1)
  generator.get_df()
  next(generator.stream_dict(min_throughput=10**6, max_throughput=10**6))
  generator.write.format("parquet").option("numFiles", 2).save(str(tmp_path / "spec"))
  assert spec == before


def _customers_orders(customers=1000, orders=5000):
  return {"tables": {
    "customers": {"rows": customers, "columns": {"customer_id": {"method": "pk", "start": 1}}},
    "orders": {"rows": orders, "columns": {"order_id": {"method": "pk"},
                                           "customer_id": {"method": "fk", "references": "customers.customer_id"}}},
  }}


@pytest.mark.parametrize("seed", [1, None])
def test_dataset_fks_read_back_from_parquet_have_no_orphan(seed, tmp_path):
  import pandas as pd
  dataset = _customers_orders()
  for table in ("customers", "orders"):
    DataGenerator.from_dataset(dataset, table, seed=seed).write.format("parquet").save(str(tmp_path / table))
  customers, orders = (pd.read_parquet(tmp_path / f"{table}.parquet") for table in ("customers", "orders"))
  assert customers["customer_id"].tolist() == list(range(1, 1001))
  assert len(orders) == 5000
  assert set(orders["customer_id"]) <= set(range(1, 1001))


def _nullable_orders(rate=0.2):
  dataset = _customers_orders()
  dataset["tables"]["orders"]["columns"]["customer_id"]["null_rate"] = rate
  return dataset


@pytest.mark.parametrize("fmt", ["parquet", "csv"])
@pytest.mark.parametrize("seed", [1, None])
def test_a_nullable_fk_read_back_from_parquet_and_csv_has_no_non_null_orphan(seed, fmt, tmp_path):
  dataset = _nullable_orders()
  for table in ("customers", "orders"):
    DataGenerator.from_dataset(dataset, table, seed=seed).write.format(fmt).save(str(tmp_path / table))
  read = pd.read_parquet if fmt == "parquet" else lambda path: pd.read_csv(path, dtype={"customer_id": "Int64"})
  customers, orders = (read(next(tmp_path.glob(f"{table}*"))) for table in ("customers", "orders"))
  assert len(orders) == 5000
  nulls = orders["customer_id"].isna().to_numpy()
  assert nulls.any()
  assert orders["customer_id"][~nulls].isin(customers["customer_id"]).all()
  if seed == 1:
    assert nulls.tolist() == null_rows(table_seed(1, "orders"), "customer_id", 5000, 0.2).tolist()


@pytest.mark.parametrize("fmt", ["parquet", "csv"])
def test_a_nullable_fk_keeps_the_values_the_same_dataset_gives_without_null_rate(fmt, tmp_path):
  def read_back(dataset, name):
    DataGenerator.from_dataset(dataset, "orders", seed=1).write.format(fmt).save(str(tmp_path / name))
    path = next(tmp_path.glob(f"{name}*"))
    return (pd.read_parquet(path) if fmt == "parquet" else pd.read_csv(path, dtype={"customer_id": "Int64"}))["customer_id"]

  plain, nullable = read_back(_customers_orders(), "plain"), read_back(_nullable_orders(), "nullable")
  masked = null_rows(table_seed(1, "orders"), "customer_id", 5000, 0.2)
  in_memory = DataGenerator.from_dataset(_nullable_orders(), "orders", seed=1).get_df()["customer_id"]
  plain_in_memory = DataGenerator.from_dataset(_customers_orders(), "orders", seed=1).get_df()["customer_id"]
  assert (str(plain_in_memory.dtype), str(in_memory.dtype)) == ("int64", "Int64")
  assert nullable.isna().to_numpy().tolist() == masked.tolist()
  assert nullable[~masked].tolist() == plain[~masked].tolist()


def test_nullable_fk_head_is_pinned_by_seed():
  head = DataGenerator.from_dataset(_nullable_orders(), "orders", seed=5).get_df()["customer_id"].head(8)
  assert [None if v is pd.NA else int(v) for v in head] == [None, None, 839, None, 227, None, 45, None]


def test_two_tables_share_no_draws_and_keep_equal_pk_values():
  columns = {"id": {"method": "pk"}, "v": {"method": "integer", "min": 0, "max": 10**9}}
  twins = {"tables": {name: {"rows": 20, "columns": columns} for name in ("a", "b")}}
  a, b = (DataGenerator.from_dataset(twins, name, seed=3).get_df() for name in ("a", "b"))
  assert a["id"].tolist() == b["id"].tolist() == list(range(20))
  assert a["v"].tolist() != b["v"].tolist()
  kids = _customers_orders(1000, 50)
  kids["tables"]["more"] = kids["tables"]["orders"]
  x, y = (DataGenerator.from_dataset(kids, name, seed=3).get_df()["customer_id"] for name in ("orders", "more"))
  assert x.tolist() != y.tolist()


def test_from_dataset_yields_exactly_its_rows():
  dataset = _customers_orders(7, 11)
  assert [len(DataGenerator.from_dataset(dataset, t, seed=1).get_df()) for t in ("customers", "orders")] == [7, 11]


@pytest.mark.parametrize("table", ["customers", "orders"])
def test_from_dataset_refuses_size_on_a_referenced_parent_and_on_a_child(table):
  with pytest.raises(RandEngineError):
    DataGenerator.from_dataset(_customers_orders(), table, seed=1).size(10)


def test_a_refused_dataset_raises_before_any_row():
  bad = _customers_orders()
  bad["tables"]["orders"]["columns"]["customer_id"]["references"] = "nobody.id"
  with pytest.raises(SpecValidationError) as error:
    DataGenerator.from_dataset(bad, "orders", seed=1)
  assert [(r["code"], r["path"]) for r in error.value.errors] == [("key_rule", "tables.orders.columns.customer_id.references")]


def test_an_unknown_table_raises_rand_engine_error():
  with pytest.raises(RandEngineError):
    DataGenerator.from_dataset(_customers_orders(), "nope", seed=1)
