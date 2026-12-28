"""Batch writer: a generator size (int or callable) is read once per save and split across numFiles files; no size fails before an overwrite deletes anything; an abandoned chain does not leak into the next write."""
import pytest
import gc
import os
import subprocess
import sys
import pandas as pd
import sqlite3
import datetime as dt
import fractions
import uuid
import numpy as np
import glob
import weakref
import gzip, bz2, lzma, zipfile
from contextlib import closing, contextmanager
import pyarrow as pa
import pyarrow.parquet as pq
from rand_engine.file_handlers.file_handler import FileHandler
from rand_engine.file_handlers._writer_batch import FileBatchWriter

from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import RandEngineError
from tests.fixtures.f1_data_generator_specs_right import (
    rand_spec_with_kwargs,
    rand_spec_with_args,
    rand_spec_case_1_transformer,
    rand_engine_splitable_benchmark_baseline,
)


from tests.fixtures.f3_integrations import (
    create_output_dir,
    df_size,
    microbatch_size,
    batch_size,
    base_path_files_test,
    size_in_mb
)

READERS = {"csv": pd.read_csv, "json": lambda f: pd.read_json(f, lines=True), "parquet": pd.read_parquet}


@pytest.mark.parametrize("format_type,compression,file_path", [
    ("csv", None, "single_file/default/clients"),
    ("csv", "gzip", "single_file/gzip/clients.csv"),
    ("csv", "zip", "single_file/zip/clients.csv.zip"),
    ("csv", "bz2", "single_file/bz2/clients.csv.bz2"),
    ("csv", "xz", "single_file/xz/clients.csv.xz"),
    ("json", None, "single_file/default/clients.json"),
    ("json", "gzip", "single_file/gzip/clients.json"),
    ("json", "zip", "single_file/zip/clients.json.zip"),
    ("json", "bz2", "single_file/bz2/clients.json.bz2"),
    ("json", "xz", "single_file/xz/clients.json.xz"),
    ("parquet", None, "single_file/default/clients.parquet"),
    ("parquet", "gzip", "single_file/gzip/clients.parquet"),
    ("parquet", "snappy", "single_file/snappy/clients.parquet"),
    ("parquet", "zstd", "single_file/zstd/clients.parquet"),
    ("parquet", "brotli", "single_file/brotli/clients.parquet"),
    ("parquet", "lz4", "single_file/lz4/clients.parquet"),
])
def test_writing_single_file(
  df_size,
  rand_spec_with_kwargs,
  base_path_files_test,
  format_type,
  compression,
  file_path
):
  path = f"{base_path_files_test}/{format_type}/{file_path}"
  _ = (
    DataGenerator(rand_spec_with_kwargs)
      .size(lambda: df_size)
      .write
      .format(format_type)
      .option("compression", compression)
      .mode("overwrite")
      .save(path)
  )
  [file] = glob.glob(f"{os.path.dirname(path)}/clients*")
  assert len(READERS[format_type](file)) == df_size


def test_abandoned_chain_does_not_leak_into_next_write(df_size, rand_spec_with_kwargs, base_path_files_test):
  path = f"{base_path_files_test}/csv/abandoned_chain/clients"
  g = DataGenerator(rand_spec_with_kwargs).size(df_size)
  g.write.format("parquet").option("numFiles", 2).mode("append")
  g.write.save(path)
  [file] = glob.glob(f"{os.path.dirname(path)}/*")
  assert file.endswith("clients.csv") and len(pd.read_csv(file)) == df_size
 

@pytest.mark.parametrize("format_type,compression,file_path", [
    ("csv", None, "multi_files_overwrite/default/clients"),
    ("csv", "gzip", "multi_files_overwrite/gzip/clients.csv"),
    ("csv", "zip", "multi_files_overwrite/zip/clients.csv.zip"),
    ("csv", "bz2", "multi_files_overwrite/bz2/clients.csv.bz2"),
    ("csv", "xz", "multi_files_overwrite/xz/clients.csv.xz"),
    ("json", None, "multi_files_overwrite/default/clients.json"),
    ("json", "gzip", "multi_files_overwrite/gzip/clients.json"),
    ("json", "zip", "multi_files_overwrite/zip/clients.json.zip"),
    ("json", "bz2", "multi_files_overwrite/bz2/clients.json.bz2"),
    ("json", "xz", "multi_files_overwrite/xz/clients.json.xz"),
    ("parquet", None, "multi_files_overwrite/default/clients.parquet"),
    ("parquet", "gzip", "multi_files_overwrite/gzip/clients.parquet"),
    ("parquet", "snappy", "multi_files_overwrite/snappy/clients.parquet"),
    ("parquet", "zstd", "multi_files_overwrite/zstd/clients.parquet"),
    ("parquet", "brotli", "multi_files_overwrite/brotli/clients.parquet"),
    ("parquet", "lz4", "multi_files_overwrite/lz4/clients.parquet"),
    # ("parquet", "snappy", "arquivo.parquet")
])
def test_writing_multiple_files(
  df_size,
  rand_spec_with_kwargs,
  base_path_files_test,
  format_type,
  compression,
  file_path
):
  path = f"{base_path_files_test}/{format_type}/{file_path}"
  _ = (
    DataGenerator(rand_spec_with_kwargs)
      .size(df_size)
      .write
      .format(format_type)
      .option("compression", compression)
      .option("numFiles", 2)
      .mode("overwrite")
      .save(path)
  )
  _ = (
    DataGenerator(rand_spec_with_kwargs)
      .size(df_size)
      .write
      .format(format_type)
      .option("compression", compression)
      .option("numFiles", 2)
      .mode("overwrite")
      .save(path)
  )
  base_path = os.path.dirname(path)
  file_name = os.path.basename(path).split(".")[0]
  full_path = f"{base_path}/{file_name}"
  files = glob.glob(f"{full_path}/part_*")
  assert len(files) == 2


@pytest.mark.parametrize("format_type,compression,file_path", [
    ("csv", None, "multi_files_append/default/clients"),
    ("csv", "gzip", "multi_files_append/gzip/clients.csv"),
    ("csv", "zip", "multi_files_append/zip/clients.csv.zip"),
    ("csv", "bz2", "multi_files_append/bz2/clients.csv.bz2"),
    ("csv", "xz", "multi_files_append/xz/clients.csv.xz"),
    ("json", None, "multi_files_append/default/clients.json"),
    ("json", "gzip", "multi_files_append/gzip/clients.json"),
    ("json", "zip", "multi_files_append/zip/clients.json.zip"),
    ("json", "bz2", "multi_files_append/bz2/clients.json.bz2"),
    ("json", "xz", "multi_files_append/xz/clients.json.xz"),
    ("parquet", None, "multi_files_append/default/clients.parquet"),
    ("parquet", "gzip", "multi_files_append/gzip/clients.parquet"),
    ("parquet", "snappy", "multi_files_append/snappy/clients.parquet"),
    ("parquet", "zstd", "multi_files_append/zstd/clients.parquet"),
    ("parquet", "brotli", "multi_files_append/brotli/clients.parquet"),
    ("parquet", "lz4", "multi_files_append/lz4/clients.parquet"),
])
def test_writing_multiple_files_append(
  df_size,
  rand_spec_with_kwargs,
  base_path_files_test,
  format_type,
  compression,
  file_path
):
  path = f"{base_path_files_test}/{format_type}/{file_path}"
  sizes = iter([3, 4])
  writer = (
    DataGenerator(rand_spec_with_kwargs)
      .size(lambda: next(sizes))
      .write
      .format(format_type)
      .option("compression", compression)
      .option("numFiles", 2)
  )
  writer.mode("overwrite").save(path)
  writer.mode("append").save(path)
  base_path = os.path.dirname(path)
  file_name = os.path.basename(path).split(".")[0]
  files = glob.glob(f"{base_path}/{file_name}/part_*")
  assert sorted(len(READERS[format_type](f)) for f in files) == [1, 2, 2, 2]  # callable size read once per save, split across numFiles


def test_no_size_fails_before_overwrite_deletes(rand_spec_with_kwargs, base_path_files_test):
  path = f"{base_path_files_test}/csv/no_size/clients"
  os.makedirs(path, exist_ok=True)
  open(f"{path}/keep.csv", "w").close()
  with pytest.raises(RandEngineError) as error:
    DataGenerator(rand_spec_with_kwargs).write.option("numFiles", 2).mode("overwrite").save(path)
  assert str(error.value) == "No size set: call .size(n) with an int or a callable returning one."
  assert os.listdir(path) == ["keep.csv"]


# csv and parquet through pyarrow; documented options only.

FRAME = pd.DataFrame({
  "b": [True, False], "f": [1.0, 2.5], "g": [1.0, 2.0], "s": ["x", "é"],
  "t": pd.to_datetime(["2024-01-01 00:00:00", "2024-01-02 03:04:05"]),
})


@pytest.mark.parametrize("compression,codec", [
  (None, "UNCOMPRESSED"), ("snappy", "SNAPPY"), ("gzip", "GZIP"), ("zstd", "ZSTD"), ("brotli", "BROTLI"), ("lz4", "LZ4"),
])
def test_parquet_reads_back_equal(tmp_path, compression, codec):
  path = str(tmp_path / "f.parquet")
  FileHandler.to_file("parquet", lambda: FRAME.set_axis([7, 9]), path, {"compression": compression})()
  pd.testing.assert_frame_equal(pd.read_parquet(path), FRAME)  # index dropped, values and dtypes kept
  assert pq.ParquetFile(path).metadata.row_group(0).column(0).compression == codec


def test_csv_divergences_from_pandas(tmp_path):
  path = str(tmp_path / "f.csv")
  frame = FRAME.astype({"t": "datetime64[ns]"})
  FileHandler.to_file("csv", lambda: frame, path, {"index": False})()
  with open(path, encoding="utf-8") as f:
    assert f.read() == (
      '"b","f","g","s","t"\n'
      'true,1,1,"x",2024-01-01 00:00:00.000000000\n'
      'false,2.5,2,"é",2024-01-02 03:04:05.000000000\n'
    )
  assert pd.read_csv(path)["g"].tolist() == [1, 2] and pd.read_csv(path)["g"].dtype == "int64"


@contextmanager
def _zip_member(path, mode):
  with zipfile.ZipFile(path) as archive, archive.open("f.csv") as member:
    yield member


