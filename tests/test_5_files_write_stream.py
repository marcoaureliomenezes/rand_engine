"""Stream writer: a callable generator size is re-read per microbatch; timeout and trigger take their defaults, an abandoned chain's options do not leak; each .writeStream access is a fresh writer; no size fails before an overwrite deletes anything."""
import ntpath
import os
import pandas as pd
import glob
import time
import typing
import uuid
import pytest
from types import SimpleNamespace
from rand_engine.file_handlers import _writer_stream, file_handler

from rand_engine.file_handlers._writer_stream import FileStreamWriter
from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import RandEngineError
from tests.fixtures.f1_data_generator_specs_right import (
    rand_spec_with_kwargs,
    rand_spec_with_args
)


from tests.fixtures.f3_integrations import (
    create_output_dir,
    df_size,
    microbatch_size,
    batch_size,
    base_path_files_test,
    size_in_mb
)


@pytest.mark.parametrize("format_type,compression,file_path", [
    ("csv", None, "/streaming/default/clients"),
    ("csv", "gzip", "/streaming/gzip/clients"),
    ("csv", "zip", "/streaming/zip/clients"),
    ("csv", "bz2", "/streaming/bz2/clients"),
    ("json", None, "/streaming/default/clients"),
    ("json", "gzip", "/streaming/gzip/clients"),
    ("json", "zip", "/streaming/zip/clients"),
    ("json", "bz2", "/streaming/bz2/clients"),
    ("parquet", None, "/streaming/default/clients"),
    ("parquet", "gzip", "/streaming/gzip/clients"),
    ("parquet", "snappy", "/streaming/snappy/clients"),
    ("parquet", "zstd", "/streaming/zstd/clients"),
    ("parquet", "brotli", "/streaming/brotli/clients"),

    ])
def test_writing_multiple_files(
  rand_spec_with_kwargs,
  base_path_files_test,
  format_type,
  compression,
  file_path
):
  path = f"{base_path_files_test}/{format_type}/{file_path}"
  start_time = time.monotonic()
  _ = (
    DataGenerator(rand_spec_with_kwargs)
      .size(10**1)
      .writeStream
      .mode("overwrite")
      .format(format_type)
      .option("compression", compression)
      .option("timeout", 0.1)
      .trigger(interval=0.01)
      .start(path)
  )

  elapsed_time = time.monotonic() - start_time
  files = glob.glob(f"{path}/*")
  assert elapsed_time > 0.1
  assert len(files) >= 1


@pytest.mark.parametrize("format_type,compression,file_path", [
    ("csv", None, "/streaming/default/clients"),
    ("csv", "gzip", "/streaming/gzip/clients"),
    ("csv", "zip", "/streaming/zip/clients"),
    ("csv", "bz2", "/streaming/bz2/clients"),
    ("json", None, "/streaming/default/clients"),
    ("json", "gzip", "/streaming/gzip/clients"),
    ("json", "zip", "/streaming/zip/clients"),
    ("json", "bz2", "/streaming/bz2/clients"),
    ("parquet", None, "/streaming/default/clients"),
    ("parquet", "gzip", "/streaming/gzip/clients"),
    ("parquet", "snappy", "/streaming/snappy/clients"),
    ("parquet", "zstd", "/streaming/zstd/clients"),
    ("parquet", "brotli", "/streaming/brotli/clients"),

    ])
def test_writing_multiple_files_append(
  rand_spec_with_kwargs,
  base_path_files_test,
  format_type,
  compression,
  file_path
):
  path = f"{base_path_files_test}/{format_type}/{file_path}"
  start_time = time.monotonic()
  writer = (
    DataGenerator(rand_spec_with_kwargs)
      .size(10**1)
      .writeStream
      .format(format_type)
      .option("compression", compression)
      .option("timeout", 0.1)
      .trigger(interval=0.01)
  )
  writer.mode("overwrite").start(path)
  writer.mode("append").start(path)

  elapsed_time = time.monotonic() - start_time
  files = glob.glob(f"{path}/*")
  assert 0.2 < elapsed_time < 5
  assert len(files) >= 2


def test_stream_defaults_timeout_20s_trigger_1s(rand_spec_with_kwargs, base_path_files_test, monkeypatch):
  clock = {"now": 0.0}
  def sleep(seconds): clock["now"] += seconds
  monkeypatch.setattr(_writer_stream, "time", SimpleNamespace(time=lambda: clock["now"], monotonic=lambda: clock["now"], sleep=sleep))
  path = f"{base_path_files_test}/csv/streaming/defaults/clients"
  sizes = iter(range(1, 100))
  g = DataGenerator(rand_spec_with_kwargs).size(lambda: next(sizes))
  g.writeStream.format("parquet").option("timeout", 1)  # an abandoned chain must not leak (fresh writer per access)
  g.writeStream.start(path)
  # one file per 1 s tick until the clock passes 20 s; the callable size is re-read per microbatch
  assert sorted(len(pd.read_csv(f)) for f in glob.glob(f"{path}/*")) == list(range(1, 22))