@pytest.mark.parametrize("compression,opener", [
  ("gzip", gzip.open), ("bz2", bz2.open), ("xz", lzma.open),
  ("zip", _zip_member),
])
def test_csv_every_compression_reads_back(tmp_path, compression, opener):
  path = str(tmp_path / f"f.csv.{compression}")
  frame = FRAME.astype({"t": "datetime64[ns]"})
  FileHandler.to_file("csv", lambda: frame, path, {"compression": compression, "sep": ";"})()
  with opener(path, "rb") as f:
    assert f.read().decode().splitlines()[1] == 'true;1;1;"x";2024-01-01 00:00:00.000000000'


def test_csv_mixed_type_column_raises_naming_it(tmp_path):
  frame = pd.DataFrame({"ok": [1, 2], "mixed": [1, "a"]})
  with pytest.raises(RandEngineError, match="'mixed'"):
    FileHandler.to_file("csv", lambda: frame, str(tmp_path / "f.csv"), {})()


@pytest.mark.parametrize("format_type,key,accepted", [
  ("csv", "engine", "index, sep, compression, numFiles"),
  ("parquet", "engine", "compression, numFiles"),
  ("json", "engine", "orient, force_ascii, compression, numFiles"),
  ("json", "indent", "orient, force_ascii, compression, numFiles"),
])
def test_undocumented_option_raises_naming_it_and_accepted(rand_spec_with_kwargs, tmp_path, format_type, key, accepted):
  path = tmp_path / f"f.{format_type}"
  with pytest.raises(RandEngineError, match=f"^{format_type} option '{key}' is not documented; accepted: {accepted}$"):
    DataGenerator(rand_spec_with_kwargs).size(2).write.format(format_type).option(key, 2).save(str(path))
  assert not path.exists()


@pytest.mark.parametrize("format_type,accepted", [
  ("csv", "index, sep, compression"),
  ("json", "orient, force_ascii, compression"),
  ("parquet", "compression"),
])
def test_open_session_undocumented_option_raises_with_accepted_list(tmp_path, format_type, accepted):
  with pytest.raises(RandEngineError, match=f"^{format_type} option 'engine' is not documented; accepted: {accepted}$"):
    FileHandler.open_session(format_type, str(tmp_path / "f"), {"engine": "x"})


UNSUPPORTED_FORMAT = r"^unsupported write format 'xml'$"


def test_save_unsupported_format_raises_naming_it_and_writes_nothing(rand_spec_with_kwargs, tmp_path):
  path = tmp_path / "f.xml"
  with pytest.raises(RandEngineError, match=UNSUPPORTED_FORMAT):
    DataGenerator(rand_spec_with_kwargs).size(2).write.format("xml").save(str(path))
  assert not path.exists()
  with pytest.raises(RandEngineError, match=r"^unsupported write format '\['csv'\]'$"):
    DataGenerator(rand_spec_with_kwargs).size(2).write.format(["csv"]).save(str(path))


@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
def test_a_compression_that_is_not_text_is_refused_before_anything_is_written(rand_spec_with_kwargs, tmp_path, format_type):
  writer = DataGenerator(rand_spec_with_kwargs).size(2).write.format(format_type).option("compression", ["gzip"])
  with pytest.raises(RandEngineError, match=rf"^{format_type} compression '\['gzip'\]' is not documented; accepted: .*gzip"):
    writer.save(str(tmp_path / "f"))
  assert list(tmp_path.iterdir()) == []


def test_open_session_unsupported_format_raises_naming_it(tmp_path):
  with pytest.raises(RandEngineError, match=UNSUPPORTED_FORMAT):
    FileHandler.open_session("xml", str(tmp_path / "f.xml"), {}, append_from=None, expected_schema=None)


def test_to_file_unsupported_format_raises_naming_it(tmp_path):
  with pytest.raises(RandEngineError, match=UNSUPPORTED_FORMAT):
    FileHandler.to_file("xml", lambda: FRAME, str(tmp_path / "f.xml"), {})


@pytest.mark.parametrize("compression", ["bz2", "lz4_raw", "lz4_frame"])
def test_a_parquet_compression_outside_the_page_is_refused_naming_the_accepted(tmp_path, compression):
  with pytest.raises(RandEngineError, match=f"^parquet compression '{compression}' is not documented; accepted: snappy, gzip, zstd, brotli, lz4$"):
    FileHandler.to_file("parquet", lambda: FRAME, str(tmp_path / "f.parquet"), {"compression": compression})
  assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("compression", ["GZIP", np.str_("gzip")])
def test_a_parquet_compression_name_in_any_case_or_string_type_writes(tmp_path, compression):
  path = str(tmp_path / "f.parquet")
  FileHandler.to_file("parquet", lambda: FRAME, path, {"compression": compression})()
  assert pq.ParquetFile(path).metadata.row_group(0).column(0).compression == "GZIP"


def test_json_documented_options_apply(tmp_path):
  path = str(tmp_path / "f.json.gz")
  frame = pd.DataFrame({"s": ["é"]})
  FileHandler.to_file("json", lambda: frame, path, {"orient": "records", "force_ascii": False, "compression": "gzip"})()
  with gzip.open(path, "rt", encoding="utf-8") as f:
    assert f.read() == '{"s":"é"}\n'


def test_json_undocumented_option_raises_before_writing(tmp_path):
  path = tmp_path / "f.json"
  with pytest.raises(RandEngineError, match="^json option 'indent' is not documented; accepted: orient, force_ascii, compression$"):
    FileHandler.to_file("json", lambda: FRAME, str(path), {"indent": 2})
  assert not path.exists()


def test_csv_undocumented_compression_raises(tmp_path):
  with pytest.raises(RandEngineError, match="'zstd'.*accepted: gzip, bz2, xz, zip$"):
    FileHandler.to_file("csv", lambda: FRAME, str(tmp_path / "f.csv"), {"compression": "zstd"})


def test_json_orient_other_than_records_raises(tmp_path):
  with pytest.raises(RandEngineError, match="'orient' accepts only 'records'"):
    FileHandler.to_file("json", lambda: FRAME, str(tmp_path / "f.json"), {"orient": "split"})


def test_parquet_default_codec_is_snappy(tmp_path):
  path = str(tmp_path / "f.parquet")
  FileHandler.to_file("parquet", lambda: FRAME, path, {})()
  assert pq.ParquetFile(path).metadata.row_group(0).column(0).compression == "SNAPPY"


def test_csv_zip_member_is_deflated(tmp_path):
  path = str(tmp_path / "f.csv.zip")
  FileHandler.to_file("csv", lambda: FRAME, path, {"compression": "zip"})()
  with zipfile.ZipFile(path) as archive:
    assert archive.getinfo("f.csv").compress_type == zipfile.ZIP_DEFLATED


def test_csv_index_other_than_false_raises(tmp_path):
  with pytest.raises(RandEngineError, match="'index' accepts only False"):
    FileHandler.to_file("csv", lambda: FRAME, str(tmp_path / "f.csv"), {"index": True})


def test_csv_tz_aware_in_pandas_form_nat_empty_with_lf_lines(tmp_path):
  path = str(tmp_path / "f.csv")
  frame = pd.DataFrame({
    "utc": pd.to_datetime(["2024-01-01 00:00:00", None], utc=True),
    "local": pd.to_datetime(["2024-01-01 09:00:00", "2024-01-02 03:04:05"]).tz_localize("America/Sao_Paulo"),
  })
  FileHandler.to_file("csv", lambda: frame, path, {})()
  with open(path, "rb") as f:
    assert f.read() == b'"utc","local"\n"2024-01-01 00:00:00+00:00","2024-01-01 09:00:00-03:00"\n,"2024-01-02 03:04:05-03:00"\n'


def test_parquet_tz_aware_round_trip_keeps_dtype(tmp_path):
  path = str(tmp_path / "f.parquet")
  frame = pd.DataFrame({"t": pd.to_datetime(["2024-01-01 09:00:00", None]).tz_localize("America/Sao_Paulo").astype("datetime64[ns, America/Sao_Paulo]")})
  FileHandler.to_file("parquet", lambda: frame, path, {})()
  back = pd.read_parquet(path)
  pd.testing.assert_frame_equal(back, frame)
  assert str(back["t"].dtype) == "datetime64[ns, America/Sao_Paulo]"


def test_csv_one_column_null_is_blank_line_lost_on_read_back(tmp_path):
  path = str(tmp_path / "f.csv")
  FileHandler.to_file("csv", lambda: pd.DataFrame({"s": ["x", None, "y"]}), path, {})()
  with open(path, "rb") as f:
    assert f.read() == b'"s"\n"x"\n\n"y"\n'
  assert pd.read_csv(path)["s"].tolist() == ["x", "y"]


def test_undocumented_option_fails_before_overwrite_deletes(rand_spec_with_kwargs, tmp_path):
  path = str(tmp_path / "clients")
  os.makedirs(path)
  open(f"{path}/keep.csv", "w").close()
  with pytest.raises(RandEngineError, match="'engine'"):
    DataGenerator(rand_spec_with_kwargs).size(4).write.option("numFiles", 2).option("engine", "x").mode("overwrite").save(path)
  assert os.listdir(path) == ["keep.csv"]


def test_csv_all_midnight_written_in_full(tmp_path):
  path = str(tmp_path / "f.csv")
  FileHandler.to_file("csv", lambda: pd.DataFrame({"midnight": pd.to_datetime(["2020-01-01"]).astype("datetime64[ns]")}), path, {})()
  with open(path, "rb") as f:
    assert f.read() == b'"midnight"\n2020-01-01 00:00:00.000000000\n'


PK_SPEC = {"id": {"method": "pk", "style": "sequence", "start": 1, "step": 1}}


def _save_error(writer, path):
  try:
    writer.save(str(path))
  except (AttributeError, ImportError, TypeError):
    raise
  except Exception as error:
    return error
  return None


def _directory_bytes(path):
  return {
    str(file.relative_to(path)): file.read_bytes()
    for file in sorted(path.rglob("*"))
    if file.is_file()
  }


def _existing_directory(tmp_path, name):
  path = tmp_path / name
  path.mkdir()
  (path / "part_original.csv").write_bytes(b'"id"\n999\n')
  (path / "part_01234567-89ab-cdef.csv").write_bytes(b'"id"\n998\n')
  (path / "part-01234567-89ab-4def-8123-456789abcdef.csv").write_bytes(b'"id"\n997\n')
  return path, _directory_bytes(path)


def test_batched_plan_writes_four_final_files_with_literal_offsets_and_bound(tmp_path):
  observed = []

  def observe(frame):
    observed.append((len(frame), frame["id"].tolist()))
    return frame

  path = tmp_path / "parts"
  error = _save_error(
    DataGenerator(PK_SPEC, seed=7)
      .size(23)
      .transformers([observe])
      .write
      .format("parquet")
      .options(numFiles=4, maxRowsPerBatch=3),
    path,
  )
  files = sorted(path.glob("part_*")) if path.exists() else []
  frames = [pd.read_parquet(file) for file in files]

  assert error is None
  assert len(files) == 4
  assert sorted(len(frame) for frame in frames) == [5, 6, 6, 6]
  assert sorted(pd.concat(frames)["id"].tolist()) == list(range(1, 24))
  assert observed == [
    (3, [1, 2, 3]), (3, [4, 5, 6]),
    (3, [7, 8, 9]), (3, [10, 11, 12]),
    (3, [13, 14, 15]), (3, [16, 17, 18]),
    (3, [19, 20, 21]), (2, [22, 23]),
  ]


def test_unbatched_save_keeps_one_frame_and_one_transformer_call(tmp_path):
  observed = []

  def observe(frame):
    observed.append(len(frame))
    return frame

  path = tmp_path / "unbatched.parquet"
  DataGenerator(PK_SPEC).size(23).transformers([observe]).write.format("parquet").save(str(path))

  assert observed == [23]
  assert pd.read_parquet(path)["id"].tolist() == list(range(1, 24))


def test_none_batch_limit_keeps_old_unbatched_cadence(tmp_path):
  observed = []

  def observe(frame):
    observed.append(len(frame))
    return frame

  path = tmp_path / "none-limit.parquet"
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(23)
      .transformers([observe])
      .write
      .format("parquet")
      .option("maxRowsPerBatch", None),
    path,
  )

  assert error is None
  assert observed == [23]
  assert pd.read_parquet(path)["id"].tolist() == list(range(1, 24))


@pytest.mark.parametrize("invalid", [0, -1, True, 1.5, "3"])
def test_invalid_batch_limit_is_refused_before_destination_changes(tmp_path, invalid):
  path = tmp_path / f"invalid-{invalid!s}.csv"
  path.write_bytes(b'"id"\n999\n')

  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(2)
      .write
      .format("csv")
      .option("maxRowsPerBatch", invalid),
    path,
  )

  assert isinstance(error, RandEngineError)
  assert path.read_bytes() == b'"id"\n999\n'


def test_batch_control_options_do_not_reach_the_format_adapter(tmp_path):
  path = tmp_path / "control-options.csv"
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(5)
      .write
      .format("csv")
      .options(numFiles=1, maxRowsPerBatch=2),
    path,
  )

  assert error is None
  assert pd.read_csv(path)["id"].tolist() == [1, 2, 3, 4, 5]


def test_zero_row_final_partitions_skip_generation_and_transformers(tmp_path):
  observed = []

  def observe(frame):
    observed.append(len(frame))
    return frame

  path = tmp_path / "sparse-parts"
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(2)
      .transformers([observe])
      .write
      .format("parquet")
      .options(numFiles=4, maxRowsPerBatch=3),
    path,
  )
  files = sorted(path.glob("part_*")) if path.exists() else []

  assert error is None
  assert len(files) == 4
  assert observed == [1, 1]
  assert sorted(len(pd.read_parquet(file)) for file in files) == [0, 0, 1, 1]


def test_batched_generation_releases_each_frame_before_consuming_the_next(tmp_path):
  prior_frames = []
  observed = []

  def observe(frame):
    gc.collect()
    if prior_frames:
      assert prior_frames[-1]() is None
    prior_frames.append(weakref.ref(frame))
    observed.append(len(frame))
    return frame

  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(8)
      .transformers([observe])
      .write
      .format("parquet")
      .option("maxRowsPerBatch", 3),
    tmp_path / "lazy.parquet",
  )

  assert error is None
  assert observed == [3, 3, 2]


def test_bad_format_option_preserves_destination_bytes(tmp_path):
  path, before = _existing_directory(tmp_path, "bad-option")
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(4)
      .write
      .format("csv")
      .mode("overwrite")
      .options(numFiles=2, engine="unknown"),
    path,
  )

  assert isinstance(error, RandEngineError)
  assert _directory_bytes(path) == before


def test_invalid_resolved_size_preserves_destination_bytes(tmp_path):
  path, before = _existing_directory(tmp_path, "bad-size")
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(-1)
      .write
      .format("csv")
      .mode("overwrite")
      .option("numFiles", 2),
    path,
  )

  assert error is not None
  assert _directory_bytes(path) == before


def test_transformer_failure_preserves_destination_bytes(tmp_path):
  path, before = _existing_directory(tmp_path, "transform-failure")

  def fail(_frame):
    raise RuntimeError("transform failed")

  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(4)
      .transformers([fail])
      .write
      .format("csv")
      .mode("overwrite")
      .option("numFiles", 2),
    path,
  )

  assert isinstance(error, RuntimeError)
  assert _directory_bytes(path) == before


def test_anomaly_compatibility_failure_preserves_destination_bytes(tmp_path):
  path, before = _existing_directory(tmp_path, "anomaly-failure")
  spec = {
    "value": {
      "method": "integer",
      "min": 0, "max": 2,
      "anomaly_rate": 1,
      "anomaly_values": [1],
    }
  }

  def strings(frame):
    return frame.astype({"value": "string"})

  error = _save_error(
    DataGenerator(spec)
      .size(4)
      .transformers([strings])
      .write
      .format("csv")
      .mode("overwrite")
      .option("numFiles", 2),
    path,
  )

  assert isinstance(error, RandEngineError)
  assert _directory_bytes(path) == before


def test_arrow_schema_failure_preserves_destination_bytes(tmp_path):
  path, before = _existing_directory(tmp_path, "schema-failure")

  def mixed(frame):
    frame["id"] = pd.Series([1, "bad"] * (len(frame) // 2), dtype=object)
    return frame

  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(4)
      .transformers([mixed])
      .write
      .format("csv")
      .mode("overwrite")
      .option("numFiles", 2),
    path,
  )

  assert isinstance(error, RandEngineError)
  assert _directory_bytes(path) == before


def test_single_file_commit_failure_preserves_destination_bytes(tmp_path, monkeypatch):
  path = tmp_path / "commit.csv"
  path.write_bytes(b'"id"\n999\n')
  real_replace = os.replace

  def fail_commit(source, destination):
    if os.path.abspath(destination) == os.path.abspath(path):
      raise OSError("commit failed")
    return real_replace(source, destination)

  monkeypatch.setattr(os, "replace", fail_commit)
  error = _save_error(
    DataGenerator(PK_SPEC).size(3).write.format("csv").mode("overwrite"),
    path,
  )

  assert isinstance(error, OSError)
  assert path.read_bytes() == b'"id"\n999\n'


def test_directory_commit_failure_rolls_the_old_destination_back(tmp_path, monkeypatch):
  path, before = _existing_directory(tmp_path, "rollback")
  real_rename, real_replace = os.rename, os.replace
  moves = []

  def guarded_move(real_move):
    def move(source, destination):
      if os.path.dirname(os.path.abspath(destination)) == os.path.abspath(path):
        moves.append(os.path.abspath(destination))
        if len(moves) == 2:
          raise OSError("part move failed")
      return real_move(source, destination)
    return move

  monkeypatch.setattr(os, "rename", guarded_move(real_rename))
  monkeypatch.setattr(os, "replace", guarded_move(real_replace))
  error = _save_error(
    DataGenerator(PK_SPEC)
      .size(4)
      .write
      .format("csv")
      .mode("overwrite")
      .option("numFiles", 2),
    path,
  )

  assert isinstance(error, OSError)
  assert len(moves) == 2
  assert _directory_bytes(path) == before


def _append_dir(tmp_path, name):
  path = tmp_path / name
  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).save(str(path))
  return path


def _stats(path):
  return {
    file.name: (file.read_bytes(), file.stat().st_ino, file.stat().st_mtime_ns)
    for file in path.iterdir()
  }


def test_multi_file_append_leaves_existing_parts_untouched_and_adds_new_ones(tmp_path):
  path = _append_dir(tmp_path, "append-parts")
  before = _stats(path)
  assert len(before) == 2

  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode("append").save(str(path))

  after = _stats(path)
  assert len(after) == 4
  assert {name: after[name] for name in before} == before  # bytes, inode and mtime of old parts
  assert sorted(len(pd.read_csv(path / name)) for name in after) == [2, 2, 2, 2]
  assert sorted(os.listdir(tmp_path)) == ["append-parts"]


def test_failed_multi_file_append_leaves_destination_and_no_staging_sibling(tmp_path):
  path = _append_dir(tmp_path, "append-fail")
  before = _stats(path)

  def fail(_frame):
    raise RuntimeError("transform failed")

  error = _save_error(
    DataGenerator(PK_SPEC).size(4).transformers([fail]).write.format("csv").option("numFiles", 2).mode("append"),
    path,
  )

  assert isinstance(error, RuntimeError)
  assert _stats(path) == before
  assert sorted(os.listdir(tmp_path)) == ["append-fail"]


def test_overwrite_replaces_the_multi_file_destination(tmp_path):
  path = _append_dir(tmp_path, "replace")
  old = set(os.listdir(path))

  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode("overwrite").save(str(path))

  new = set(os.listdir(path))
  assert len(new) == 2 and not new & old


@pytest.mark.parametrize("mode", ["ignore", "errorifexists", "apend", "replace", "", None])
def test_mode_refuses_every_value_but_overwrite_and_append(tmp_path, mode):
  path = tmp_path / "refused"
  writer = DataGenerator(PK_SPEC).size(2).write.format("csv")

  with pytest.raises(RandEngineError):
    writer.mode(mode).save(str(path))

  assert not path.exists() and os.listdir(tmp_path) == []