def test_stream_timeout_ignores_a_wall_clock_jump(rand_spec_with_kwargs, tmp_path, monkeypatch):
  wall, mono = {"now": 0.0}, {"now": 0.0}
  def sleep(seconds):
    mono["now"] += seconds
    wall["now"] += 3600
  monkeypatch.setattr(_writer_stream, "time", SimpleNamespace(time=lambda: wall["now"], monotonic=lambda: mono["now"], sleep=sleep))
  DataGenerator(rand_spec_with_kwargs).size(2).writeStream.format("csv").option("timeout", 2.5).start(str(tmp_path / "out"))
  assert len(os.listdir(tmp_path / "out")) == 3


def _raise_on_write(monkeypatch, generator):
  def disk_full(*args, **kwargs): raise OSError("disk full")
  monkeypatch.setattr(file_handler.pq.ParquetWriter, "write_table", disk_full)
  return generator


def _text_after_the_first_chunk(monkeypatch, generator):
  seen = []
  return generator.transformers([lambda df: df.assign(x="text") if seen else seen.append(1) or df])


@pytest.mark.parametrize("break_first_pass, error", [
  (lambda monkeypatch, generator: generator.transformers([lambda df: 1 / 0]), ZeroDivisionError),
  (lambda monkeypatch, generator: generator.transformers([lambda df: df.assign(x=pd.Series([1, "a"] * (len(df) // 2), dtype=object))]), RandEngineError),
  (_text_after_the_first_chunk, RandEngineError),
  (_raise_on_write, OSError),
], ids=["transformer_raises", "mixed_types", "budget_chunk_type", "write_error"])
def test_a_first_pass_that_fails_leaves_the_folder_as_it_was(tmp_path, monkeypatch, break_first_pass, error):
  spec = {"x": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}
  out = tmp_path / "out"
  DataGenerator(spec, seed=1).size(2).writeStream.format("parquet").option("timeout", 0).trigger(0).start(str(out))
  (out / "keep.txt").write_text("mine")
  before = {f.name: f.read_bytes() for f in out.iterdir()}
  generator = break_first_pass(monkeypatch, DataGenerator(spec, seed=1, max_memory="151MB").size(200_000))

  with pytest.raises(error):
    generator.writeStream.format("parquet").option("timeout", 0).trigger(0).start(str(out))

  assert {f.name: f.read_bytes() for f in out.iterdir()} == before


def test_an_earlier_part_removed_during_the_first_pass_does_not_stop_the_stream(tmp_path):
  spec = {"x": {"method": "integer", "min": 0, "max": 9}}
  out = tmp_path / "out"
  DataGenerator(spec, seed=1).size(2).writeStream.option("timeout", 0).trigger(0.05).start(str(out))
  [earlier] = out.iterdir()
  generator = DataGenerator(spec, seed=1).size(2).transformers([lambda df: earlier.unlink() or df])

  generator.writeStream.option("timeout", 0).trigger(0.05).start(str(out))

  [part] = out.iterdir()
  assert part != earlier


def test_no_size_fails_before_overwrite_deletes(rand_spec_with_kwargs, base_path_files_test):
  path = f"{base_path_files_test}/csv/streaming/no_size/clients"
  os.makedirs(path, exist_ok=True)
  open(f"{path}/keep.csv", "w").close()
  with pytest.raises(RandEngineError) as error:
    DataGenerator(rand_spec_with_kwargs).writeStream.mode("overwrite").start(path)
  assert str(error.value) == "No size set: call .size(n) with an int or a callable returning one."
  assert os.listdir(path) == ["keep.csv"]


@pytest.mark.parametrize("format_type,reader", [
  ("csv", lambda f: pd.read_csv(f, sep=";", compression="gzip")),
  ("parquet", pd.read_parquet),
])
def test_stream_writes_through_pyarrow(rand_spec_with_kwargs, tmp_path, format_type, reader):
  options = {"csv": {"sep": ";", "compression": "gzip"}, "parquet": {"compression": "zstd"}}[format_type]
  writer = DataGenerator(rand_spec_with_kwargs).size(3).writeStream.format(format_type).options(timeout=0, **options).trigger(0.05)
  writer.start(str(tmp_path / "out"))
  [file] = glob.glob(str(tmp_path / "out" / "*"))
  frame = reader(file)
  assert len(frame) == 3 and list(frame.columns) == list(rand_spec_with_kwargs)


@pytest.mark.parametrize("format_type,accepted", [
  ("csv", "index, sep, compression, timeout"),
  ("json", "orient, force_ascii, compression, timeout"),
  ("parquet", "compression, timeout"),
])
def test_undocumented_option_fails_before_overwrite_deletes(rand_spec_with_kwargs, tmp_path, format_type, accepted):
  path = str(tmp_path / "clients")
  os.makedirs(path)
  open(f"{path}/keep.csv", "w").close()
  with pytest.raises(RandEngineError, match=f"^{format_type} option 'engine' is not documented; accepted: {accepted}$"):
    DataGenerator(rand_spec_with_kwargs).size(2).writeStream.format(format_type).option("engine", "x").mode("overwrite").start(path)
  assert os.listdir(path) == ["keep.csv"]


def test_unsupported_stream_format_raises_naming_it_and_writes_nothing(rand_spec_with_kwargs, tmp_path):
  path = tmp_path / "out"
  with pytest.raises(RandEngineError, match=r"^unsupported write format 'xml'$"):
    DataGenerator(rand_spec_with_kwargs).size(2).writeStream.format("xml").option("timeout", 0).trigger(0).start(str(path))
  assert not path.exists()


def test_trigger_interval_is_annotated_float():
  assert typing.get_type_hints(FileStreamWriter.trigger)["interval"] is float


def test_trigger_refuses_the_old_parameter_name(rand_spec_with_kwargs):
  stream = DataGenerator(rand_spec_with_kwargs).size(2).writeStream

  with pytest.raises(TypeError):
    stream.trigger(**{"frequency": 0.1})


def test_sqlite_stream_refusal_happens_before_creating_output(tmp_path):
  path = tmp_path / "sqlite-stream"
  path.mkdir()
  sentinel = path / "keep.txt"
  sentinel.write_text("keep", encoding="utf-8")

  with pytest.raises(RandEngineError):
    (
      DataGenerator({"row": {"method": "integer", "min": 0, "max": 9}})
      .size(2)
      .writeStream
      .format("sqlite")
      .option("table", "events")
      .start(str(path))
    )

  assert sentinel.read_text(encoding="utf-8") == "keep"
  assert sorted(file.name for file in path.iterdir()) == ["keep.txt"]


def test_stream_bare_name_resolves_against_cwd(rand_spec_with_kwargs, tmp_path, monkeypatch):
  monkeypatch.chdir(tmp_path)
  name = f"re-{uuid.uuid4().hex}"
  (DataGenerator(rand_spec_with_kwargs, seed=42).size(7).writeStream
    .format("csv").mode("overwrite").option("timeout", 0.3).trigger(interval=0.1).start(name))
  files = os.listdir(tmp_path / name)
  assert files
  assert all(len(pd.read_csv(tmp_path / name / f)) == 7 for f in files)


def test_stream_drive_relative_path_stays_drive_relative(rand_spec_with_kwargs, tmp_path, monkeypatch):
  monkeypatch.chdir(tmp_path)
  windows_os = SimpleNamespace(**{**vars(os), "path": ntpath})
  monkeypatch.setattr(_writer_stream, "os", windows_os)
  monkeypatch.setattr(file_handler, "os", windows_os)
  drive = ntpath.splitdrive(str(tmp_path))[0] or "C:"
  name = f"{drive}re-{uuid.uuid4().hex}"
  (DataGenerator(rand_spec_with_kwargs, seed=42).size(7).writeStream
    .format("csv").mode("overwrite").option("timeout", 0.3).trigger(interval=0.1).start(name))
  parts = glob.glob(ntpath.join(name, "part-*.csv"))
  assert parts
  assert all(len(pd.read_csv(f)) == 7 for f in parts)


def test_stream_bare_drive_path_writes_into_drive_folder_not_root(rand_spec_with_kwargs, tmp_path, monkeypatch):
  monkeypatch.chdir(tmp_path)
  windows_os = SimpleNamespace(**{**vars(os), "path": ntpath})
  monkeypatch.setattr(_writer_stream, "os", windows_os)
  monkeypatch.setattr(file_handler, "os", windows_os)
  drive = ntpath.splitdrive(str(tmp_path))[0] or "C:"
  (DataGenerator(rand_spec_with_kwargs, seed=42).size(7).writeStream
    .format("csv").option("timeout", 0.3).trigger(interval=0.1).start(drive))
  assert glob.glob(ntpath.join(drive, "part-*.csv"))


def test_overwrite_start_keeps_a_subfolder_and_removes_the_owned_parts(tmp_path):
  out = tmp_path / "out"
  (out / "sub").mkdir(parents=True)
  (out / "sub" / "inner.txt").write_text("x")
  (out / "a.csv").write_text("x")
  (out / "keep.txt").write_text("keep")
  (out / "part_original.csv").write_text("x")
  (out / "part-01234567-89ab-4def-8123-456789abcdef.json").write_text("other extension")
  outside = tmp_path / "outside.txt"
  outside.write_text("outside")
  (out / "link").symlink_to(outside)
  owned = [out / f"part-{uuid.uuid4()}.csv" for _ in range(2)]
  for p in owned:
    p.write_text("old")
  foreign = {p.name: (p.is_symlink(), p.read_bytes() if p.is_file() else None) for p in out.iterdir() if p not in owned}
  spec = {"id": {"method": "integer", "min": 0, "max": 9}}
  DataGenerator(spec, seed=1).size(5).writeStream.format("csv").option("timeout", 0.3).mode("overwrite").trigger(0.1).start(str(out))
  after = {p.name: (p.is_symlink(), p.read_bytes() if p.is_file() else None) for p in out.iterdir()}
  new = set(after) - set(foreign)
  assert new and not new & {p.name for p in owned}
  assert all(len(pd.read_csv(out / n)) == 5 for n in new)
  assert {k: after[k] for k in foreign} == foreign
  assert (out / "sub" / "inner.txt").read_text() == "x"


@pytest.mark.parametrize("decoy", [
  "link:part_01234567-89ab-cdef.csv",
  "dir:part-01234567-89ab-4def-8123-456789abcdef.csv",
  "file:xpart-01234567-89ab-4def-8123-456789abcdef.csv",
  "file:part-01234567-89ab-4def-8123-456789abcdef.csv.bak",
])
def test_overwrite_start_keeps_what_only_looks_like_a_part(tmp_path, decoy):
  kind, name = decoy.split(":")
  out = tmp_path / "out"
  out.mkdir()
  outside = tmp_path / "outside.txt"
  outside.write_text("outside")
  if kind == "link":
    (out / name).symlink_to(outside)
  elif kind == "dir":
    (out / name).mkdir()
  else:
    (out / name).write_text("keep")
  old = out / f"part-{uuid.uuid4()}.csv"
  old.write_text("old")
  spec = {"id": {"method": "integer", "min": 0, "max": 9}}
  DataGenerator(spec, seed=1).size(5).writeStream.format("csv").option("timeout", 0.3).mode("overwrite").trigger(0.1).start(str(out))
  assert (out / name).is_symlink() == (kind == "link") and (out / name).is_dir() == (kind == "dir")
  assert outside.read_text() == "outside"
  assert os.path.lexists(out / name)
  if kind == "file":
    assert (out / name).read_text() == "keep"
  assert not old.exists()


def test_append_start_keeps_the_earlier_parts(tmp_path):
  out = tmp_path / "out"
  out.mkdir()
  old = out / f"part-{uuid.uuid4()}.csv"
  old.write_text("old")
  spec = {"id": {"method": "integer", "min": 0, "max": 9}}
  DataGenerator(spec, seed=1).size(5).writeStream.format("csv").option("timeout", 0.3).mode("append").trigger(0.1).start(str(out))
  assert old.read_text() == "old" and len(os.listdir(out)) > 1


@pytest.mark.parametrize("mode", ["ignore", "errorifexists", "apend", "replace", "", None])
def test_mode_refuses_every_value_but_overwrite_and_append(rand_spec_with_kwargs, tmp_path, mode):
  out = tmp_path / "refused"

  with pytest.raises(RandEngineError):
    DataGenerator(rand_spec_with_kwargs).size(2).writeStream.format("csv").mode(mode).option("timeout", 0.3).start(str(out))

  assert not out.exists() and os.listdir(tmp_path) == []


@pytest.mark.parametrize("mode", ["overwrite", "append"])
@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
def test_overwrite_and_append_are_accepted_for_every_format(rand_spec_with_kwargs, tmp_path, mode, format_type):
  out = tmp_path / "ok"

  (DataGenerator(rand_spec_with_kwargs).size(2).writeStream.format(format_type).mode(mode)
    .option("timeout", 0.3).trigger(interval=0.1).start(str(out)))

  assert os.listdir(out)


@pytest.mark.parametrize("mode", ["overwrite", "append"])
def test_a_destination_of_the_wrong_shape_is_refused_before_anything_is_written(tmp_path, mode):
  regular = tmp_path / "regular"
  regular.write_bytes(b"keep me")
  spec = {"id": {"method": "integer", "min": 0, "max": 9}}

  with pytest.raises(RandEngineError):
    DataGenerator(spec, seed=1).size(2).writeStream.format("csv").mode(mode).option("timeout", 0.3).start(str(regular))

  assert regular.read_bytes() == b"keep me"
  assert os.listdir(tmp_path) == ["regular"]