@pytest.mark.parametrize("mode", ["overwrite", "append"])
@pytest.mark.parametrize("format_type", ["csv", "json", "parquet", "sqlite"])
def test_overwrite_and_append_are_accepted_for_every_format(tmp_path, mode, format_type):
  path = tmp_path / f"out.{format_type}"
  writer = DataGenerator(PK_SPEC).size(2).write.format(format_type)
  if format_type == "sqlite":
    writer = writer.option("table", "events")

  writer.mode(mode).save(str(path))

  assert path.exists()


SQLITE_SPEC = PK_SPEC


def _sqlite_tables(path):
  with sqlite3.connect(path) as database:
    return database.execute(
      "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
    ).fetchall()


def _sqlite_rows(path, table):
  with sqlite3.connect(path) as database:
    return database.execute(f'SELECT * FROM "{table.replace(chr(34), chr(34) * 2)}"').fetchall()


def _sqlite_values_and_types(path, table, column):
  quoted_table = table.replace(chr(34), chr(34) * 2)
  quoted_column = column.replace(chr(34), chr(34) * 2)
  with sqlite3.connect(path) as database:
    return database.execute(
      f'SELECT "{quoted_column}", typeof("{quoted_column}") FROM "{quoted_table}"'
    ).fetchall()


@pytest.mark.parametrize("table", [None, "", "bad\x00name"])
def test_sqlite_requires_a_nonempty_nul_free_table_before_creating_output(tmp_path, table):
  path = tmp_path / "required-table.sqlite"
  writer = DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite")
  if table is not None:
    writer.option("table", table)

  with pytest.raises(RandEngineError):
    writer.save(str(path))

  assert not path.exists()


@pytest.mark.parametrize(
  "columns",
  [[7], ["duplicate", "duplicate"], ["bad\x00label"]],
)
def test_sqlite_refuses_invalid_transformed_column_labels_before_touching_destination(tmp_path, columns):
  path = tmp_path / "invalid-columns.sqlite"
  with sqlite3.connect(path) as database:
    database.execute('CREATE TABLE "keep" (value INTEGER)')
    database.execute('INSERT INTO "keep" VALUES (91)')
    database.execute('CREATE TABLE "target" (value INTEGER)')
    database.execute('INSERT INTO "target" VALUES (17)')

  def relabel(frame):
    if len(columns) == 2:
      return pd.DataFrame([[1, 2]], columns=columns)
    return frame.set_axis(columns, axis="columns")

  with pytest.raises(RandEngineError):
    (
      DataGenerator(SQLITE_SPEC)
      .size(1)
      .transformers([relabel])
      .write
      .format("sqlite")
      .option("table", "target")
      .save(str(path))
    )

  assert _sqlite_tables(path) == [("keep",), ("target",)]
  assert _sqlite_rows(path, "keep") == [(91,)]
  assert _sqlite_rows(path, "target") == [(17,)]
  assert not list(tmp_path.glob(".invalid-columns.sqlite.*.staging"))


def test_sqlite_quotes_hostile_names_binds_values_and_round_trips_supported_types(tmp_path):
  path = tmp_path / "hostile.sqlite"
  table = 'target"; DROP TABLE keep; --'
  columns = ["integer", "boolean", "real", "text", "blob", "missing", "day", "moment"]

  def typed_values(frame):
    return pd.DataFrame({
      "integer": [np.int64(7), np.int32(-2)],
      "boolean": [np.bool_(True), False],
      "real": [np.float64(1.25), 2.5],
      "text": ['value"; DROP TABLE keep; --', "plain"],
      "blob": [b"\x00bytes", b"two"],
      "missing": [None, pd.NA],
      "day": [dt.date(2024, 1, 2), dt.date(2024, 1, 3)],
      "moment": [dt.datetime(2024, 1, 2, 3, 4, 5), dt.datetime(2024, 1, 3, 4, 5, 6)],
    })

  assert list(typed_values(pd.DataFrame({"id": [1, 2]})).columns) == columns

  with closing(sqlite3.connect(path)) as database, database:
    database.execute('CREATE TABLE "keep" (value TEXT)')
    database.execute('INSERT INTO "keep" VALUES (?)', ("unchanged",))

  (
    DataGenerator(SQLITE_SPEC)
    .size(2)
    .transformers([typed_values])
    .write
    .format("sqlite")
    .option("table", table)
    .save(str(path))
  )

  assert _sqlite_rows(path, "keep") == [("unchanged",)]
  assert _sqlite_rows(path, table) == [
    (7, 1, 1.25, 'value"; DROP TABLE keep; --', b"\x00bytes", None, "2024-01-02", "2024-01-02T03:04:05"),
    (-2, 0, 2.5, "plain", b"two", None, "2024-01-03", "2024-01-03T04:05:06"),
  ]
  with sqlite3.connect(path) as database:
    assert [row[1] for row in database.execute(f'PRAGMA table_info("{table.replace(chr(34), chr(34) * 2)}")')] == columns


@pytest.mark.parametrize(
  "values, expected",
  [
    ([1, "2", 3.5], [(1, "integer"), ("2", "text"), (3.5, "real")]),
    (["2", 1, 3.5], [("2", "text"), (1, "integer"), (3.5, "real")]),
  ],
)
def test_sqlite_mixed_object_column_preserves_each_supported_value_and_storage_class(tmp_path, values, expected):
  path = tmp_path / "mixed.sqlite"

  def mixed_values(_frame):
    return pd.DataFrame({"value": pd.Series(values, dtype=object)})

  (
    DataGenerator(SQLITE_SPEC)
    .size(3)
    .transformers([mixed_values])
    .write
    .format("sqlite")
    .option("table", "events")
    .save(str(path))
  )

  assert _sqlite_values_and_types(path, "events", "value") == expected


def test_sqlite_overwrite_replaces_only_selected_table_and_preserves_unrelated_tables(tmp_path):
  path = tmp_path / "overwrite.sqlite"
  with closing(sqlite3.connect(path)) as database, database:
    database.execute('CREATE TABLE "target" (old TEXT)')
    database.execute('INSERT INTO "target" VALUES ("old value")')
    database.execute('CREATE TABLE "other" (value INTEGER)')
    database.execute('INSERT INTO "other" VALUES (42)')

  DataGenerator(SQLITE_SPEC).size(3).write.format("sqlite").option("table", "target").save(str(path))

  assert _sqlite_tables(path) == [("other",), ("target",)]
  assert _sqlite_rows(path, "other") == [(42,)]
  assert _sqlite_rows(path, "target") == [(1,), (2,), (3,)]


def test_sqlite_overwrite_failure_keeps_prior_database_and_removes_staging(tmp_path):
  path = tmp_path / "atomic.sqlite"
  with sqlite3.connect(path) as database:
    database.execute('CREATE TABLE "target" (value INTEGER)')
    database.execute('INSERT INTO "target" VALUES (99)')
    database.execute('CREATE TABLE "other" (value INTEGER)')
    database.execute('INSERT INTO "other" VALUES (42)')

  def fail(_frame):
    raise RuntimeError("transformation failed")

  with pytest.raises(RuntimeError, match="transformation failed"):
    (
      DataGenerator(SQLITE_SPEC)
      .size(2)
      .transformers([fail])
      .write
      .format("sqlite")
      .option("table", "target")
      .save(str(path))
    )

  assert _sqlite_rows(path, "target") == [(99,)]
  assert _sqlite_rows(path, "other") == [(42,)]
  assert not list(tmp_path.glob(".atomic.sqlite.*.staging"))


def test_sqlite_overwrite_write_failure_keeps_prior_database_and_removes_staging(tmp_path, monkeypatch):
  path = tmp_path / "atomic-write.sqlite"
  with sqlite3.connect(path) as database:
    database.execute('CREATE TABLE "target" (value INTEGER)')
    database.execute('INSERT INTO "target" VALUES (99)')
    database.execute('CREATE TABLE "other" (value INTEGER)')
    database.execute('INSERT INTO "other" VALUES (42)')

  class FailAfterFirstInsertCursor(sqlite3.Cursor):
    def execute(self, sql, parameters=()):
      result = super().execute(sql, parameters)
      self.connection._fail_after_insert(sql)
      return result

    def executemany(self, sql, rows):
      for row in rows:
        self.execute(sql, row)

  class FailAfterFirstInsert(sqlite3.Connection):
    def __init__(self, *args, **kwargs):
      super().__init__(*args, **kwargs)
      self.failed = False

    def execute(self, sql, parameters=()):
      result = super().execute(sql, parameters)
      self._fail_after_insert(sql)
      return result

    def executemany(self, sql, rows):
      for row in rows:
        self.execute(sql, row)

    def cursor(self, factory=FailAfterFirstInsertCursor):
      return super().cursor(factory=factory)

    def _fail_after_insert(self, sql):
      if sql.lstrip().upper().startswith("INSERT INTO") and not self.failed:
        self.failed = True
        raise sqlite3.OperationalError("injected write failure")

  real_connect = sqlite3.connect

  def connect_then_fail(*args, **kwargs):
    kwargs["factory"] = FailAfterFirstInsert
    return real_connect(*args, **kwargs)

  monkeypatch.setattr(sqlite3, "connect", connect_then_fail)
  with pytest.raises(RandEngineError):
    DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite").option("table", "target").save(str(path))

  assert _sqlite_rows(path, "target") == [(99,)]
  assert _sqlite_rows(path, "other") == [(42,)]
  assert not list(tmp_path.glob(".atomic-write.sqlite.*.staging"))


@pytest.mark.parametrize("mode", ["overwrite", "append"])
def test_sqlite_save_onto_a_non_database_file_raises_the_library_error_and_leaves_it_untouched(tmp_path, mode):
  path = tmp_path / "not-a-database.sqlite"
  path.write_bytes(b"this is not a sqlite database, only text padding" * 4)
  before = path.read_bytes()

  with pytest.raises(RandEngineError, match=r"^sqlite write failed: file is not a database$"):
    DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite").mode(mode).option("table", "target").save(str(path))

  assert path.read_bytes() == before
  assert sorted(p.name for p in tmp_path.iterdir()) == ["not-a-database.sqlite"]


@pytest.mark.parametrize("mode", ["overwrite", "append"])
def test_sqlite_save_onto_a_directory_raises_the_library_error(tmp_path, mode):
  path = tmp_path / "directory.sqlite"
  path.mkdir()

  with pytest.raises(RandEngineError, match=r"^sqlite write failed: unable to open database file$"):
    DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite").mode(mode).option("table", "target").save(str(path))

  assert sorted(p.name for p in tmp_path.iterdir()) == ["directory.sqlite"]


def test_sqlite_append_insert_failure_leaves_no_new_table(tmp_path, monkeypatch):
  path = tmp_path / "append-created-table.sqlite"
  with closing(sqlite3.connect(path)) as database, database:
    database.execute('CREATE TABLE "other" (value INTEGER)')

  def fail(*_args):
    raise sqlite3.OperationalError("injected insert failure")

  monkeypatch.setattr(FileBatchWriter, "_sqlite_insert", fail)
  with pytest.raises(RandEngineError, match=r"^sqlite write failed: injected insert failure$"):
    DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite").mode("append").option("table", "fresh").save(str(path))

  assert _sqlite_tables(path) == [("other",)]


def test_sqlite_append_creates_then_requires_the_existing_ordered_schema(tmp_path):
  path = tmp_path / "append.sqlite"
  writer = DataGenerator(SQLITE_SPEC).size(2).write.format("sqlite").option("table", "events")
  writer.mode("append").save(str(path))
  writer.mode("append").save(str(path))

  assert _sqlite_rows(path, "events") == [(1,), (2,), (1,), (2,)]

  def reordered(frame):
    return frame.assign(extra="x")[["extra", "id"]]

  assert list(reordered(pd.DataFrame({"id": [1]})).columns) == ["extra", "id"]

  with pytest.raises(RandEngineError):
    (
      DataGenerator(SQLITE_SPEC)
      .size(1)
      .transformers([reordered])
      .write
      .format("sqlite")
      .mode("append")
      .option("table", "events")
      .save(str(path))
    )

  assert _sqlite_rows(path, "events") == [(1,), (2,), (1,), (2,)]


def test_sqlite_append_all_null_column_does_not_freeze_later_integer_storage(tmp_path):
  path = tmp_path / "null-then-integer.sqlite"

  def missing(_frame):
    return pd.DataFrame({"value": [None, pd.NA]})

  def integers(_frame):
    return pd.DataFrame({"value": [7, -2]})

  (
    DataGenerator(SQLITE_SPEC)
    .size(2)
    .transformers([missing])
    .write
    .format("sqlite")
    .mode("append")
    .option("table", "events")
    .save(str(path))
  )
  (
    DataGenerator(SQLITE_SPEC)
    .size(2)
    .transformers([integers])
    .write
    .format("sqlite")
    .mode("append")
    .option("table", "events")
    .save(str(path))
  )

  assert _sqlite_values_and_types(path, "events", "value") == [
    (None, "null"),
    (None, "null"),
    (7, "integer"),
    (-2, "integer"),
  ]


def test_sqlite_append_rolls_back_every_row_when_a_real_constraint_rejects_one(tmp_path):
  path = tmp_path / "append-rollback.sqlite"
  with sqlite3.connect(path) as database:
    database.execute('CREATE TABLE "events" ("id" INTEGER CHECK ("id" < 5))')
    database.execute('INSERT INTO "events" VALUES (1)')

  def valid_then_invalid(_frame):
    return pd.DataFrame({"id": [2, 7]})

  assert valid_then_invalid(pd.DataFrame({"id": [1, 2]})).to_dict("list") == {"id": [2, 7]}

  with pytest.raises(RandEngineError):
    (
      DataGenerator(SQLITE_SPEC)
      .size(2)
      .transformers([valid_then_invalid])
      .write
      .format("sqlite")
      .mode("append")
      .option("table", "events")
      .save(str(path))
    )

  assert _sqlite_rows(path, "events") == [(1,)]


def test_sqlite_refuses_unsupported_values_options_and_modes_before_output(tmp_path):
  path = tmp_path / "refusals.sqlite"

  class Unsupported:
    pass

  def unsupported_value(_frame):
    return pd.DataFrame({"value": [Unsupported()]})

  attempts = [
    lambda: DataGenerator(SQLITE_SPEC).size(1).write.format("sqlite").option("table", "events").option("numFiles", 2),
    lambda: DataGenerator(SQLITE_SPEC).size(1).write.format("sqlite").option("table", "events").option("maxRowsPerBatch", 1),
    lambda: DataGenerator(SQLITE_SPEC).size(1).write.format("sqlite").option("table", "events").option("compression", "gzip"),
    lambda: DataGenerator(SQLITE_SPEC).size(1).write.format("sqlite").mode("replace").option("table", "events"),
    lambda: DataGenerator(SQLITE_SPEC).size(1).transformers([unsupported_value]).write.format("sqlite").option("table", "events"),
  ]

  for build in attempts:
    with pytest.raises(RandEngineError):
      build().save(str(path))
    assert not path.exists()


@pytest.mark.parametrize("value", [2 ** 63, np.uint64(2 ** 63)])
@pytest.mark.parametrize("existing", [False, True])
def test_sqlite_refuses_out_of_signed_64_bit_integer_before_changing_destination(tmp_path, value, existing):
  path = tmp_path / "integer-range.sqlite"
  if existing:
    with sqlite3.connect(path) as database:
      database.execute('CREATE TABLE "keep" (value INTEGER)')
      database.execute('INSERT INTO "keep" VALUES (91)')

  def out_of_range(_frame):
    return pd.DataFrame({"value": pd.Series([value], dtype=object)})

  with pytest.raises(RandEngineError):
    (
      DataGenerator(SQLITE_SPEC)
      .size(1)
      .transformers([out_of_range])
      .write
      .format("sqlite")
      .option("table", "events")
      .save(str(path))
    )

  if existing:
    assert _sqlite_tables(path) == [("keep",)]
    assert _sqlite_rows(path, "keep") == [(91,)]
  else:
    assert not path.exists()


def test_numfiles_overwrite_onto_a_symlinked_folder_writes_into_its_target(tmp_path):
  real = tmp_path / "real"
  real.mkdir()
  (real / "old.txt").write_text("old")
  (tmp_path / "out").symlink_to(real, target_is_directory=True)
  spec = {"id": {"method": "integer", "min": 0, "max": 9}}
  DataGenerator(spec, seed=1).size(10).write.option("numFiles", 2).format("csv").save(str(tmp_path / "out"))
  assert sorted(p.name for p in tmp_path.iterdir()) == ["out", "real"]
  assert (tmp_path / "out").is_symlink()
  assert (real / "old.txt").read_text() == "old"
  parts = [p for p in real.iterdir() if p.name != "old.txt"]
  assert len(parts) == 2 and sum(len(pd.read_csv(p)) for p in parts) == 10


def _foreign_entries(path, outside):
  earlier = set(os.listdir(path))
  (path / "keep.txt").write_text("keep")
  (path / "part_original.csv").write_text("a\n1\n")
  (path / "sub").mkdir()
  (path / "sub" / "inner.csv").write_text("x")
  (path / "link").symlink_to(outside)
  (path / "part_01234567-89ab-cdef.parquet").write_bytes(b"other extension")
  return {p.name: (p.is_symlink(), p.read_bytes() if p.is_file() else None) for p in path.iterdir() if p.name not in earlier}


def test_numfiles_overwrite_removes_only_the_owned_parts(tmp_path):
  outside = tmp_path / "outside.txt"
  outside.write_text("outside")
  path = _append_dir(tmp_path, "out")
  old = set(os.listdir(path))
  foreign = _foreign_entries(path, outside)

  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode("overwrite").save(str(path))

  after = {p.name: (p.is_symlink(), p.read_bytes() if p.is_file() else None) for p in path.iterdir()}
  new = set(after) - set(foreign)
  assert len(new) == 2 and not new & old
  assert {k: after[k] for k in foreign} == foreign
  assert (path / "sub" / "inner.csv").read_text() == "x"
  assert outside.read_text() == "outside"
  assert sum(len(pd.read_csv(path / name)) for name in new) == 4


@pytest.mark.parametrize("decoy", [
  "link:part_01234567-89ab-cdef.csv",
  "dir:part-01234567-89ab-4def-8123-456789abcdef.csv",
  "file:xpart-01234567-89ab-4def-8123-456789abcdef.csv",
  "file:part-01234567-89ab-4def-8123-456789abcdef.csv.bak",
])
def test_numfiles_overwrite_keeps_what_only_looks_like_a_part(tmp_path, decoy):
  kind, name = decoy.split(":")
  outside = tmp_path / "outside.txt"
  outside.write_text("outside")
  path = _append_dir(tmp_path, "out")
  if kind == "link":
    (path / name).symlink_to(outside)
  elif kind == "dir":
    (path / name).mkdir()
  else:
    (path / name).write_text("keep")
  old = set(os.listdir(path)) - {name}

  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode("overwrite").save(str(path))

  assert (path / name).is_symlink() == (kind == "link") and (path / name).is_dir() == (kind == "dir")
  assert outside.read_text() == "outside"
  assert not old & set(os.listdir(path))
  assert len(os.listdir(path)) == 3


def test_numfiles_append_keeps_the_earlier_parts_and_the_foreign_entries(tmp_path):
  outside = tmp_path / "outside.txt"
  outside.write_text("outside")
  path = _append_dir(tmp_path, "out")
  old = _stats(path)
  foreign = _foreign_entries(path, outside)

  DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode("append").save(str(path))

  after = {p.name: (p.is_symlink(), p.read_bytes() if p.is_file() else None) for p in path.iterdir()}
  assert {k: after[k] for k in foreign} == foreign
  assert {name: (path / name).read_bytes() for name in old} == {name: v[0] for name, v in old.items()}
  assert len(after) == len(foreign) + 4


@pytest.mark.parametrize("mode", ["overwrite", "append"])
def test_a_destination_of_the_wrong_shape_is_refused_before_anything_is_written(tmp_path, mode):
  regular = tmp_path / "regular"
  regular.write_bytes(b"keep me")
  folder = tmp_path / "folder.csv"
  folder.mkdir()
  (folder / "inner.txt").write_text("inner")

  with pytest.raises(RandEngineError):
    DataGenerator(PK_SPEC).size(4).write.format("csv").option("numFiles", 2).mode(mode).save(str(regular))
  with pytest.raises(RandEngineError):
    DataGenerator(PK_SPEC).size(4).write.format("csv").mode(mode).save(str(folder))

  assert regular.read_bytes() == b"keep me"
  assert [p.name for p in folder.iterdir()] == ["inner.txt"]
  assert sorted(os.listdir(tmp_path)) == ["folder.csv", "regular"]


def _native_frame(df):
  import pyarrow as pa
  from decimal import Decimal
  return pd.DataFrame({
    "d": pd.array(pa.array([dt.date(2024, 1, 2), None], pa.date32()), dtype=pd.ArrowDtype(pa.date32())),
    "t": pd.array(pa.array([1704164645 * 10 ** 6, None], pa.timestamp("us", tz="UTC")), dtype=pd.ArrowDtype(pa.timestamp("us", tz="UTC"))),
    "n": pd.array(pa.array([Decimal("12.30"), None], pa.decimal128(10, 2)), dtype=pd.ArrowDtype(pa.decimal128(10, 2))),
  })


def _save_native(format_type, path):
  writer = DataGenerator(PK_SPEC).size(2).transformers([_native_frame]).write.format(format_type)
  if format_type == "sqlite":
    writer = writer.option("table", "t")
  writer.save(str(path))


def _only_file(path):
  return path if path.is_file() else next(p for p in path.iterdir())


def test_native_columns_csv_hold_the_text_form_and_empty_for_null(tmp_path):
  path = tmp_path / "out.csv"
  _save_native("csv", path)
  with open(_only_file(path), newline="") as f:
    assert list(__import__("csv").reader(f)) == [["d", "t", "n"], ["2024-01-02", "2024-01-02T03:04:05Z", "12.30"], ["", "", ""]]


def test_native_columns_json_hold_the_text_form_and_null(tmp_path):
  path = tmp_path / "out.json"
  _save_native("json", path)
  assert _only_file(path).read_text() == (
    '{"d":"2024-01-02","t":"2024-01-02T03:04:05Z","n":"12.30"}\n{"d":null,"t":null,"n":null}\n')


def test_native_columns_sqlite_hold_the_text_form_declared_text_and_null(tmp_path):
  path = tmp_path / "out.sqlite"
  _save_native("sqlite", path)
  assert _sqlite_rows(path, "t") == [("2024-01-02", "2024-01-02T03:04:05Z", "12.30"), (None, None, None)]
  with sqlite3.connect(path) as database:
    assert [r[2] for r in database.execute('PRAGMA table_info("t")')] == ["TEXT", "TEXT", "TEXT"]


def test_native_columns_parquet_keep_the_arrow_type(tmp_path):
  from decimal import Decimal
  path = tmp_path / "out.parquet"
  _save_native("parquet", path)
  table = pq.read_table(_only_file(path))
  assert [str(f.type) for f in table.schema] == ["date32[day]", "timestamp[us, tz=UTC]", "decimal128(10, 2)"]
  assert table.column("n").to_pylist() == [Decimal("12.30"), None]


def test_json_tz_aware_in_pandas_form_is_unchanged(tmp_path):
  path = tmp_path / "f.json"
  frame = pd.DataFrame({"utc": pd.to_datetime(["2024-01-01 00:00:00"], utc=True)})
  FileHandler.to_file("json", lambda: frame, str(path), {})()
  assert path.read_text() == '{"utc":1704067200000}\n'


REAL_NATIVE = {
  "d": {"method": "date", "start": "1901-01-01", "end": "1969-12-31", "null_rate": 0.5},
  "t": {"method": "timestamp", "start": "2020-01-01", "end": "2025-12-31", "null_rate": 0.5},
  "n": {"method": "decimal", "min": -5, "max": 5, "scale": 2, "null_rate": 0.5},
}
# the six rows of seed 7, from the stream primitives and text arithmetic alone; None is a null
REAL_NATIVE_TEXT = {
  "d": [None, "1904-06-04", "1939-10-05", None, "1944-06-09", None],
  "t": [None, "2024-07-25T09:46:09Z", "2020-10-13T03:12:04Z", "2021-03-23T10:32:10Z", None, None],
  "n": [None, "1.57", None, None, "-4.82", "4.44"],
}


def _save_real(format_type, path, columns):
  spec = {c: REAL_NATIVE[c] for c in columns}
  writer = DataGenerator(spec, seed=7).size(6).write.format(format_type)
  if format_type == "sqlite":
    writer = writer.option("table", "t")
  writer.save(str(path))
  return spec


def _written_text(format_type, path, columns):
  import csv, json
  file = _only_file(path)
  if format_type == "csv":
    with open(file, newline="") as f:
      rows = list(csv.reader(f))
    assert rows[0] == columns
    return {c: [(r or [""])[i] or None for r in rows[1:]] for i, c in enumerate(columns)}
  if format_type == "json":
    rows = [json.loads(line) for line in file.read_text().splitlines()]
    return {c: [r[c] for r in rows] for c in columns}
  with sqlite3.connect(path) as database:
    assert [r[2] for r in database.execute('PRAGMA table_info("t")')] == ["TEXT"] * len(columns)
    return {c: [r[i] for r in database.execute("SELECT * FROM t")] for i, c in enumerate(columns)}


@pytest.mark.parametrize("format_type", ["csv", "json", "sqlite"])
@pytest.mark.parametrize("columns", [["d", "t"], ["n"]])
def test_native_methods_read_back_from_csv_json_and_sqlite_as_their_one_text_form(tmp_path, format_type, columns):
  path = tmp_path / f"out.{format_type}"
  _save_real(format_type, path, columns)
  assert _written_text(format_type, path, columns) == {c: REAL_NATIVE_TEXT[c] for c in columns}


def test_date_and_timestamp_read_back_from_parquet_with_native_types_and_from_csv_json_and_sqlite_as_text(tmp_path):
  path = tmp_path / "out.parquet"
  spec = _save_real("parquet", path, ["d", "t"])
  table = pq.read_table(_only_file(path))
  assert [str(f.type) for f in table.schema] == ["date32[day]", "timestamp[us, tz=UTC]"]
  frame = DataGenerator(spec, seed=7).size(6).get_df()
  assert all(table.column(c).to_pylist() == pa.array(frame[c]).to_pylist() for c in "dt")
  assert table.column("d")[1].as_py() == dt.date(1904, 6, 4) and table.column("d")[0].as_py() is None
  assert table.column("t")[1].as_py() == dt.datetime(2024, 7, 25, 9, 46, 9, tzinfo=dt.timezone.utc)


def test_decimal_reads_back_from_parquet_as_decimal128_and_from_csv_json_and_sqlite_as_scale_digit_text(tmp_path):
  from decimal import Decimal
  path = tmp_path / "out.parquet"
  spec = _save_real("parquet", path, ["n"])
  table = pq.read_table(_only_file(path))
  assert [str(f.type) for f in table.schema] == ["decimal128(3, 2)"]
  assert table.column("n").to_pylist() == [None, Decimal("1.57"), None, None, Decimal("-4.82"), Decimal("4.44")]
  assert table.column("n").to_pylist() == pa.array(DataGenerator(spec, seed=7).size(6).get_df()["n"]).to_pylist()
  for format_type in ("csv", "json", "sqlite"):
    other = tmp_path / f"out.{format_type}"
    _save_real(format_type, other, ["n"])
    assert _written_text(format_type, other, ["n"]) == {"n": REAL_NATIVE_TEXT["n"]}


def test_the_instant_at_epoch_second_minus_one_is_written_as_the_last_second_of_1969(tmp_path):
  spec = {"t": {"method": "timestamp", "start": "1969-12-31 23:59:59", "end": "1970-01-01 00:00:00", "date_format": "%Y-%m-%d %H:%M:%S"}}
  path = tmp_path / "out.csv"
  DataGenerator(spec, seed=7).size(2).write.format("csv").save(str(path))
  with open(_only_file(path), newline="") as f:
    assert list(__import__("csv").reader(f)) == [["t"], ["1969-12-31T23:59:59Z"], ["1969-12-31T23:59:59Z"]]


DICT_POOL = {"c": {"method": "choice", "values": [{"a": 1}]}}


@pytest.mark.parametrize("format_type, options", [("csv", {}), ("sqlite", {"table": "t"})])
def test_a_pool_of_dicts_is_refused_by_csv_and_sqlite_with_a_fix(tmp_path, format_type, options):
  path = tmp_path / f"out.{format_type}"
  writer = DataGenerator(DICT_POOL, seed=1).size(2).write.format(format_type)
  for key, value in options.items():
    writer.option(key, value)
  with pytest.raises(RandEngineError) as error:
    writer.save(str(path))

  assert error.value.fix
  assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("format_type, read", [("parquet", pd.read_parquet), ("json", lambda path: pd.read_json(path, lines=True))])
def test_a_pool_of_dicts_reads_back_equal_from_parquet_and_json(tmp_path, format_type, read):
  path = tmp_path / f"out.{format_type}"
  DataGenerator(DICT_POOL, seed=1).size(2).write.format(format_type).save(str(path))

  assert read(path)["c"].tolist() == [{"a": 1}, {"a": 1}]


def _unreadable(path, case, save):
  """Leave at ``path`` an existing file that ``append`` cannot read and return its bytes."""
  if case == "garbage":
    path.write_bytes(b"not a compressed file\n" * 3)
  elif case == "truncated":
    save()
    path.write_bytes(path.read_bytes()[:-10])
  elif case == "damaged-row-group":
    save()
    data = path.read_bytes()
    path.write_bytes(data[:4] + b"\xff" * 40 + data[44:])
  else:
    save()
  data = path.read_bytes()
  if case == "no-read-permission":
    path.chmod(0)
    if os.access(path, os.R_OK):
      pytest.skip("this user reads a file without read permission")
  return data


@pytest.mark.parametrize("case", ["garbage", "truncated", "no-read-permission"])
@pytest.mark.parametrize("format_type,compression,name", [
  ("csv", "gzip", "out.csv.gz"), ("csv", "zip", "out.csv.zip"), ("csv", "bz2", "out.csv.bz2"), ("csv", "xz", "out.csv.xz"),
  ("json", "gzip", "out.json.gz"), ("json", "zip", "out.json.zip"), ("json", "bz2", "out.json.bz2"), ("json", "xz", "out.json.xz"),
  ("parquet", "snappy", "out.parquet"), ("csv", None, "out.csv"), ("json", None, "out.json"),
])
def test_append_onto_a_file_it_cannot_read_raises_rand_engine_error_and_leaves_it(tmp_path, format_type, compression, name, case):
  if compression is None and case != "no-read-permission":
    pytest.skip("append copies the bytes of an uncompressed text file")
  path = tmp_path / name

  def save(mode="overwrite"):
    writer = DataGenerator(PK_SPEC).size(100).write.format(format_type).mode(mode)
    (writer.option("compression", compression) if compression else writer).save(str(path))

  before = _unreadable(path, case, save)
  with pytest.raises(RandEngineError, match="append cannot read") as error:
    save("append")

  assert error.value.fix
  assert [entry.name for entry in tmp_path.iterdir()] == [name]
  path.chmod(0o600)
  assert path.read_bytes() == before


def test_append_onto_a_parquet_file_with_a_damaged_row_group_raises_rand_engine_error_and_leaves_it(tmp_path):
  path = tmp_path / "out.parquet"

  def save(mode="overwrite"):
    DataGenerator(PK_SPEC).size(100).write.format("parquet").mode(mode).save(str(path))

  before = _unreadable(path, "damaged-row-group", save)
  with pytest.raises(RandEngineError, match="append cannot read") as error:
    save("append")

  assert error.value.fix and path.read_bytes() == before
  assert [entry.name for entry in tmp_path.iterdir()] == ["out.parquet"]


def test_append_onto_a_zip_of_two_members_raises_rand_engine_error_with_a_fix(tmp_path):
  path = tmp_path / "out.csv.zip"
  with zipfile.ZipFile(path, "w") as archive:
    archive.writestr("a.csv", "id\n1\n")
    archive.writestr("b.csv", "id\n2\n")
  before = path.read_bytes()
  with pytest.raises(RandEngineError, match="exactly one data file") as error:
    DataGenerator(PK_SPEC).size(2).write.format("csv").option("compression", "zip").mode("append").save(str(path))

  assert error.value.fix and path.read_bytes() == before


# an object column or pool Arrow would end the process on; each case runs in its own process
_HEAD = """
import sys, tempfile, os
import numpy as np, pandas as pd
from rand_engine import DataGenerator, RandEngineError, SpecValidationError
D, B = np.datetime64("2024-01-01"), np.True_
"""


def _run(body):
  done = subprocess.run([sys.executable, "-W", "ignore", "-c", _HEAD + body], capture_output=True, text=True, timeout=60)
  assert done.returncode == 0, (done.returncode, done.stderr[-500:])
  return done.stdout.strip()


# arrays that are empty, 0-d or of another depth, then dates
_SHAPES = [
  "[np.array(['2024'], 'datetime64[s]'), np.array([])]", "[np.array([], 'datetime64[s]'), np.array([1, 2])]",
  "[np.array('2024', 'datetime64[s]'), np.array(True)]", "[np.array([['2024']], 'datetime64[s]'), np.array([1])]",
  "[{'a': np.array([], 'datetime64[s]')}, {'a': np.array([1.5])}]",
]


@pytest.mark.parametrize("values", [
  *_SHAPES, "[D, B]", "[D, np.int64(3)]", "[D, None, np.uint8(3)]", "[np.datetime64('NaT'), B]", "[D, np.float32('nan')]",
  "[[D], [B]]", "[(D, B)]", "[np.array([D]), [B]]", "[{'a': D}, {'a': B}]", "[{'a': [D, B]}]",
])
@pytest.mark.parametrize("fmt", ["parquet", "csv", "json", "sqlite", "start"])
def test_a_column_arrow_cannot_survive_is_refused_as_a_mix_of_types(fmt, values):
  out = _run(f"""
values = {values}
column = np.empty(len(values), object); column[:] = values
add = lambda df: df.assign(c=pd.Series(column, index=df.index, dtype=object))
spec = {{"i": {{"method": "integer", "min": 0, "max": 9}}}}
folder = tempfile.mkdtemp()
try:
  generator = DataGenerator(spec, seed=1).size(len(values)).transformers([add])
  if "{fmt}" == "start":
    generator.writeStream.format("parquet").trigger(0).option("timeout", 0).start(folder)
  else:
    writer = generator.write.format("{fmt}")
    (writer.option("table", "t") if "{fmt}" == "sqlite" else writer).save(os.path.join(folder, "out"))
  print("written")
except RandEngineError as error:
  print(bool(error.fix), os.listdir(folder), error)
""")
  if fmt in ("parquet", "csv", "start"):
    assert out.startswith("True [] column 'c' holds values Arrow cannot write: ")
  else:  # pandas writes what JSON can hold, and SQLite judges each value
    assert out == "written" or out.startswith("True [] ")


@pytest.mark.parametrize("method, params", [
  ("weighted_choice", "{'weights': {D: 1, B: 1}}"),
  ("choice_map", "{'cols': ['a', 'b'], 'map': {'x': [D], 'y': [B]}}"),
  ("weighted_choice_map", "{'cols': ['a', 'b'], 'map': {'x': [(D, 1)], 'y': [(B, 1)]}}"),
  ("choice_levels", "{'cols': ['a', 'b'], 'map': {'x': [[D, B]]}}"),
])
def test_a_pool_arrow_cannot_survive_generates_and_is_refused_when_written_to_parquet(method, params):
  out = _run(f"""
spec = {{"c": {{"method": "{method}", **{params}}}}}
generator = DataGenerator(spec, seed=1).size(20)
print(len(generator.get_df()))
for size in (20, 0):
  try:
    generator.size(size).write.format("parquet").save(os.path.join(tempfile.mkdtemp(), "out"))
  except RandEngineError:
    print("refused")
""")
  assert out.split() == ["20", "refused", "refused"]


def test_map_keys_arrow_cannot_survive_are_refused_by_the_one_type_rule():
  out = _run("""
try:
  DataGenerator({"c": {"method": "choice_map", "cols": ["a", "b"], "map": {D: ["u"], B: ["v"]}}}, seed=1)
except SpecValidationError as error:
  print(error)
""")
  assert "categories must hold one type" in out


def test_a_struct_whose_fields_hold_one_type_each_is_still_written():
  out = _run("""
column = np.empty(2, object); column[:] = [{"a": np.datetime64("2024-01-01", "s"), "b": np.int64(1)}] * 2
add = lambda df: df.assign(c=pd.Series(column, index=df.index, dtype=object))
path = os.path.join(tempfile.mkdtemp(), "out.parquet")
DataGenerator({"i": {"method": "integer", "min": 0, "max": 9}}, seed=1).size(2).transformers([add]).write.format("parquet").save(path)
print(len(pd.read_parquet(path)))
""")
  assert out == "2"


def _files(folder):
  return [path for path in folder.rglob("*") if path.is_file()]


def _column_of(values, repair=None):
  def add(df):
    column = pd.Series(np.fromiter(values, object, 2), index=df.index, dtype=object)
    df = df.assign(c=column)
    if repair:
      exec(repair, {"df": df})
    return df

  return DataGenerator(PK_SPEC).size(2).transformers([add])


def _write(generator, sink, folder):
  if sink == "start":  # a pause longer than the Windows clock's step: one pass
    generator.writeStream.format("parquet").trigger(0.05).option("timeout", 0).start(str(folder / "out"))
    return
  writer = generator.write.format(sink)
  (writer.option("table", "t") if sink == "sqlite" else writer).save(str(folder / "out"))


_LOOP = []
_LOOP.append(_LOOP)
_UNWRITABLE = {
  "days": [np.datetime64("2024-01-01"), np.datetime64("2024-01-02")],
  "seconds": [np.datetime64("2024-01-01", "s")] * 2,
  "years": [np.datetime64("2024"), np.datetime64("2025")],
  "date-then-datetime64": [dt.date(2024, 1, 1), np.datetime64("2024-01-02")],
  "timedelta-days": [np.timedelta64(1, "D"), np.timedelta64(2, "D")],
  "int-beyond-int64": [2**70, 1],
  "surrogate": ["\ud800", "a"],
  "surrogate-in-a-dict": [{"a": "\ud800"}] * 2,
  "bytes-not-utf8": [b"\xff", b"a"],
  "empty-dicts": [{}, {}],
  "year-1": [dt.date(1, 1, 1)] * 2,
  "period": [pd.Period("2024")] * 2,
  "void": [np.void(b"ab")] * 2,
  "float16": [np.float16(1)] * 2,
  "longdouble": [np.longdouble(1)] * 2,
  "uuid": [uuid.UUID(int=1)] * 2,
  "fraction": [fractions.Fraction(1, 2)] * 2,
  "list-that-holds-itself": [_LOOP, _LOOP],
}

# the cases where the writer does not know which column failed
_NO_COLUMN = {("surrogate", "sqlite"), ("bytes-not-utf8", "csv"), ("empty-dicts", "csv"), ("empty-dicts", "parquet"), ("empty-dicts", "start")}
try:  # a PyArrow that types a uuid.UUID builds the table, and the CSV writer that refuses it knows no column
  pa.array([uuid.UUID(int=1)])
  _NO_COLUMN.add(("uuid", "csv"))
except pa.ArrowException:
  pass
_WORDS = "turn the values into numbers or UTF-8 text in a transformers() function"
_AS_TEXT = "df['c'] = df['c'].astype(object).map(lambda v: str(v).encode('utf-8', 'replace').decode())"


@pytest.mark.parametrize("name", _UNWRITABLE)
@pytest.mark.parametrize("sink", ["csv", "json", "parquet", "sqlite", "start"])
def test_a_value_a_writer_cannot_take_is_written_or_refused_with_a_fix_that_works(tmp_path, name, sink):
  values = _UNWRITABLE[name]
  try:
    _write(_column_of(values), sink, tmp_path)
    return
  except RandEngineError as error:
    fix = error.fix

  if (name, sink) in _NO_COLUMN:
    assert fix == _WORDS
    repair = _AS_TEXT  # the words, followed by hand
  else:
    assert fix and "df['c'] = " in fix
    repair = fix[fix.index("df['c'] = "):]
  assert _files(tmp_path) == []  # a stream leaves the folder it made, with no part
  _write(_column_of(values, repair), sink, tmp_path)
  assert len(_files(tmp_path)) == 1


def _refused_appending_another_schema(folder):
  path = str(folder / "out")
  DataGenerator(PK_SPEC).size(2).write.format("parquet").save(path)
  _column_of(["a", "b"]).write.format("parquet").mode("append").save(path)


@contextmanager
def _a_disk_that_fills():
  """Yield ``fill(size)``: from the call to the end of the block, no file grows past ``size`` bytes."""
  import resource
  import signal

  limits = resource.getrlimit(resource.RLIMIT_FSIZE)
  handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
  try:
    yield lambda size: resource.setrlimit(resource.RLIMIT_FSIZE, (size, limits[1]))
  finally:
    resource.setrlimit(resource.RLIMIT_FSIZE, limits)
    signal.signal(signal.SIGXFSZ, handler)


def _append_on_a_disk_that_fills(folder):
  path = str(folder / "out")
  DataGenerator(PK_SPEC).size(2).write.format("parquet").save(path)
  batches = []

  def fill_after_the_first_batch(df):  # the block raises, then the footer of the close fails
    batches.append(len(df))
    if len(batches) == 2:
      fill(1)
      raise ValueError("the transformer's own error")
    return df

  with _a_disk_that_fills() as fill:
    DataGenerator(PK_SPEC).size(4).transformers([fill_after_the_first_batch]).write.format("parquet").mode("append").option("maxRowsPerBatch", 2).save(path)


def _save_on_a_full_disk(folder):
  with _a_disk_that_fills() as fill:
    fill(1)
    DataGenerator(PK_SPEC).size(2).write.format("parquet").save(str(folder / "out"))


def _append_onto_a_file_that_is_not_parquet(folder):
  (folder / "out.parquet").write_text("not parquet, though named so")
  DataGenerator(PK_SPEC).size(2).write.format("parquet").mode("append").save(str(folder / "out"))


_ERRORS = {"append-on-a-disk-that-fills": ValueError}  # the first error is the one raised
_REFUSED = {
  "parquet": lambda folder: _write(_column_of([{}, {}]), "parquet", folder),
  "parquet-of-no-rows": lambda folder: DataGenerator({"c": {"method": "choice", "values": [{}]}}).size(0).write.format("parquet").save(str(folder / "out")),
  "csv-of-no-rows": lambda folder: DataGenerator({"c": {"method": "choice", "values": [{"a": 1}]}}).size(0).write.format("csv").save(str(folder / "out")),
  "stream": lambda folder: _write(_column_of([{}, {}]), "start", folder),
  "parquet-append-of-another-schema": _refused_appending_another_schema,
  "append-on-a-disk-that-fills": _append_on_a_disk_that_fills,
  "parquet-on-a-full-disk": _save_on_a_full_disk,
  "parquet-append-onto-a-file-that-is-not-parquet": _append_onto_a_file_that_is_not_parquet,
}


@pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="the open files of a process are listed under /proc")
@pytest.mark.parametrize("name", _REFUSED)
def test_a_refused_write_leaves_no_file_of_the_output_open(tmp_path, name):
  with pytest.raises(_ERRORS.get(name, RandEngineError)) as error:
    _REFUSED[name](tmp_path)
  # the exception is still held, so nothing it references has been collected
  links = [os.path.join("/proc/self/fd", fd) for fd in os.listdir("/proc/self/fd")]
  held = [target for link in links if os.path.islink(link) and (target := os.readlink(link)).startswith(str(tmp_path.resolve()))]
  assert (error.value.__traceback__ is not None, held) == (True, [])


def _home_and_cwd(tmp_path, monkeypatch):
  home, cwd = tmp_path / "home", tmp_path / "cwd"
  home.mkdir()
  (cwd / "~").mkdir(parents=True)
  monkeypatch.setenv("HOME", str(home))
  monkeypatch.setenv("USERPROFILE", str(home))
  monkeypatch.chdir(cwd)
  return home, cwd / "~"


def test_a_parquet_stream_to_a_folder_under_the_home_writes_there(tmp_path, monkeypatch):
  home, _ = _home_and_cwd(tmp_path, monkeypatch)
  (home / "out").mkdir()
  DataGenerator(PK_SPEC).size(2).writeStream.format("parquet").trigger(0.05).option("timeout", 0).start("~/out")
  assert [len(pd.read_parquet(part)) for part in (home / "out").iterdir()] == [2]


def test_an_append_reads_the_parquet_file_it_replaces(tmp_path, monkeypatch):
  home, literal = _home_and_cwd(tmp_path, monkeypatch)
  DataGenerator(PK_SPEC).size(5).write.format("parquet").save(str(home / "x.parquet"))
  DataGenerator(PK_SPEC).size(3).write.format("parquet").save(str(tmp_path / "three.parquet"))
  (tmp_path / "three.parquet").rename(literal / "x.parquet")

  DataGenerator(PK_SPEC).size(2).write.format("parquet").mode("append").save("~/x.parquet")

  assert (len(pd.read_parquet(literal.resolve() / "x.parquet")), len(pd.read_parquet(home / "x.parquet"))) == (5, 5)


@pytest.mark.skipif(os.name == "nt", reason="Windows drops '..' from a path before it follows a link")
@pytest.mark.parametrize("fmt, read", [("csv", pd.read_csv), ("json", lambda path: pd.read_json(path, lines=True)), ("parquet", pd.read_parquet)])
def test_a_path_through_a_link_and_dots_is_the_file_the_system_names(tmp_path, monkeypatch, fmt, read):
  (tmp_path / "far" / "dir").mkdir(parents=True)
  (tmp_path / "link").symlink_to(tmp_path / "far" / "dir", target_is_directory=True)
  monkeypatch.chdir(tmp_path)
  writer = DataGenerator(PK_SPEC).size(2).write.format(fmt)
  writer.save("link/../x")
  writer.mode("append").save("link/../x")
  assert len(read(tmp_path / "far" / f"x.{fmt}")) == 4
  assert sorted(path.name for path in (tmp_path / "far").iterdir()) == ["dir", f"x.{fmt}"]


def test_a_refusal_that_knows_no_column_names_none_in_its_fix(tmp_path):
  def add(text):
    def transform(df):
      column = pd.Series([{"a": 1}, {"a": 2}], index=df.index, dtype=object)
      return df.assign(payload=column.map(str) if text else column)

    return DataGenerator(PK_SPEC).size(2).transformers([transform])

  with pytest.raises(RandEngineError, match="the frame holds values Arrow cannot write") as error:
    add(text=False).write.format("csv").save(str(tmp_path / "out.csv"))

  assert error.value.fix == _WORDS
  add(text=True).write.format("csv").save(str(tmp_path / "out.csv"))
  assert pd.read_csv(tmp_path / "out.csv")["payload"].tolist() == ["{'a': 1}", "{'a': 2}"]


@pytest.mark.parametrize("sink", ["csv", "json", "parquet", "sqlite", "start", "stream_dict"])
def test_two_columns_of_one_name_are_refused_by_every_sink(tmp_path, sink):
  generator = DataGenerator(PK_SPEC).size(2).transformers([lambda df: pd.concat([df, df], axis=1)])
  assert list(generator.get_df().columns) == ["id", "id"]
  with pytest.raises(RandEngineError, match="two columns are named 'id'") as error:
    next(generator.stream_dict()) if sink == "stream_dict" else _write(generator, sink, tmp_path)

  assert error.value.fix
  assert _files(tmp_path) == []


@pytest.mark.parametrize("values, read", [
  ([np.datetime64("2024-01-01", "s"), np.float64("nan")], [pd.Timestamp("2024-01-01"), pd.NaT]),
  ([{"a": np.datetime64("2024-01-01", "s")}, {"a": np.float64("nan")}], [{"a": pd.Timestamp("2024-01-01")}, {"a": None}]),
], ids=["column", "struct-field"])
def test_a_numpy_nan_beside_a_datetime64_is_a_null(tmp_path, values, read):
  _write(_column_of(values), "parquet", tmp_path)
  assert pd.read_parquet(tmp_path / "out.parquet")["c"].tolist() == read


def _with_object_column(values, fix=None):
  def add(df):
    column = pd.Series(values, index=df.index, dtype=object)
    return df.assign(c=column if fix is None else column.astype(fix))

  return DataGenerator(PK_SPEC).size(2).transformers([add])


@pytest.mark.parametrize("values, repair", [
  ([np.datetime64("2024-01-01"), np.datetime64("2024-01-02")], "datetime64[s]"),
  ([np.datetime64("2024"), np.datetime64("2025")], "datetime64[s]"),
  ([dt.date(2024, 1, 1), np.datetime64("2024-01-02")], str),
  ([np.timedelta64(1, "D"), np.timedelta64(2, "D")], str),
], ids=["days", "years", "date-then-datetime64", "timedelta-days"])
@pytest.mark.parametrize("format_type", ["csv", "parquet"])
def test_an_object_column_arrow_cannot_type_is_refused_with_a_fix_that_works(tmp_path, values, repair, format_type):
  with pytest.raises(RandEngineError, match="column 'c' holds values Arrow cannot write") as error:
    _with_object_column(values).write.format(format_type).save(str(tmp_path / "out"))

  assert "df['c'] = " in error.value.fix
  assert list(tmp_path.iterdir()) == []
  _with_object_column(values, repair).write.format(format_type).save(str(tmp_path / "out"))
  assert [entry.name for entry in tmp_path.iterdir()] == [f"out.{format_type}"]


_ONE_TEXT = {1: {"method": "integer", "min": 0, "max": 9}, "1": {"method": "integer", "min": 0, "max": 9}}


@pytest.mark.parametrize("size", [0, 2])
@pytest.mark.parametrize("sink", ["csv", "json", "parquet", "sqlite", "start"])
def test_two_names_a_file_would_show_alike_are_refused_by_every_file_writer(tmp_path, sink, size):
  generator = DataGenerator(_ONE_TEXT, seed=1).size(size)
  assert list(generator.get_df().columns) == [1, "1"]
  with pytest.raises(RandEngineError, match="two columns are named '1'") as error:
    _write(generator, sink, tmp_path)

  assert error.value.fix
  assert _files(tmp_path) == []
  renamed = DataGenerator({"one": _ONE_TEXT[1], "1": _ONE_TEXT["1"]}, seed=1).size(size)
  _write(renamed, sink, tmp_path)
  assert _files(tmp_path) != []


def test_stream_dict_keeps_both_names_that_a_file_would_show_alike():
  record = next(DataGenerator(_ONE_TEXT, seed=1).size(1).stream_dict())
  assert {1, "1"} <= set(record)
