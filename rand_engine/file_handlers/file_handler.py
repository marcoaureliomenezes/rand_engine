import bz2
import gzip
import lzma
import math
import os
import zipfile
import zlib
from contextlib import contextmanager, suppress
from typing import Callable

import pyarrow as pa
import pyarrow.csv as pa_csv
import pyarrow.parquet as pq
from pandas import ArrowDtype, DataFrame as PDDataFrame, DatetimeTZDtype
from pandas.arrays import ArrowExtensionArray

from rand_engine.core._np_core import arrow_safe, native_text
from rand_engine.validators import arguments
from rand_engine.validators.exceptions import RandEngineError


@contextmanager
def _zip_open(path: str):
  with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
    with archive.open(os.path.basename(path).removesuffix(".zip"), "w") as member:
      yield member


@contextmanager
def _zip_read(path: str):
  with zipfile.ZipFile(path) as archive:
    members = archive.namelist()
    if len(members) != 1:
      raise RandEngineError("zip output must contain exactly one data file", fix="keep one data file in the zip, or use mode('overwrite')")
    with archive.open(members[0]) as member:
      yield member


def creating(create: Callable, *args, **kwargs):
  """Return ``create(*args, **kwargs)``, a call that creates an output, its staging or a folder; its ``OSError`` raises ``RandEngineError``."""
  try:
    return create(*args, **kwargs)
  except OSError as error:
    raise RandEngineError(f"cannot create the output: {error}", fix="pass a path you can create and write") from error.with_traceback(None)  # its frames hold a file half opened


# what reading a damaged, foreign or unreadable file raises, codec by codec
_READ_ERRORS = (OSError, EOFError, RuntimeError, lzma.LZMAError, zipfile.BadZipFile, zlib.error, pa.ArrowException)


@contextmanager
def _reading(path: str):
  """Raise ``RandEngineError`` when the block fails to read ``path``, the file an append extends."""
  try:
    yield
  except _READ_ERRORS as error:
    raise RandEngineError(f"append cannot read the existing file '{path}': {error}", fix="repair the file, set the compression it was written with, or use mode('overwrite')") from error


ONE_FRAME_ADVICE = "max_memory=None judges the whole column in one frame"
# what a value that cannot become a file raises; ArrowInvalid is a ValueError, ArrowTypeError a TypeError; an OSError stays as it is
_CONVERSION_ERRORS = (ValueError, TypeError, OverflowError, NotImplementedError, RecursionError)


@contextmanager
def converting(column=None, target: str = "Arrow"):
  """Raise ``RandEngineError`` when the block cannot turn values into what ``target`` takes; its ``fix`` turns ``column`` into text, in words when no column is given."""
  try:
    yield
  except _CONVERSION_ERRORS as error:
    if column is None:
      subject, fix = "the frame", "turn the values into text that UTF-8 can encode, in a transformers() function"
    else:
      subject = f"column '{column}'"
      fix = f"turn the column into text in a transformer: df[{column!r}] = df[{column!r}].astype(object).map(lambda v: str(v).encode('utf-8', 'replace').decode())"
    raise RandEngineError(f"{subject} holds values {target} cannot write: {error}", fix=fix) from error


def _converted(frame: PDDataFrame, convert: Callable, target: str = "Arrow"):
  """Return ``convert(frame)``; a failure names the first column that fails alone."""
  try:
    return convert(frame)
  except _CONVERSION_ERRORS:
    for position, name in enumerate(frame.columns):
      with converting(name, target):
        convert(frame.iloc[:, [position]])
    with converting(None, target):
      raise


def chunk_check() -> Callable[[PDDataFrame], PDDataFrame]:
  """
  Return ``check(frame)``, which returns each successive frame of one output the memory budget cut.

  It raises ``RandEngineError`` where a column's dtype kinds over the frames (or an all-null frame beside integers) would write other values than one frame: any mix but text or bool beside integers and nulls.
  """
  seen = {}

  def check(frame: PDDataFrame) -> PDDataFrame:
    for name, column in frame.items():
      kinds = seen.setdefault(name, set())
      kind = "O" if column.dtype.kind == "U" else column.dtype.kind  # text, whatever dtype carries it
      kinds.add("null" if kind == "O" and column.isna().all() else kind)
      typed = kinds - {"null"}
      per_value = typed & {"O", "b"} and typed <= {"O", "b", "i", "u"}
      if not per_value and (len(typed) > 1 or "null" in kinds and typed & {"i", "u"}):
        raise RandEngineError(f"column '{name}' changes type between chunks; {ONE_FRAME_ADVICE}", fix=ONE_FRAME_ADVICE)
    return frame

  return check


def _budget_write(write: Callable) -> Callable:
  """Wrap a session's ``write`` for frames the budget cut: each passes ``chunk_check``; a later frame's refusal names the advice."""
  check, later = chunk_check(), False

  def checked(frame, catalog_def=None) -> None:
    nonlocal later
    check(frame)
    try:
      write(frame, catalog_def)
    except RandEngineError as error:
      if not later:
        raise
      raise RandEngineError(f"{error}; {ONE_FRAME_ADVICE}", fix=ONE_FRAME_ADVICE) from error
    later = True

  return checked


_OUTPUT_OPENERS = {
  None: lambda path: open(path, "wb"),
  "gzip": lambda path: gzip.open(path, "wb"),
  "bz2": lambda path: bz2.open(path, "wb"),
  "xz": lambda path: lzma.open(path, "wb"),
  "zip": _zip_open,
}
_INPUT_OPENERS = {
  None: lambda path: open(path, "rb"),
  "gzip": lambda path: gzip.open(path, "rb"),
  "bz2": lambda path: bz2.open(path, "rb"),
  "xz": lambda path: lzma.open(path, "rb"),
  "zip": _zip_read,
}


_TEXT_CODECS = tuple(filter(None, _OUTPUT_OPENERS))
_COMPRESSIONS = {"csv": _TEXT_CODECS, "json": _TEXT_CODECS, "parquet": ("snappy", "gzip", "zstd", "brotli", "lz4")}


# option -> (accepts(value, format), refusal, fix); the texts take {format}, {value} and {names}, the compressions of the format.
_OPTIONS = {
  "timeout": (lambda value, _: arguments.is_seconds(value, math.inf),
              "writer option 'timeout' must be a number of seconds, 0 or more, got {value!r}", "pass timeout as a number of seconds, 0 or more"),
  "numFiles": (lambda value, _: arguments.is_count(value),
               "writer option 'numFiles' must be a positive integer", "pass numFiles as an int of 1 or more"),
  "maxRowsPerBatch": (lambda value, _: value is None or arguments.is_count(value),
                      "writer option 'maxRowsPerBatch' must be a positive integer", "pass maxRowsPerBatch as an int of 1 or more, or None"),
  "force_ascii": (lambda value, _: isinstance(value, bool),
                  "json option 'force_ascii' accepts only True or False", "pass force_ascii=True or False"),
  "sep": (lambda value, _: isinstance(value, str) and len(value) == 1 and value.isascii() and value not in '\x00\r\n"',
          "csv option 'sep' is invalid: it must be one ASCII character, not a quote or a line break", "pass one character, such as ';'"),
  "index": (lambda value, _: value is False, "csv option 'index' accepts only False", "remove the index option or pass False"),
  "orient": (lambda value, _: isinstance(value, str) and value == "records",
             "json option 'orient' accepts only 'records'", "remove the orient option or pass 'records'"),
  # Parquet takes a codec name in any case.
  "compression": (lambda value, format: value is None or isinstance(value, str) and (value.lower() if format == "parquet" else value) in _COMPRESSIONS[format],
                  "{format} compression '{value}' is not documented; accepted: {names}", "pass one of {names}"),
  "table": (lambda value, _: arguments.is_text(value),
            "sqlite option 'table' must be a non-empty NUL-free string", "pass option('table', name)"),
}


def _documented(format: str, write_options: dict, accepted: tuple) -> None:
  """Raise ``RandEngineError`` for the first option of ``write_options`` that is not in ``accepted`` or holds a value ``_OPTIONS`` refuses."""
  for key in write_options:
    if key not in accepted:
      message = "sqlite accepts only the 'table' option" if format == "sqlite" else f"{format} option '{key}' is not documented; accepted: {', '.join(accepted)}"
      raise RandEngineError(message, fix=f"remove the option; {format} accepts {', '.join(accepted)}")
  for key, value in write_options.items():
    accepts, message, fix = _OPTIONS[key]
    if not accepts(value, format):
      texts = {"format": format, "value": value, "names": ", ".join(_COMPRESSIONS.get(format, ()))}
      raise RandEngineError(message.format(**texts), fix=fix.format(**texts))


def _from_pandas(df: PDDataFrame) -> pa.Table:
  for _name, column in df.items():
    if column.dtype == object:
      arrow_safe(column.to_numpy())  # an array is walked faster than a Series
  return pa.Table.from_pandas(df, preserve_index=False)


def _arrow_table(df: PDDataFrame) -> pa.Table:
  return _converted(df, _from_pandas)


def _typed_null_table(
  df: PDDataFrame,
  current_schema: pa.Schema | None,
  catalog_def: Callable[[], pa.Schema | None] | None,
) -> pa.Table:
  """Type each Arrow-null field by the session schema, else by the catalog; leave it null otherwise."""
  table = _arrow_table(df)
  for index, field in enumerate(table.schema):
    if not pa.types.is_null(field.type):
      continue
    target = None
    for schema in (current_schema, catalog_def() if catalog_def is not None else None):
      if schema is not None and schema.get_field_index(field.name) >= 0:
        target = schema.field(field.name).type
        break
    if target is not None and not pa.types.is_null(target):
      typed_field = pa.field(field.name, target, nullable=field.nullable, metadata=field.metadata)
      table = table.set_column(index, typed_field, table.column(index).cast(target))
  return table


def _tz_aware_as_text(df: PDDataFrame) -> PDDataFrame:
  # pyarrow formats tz-aware timestamps through an IANA database Windows lacks; pandas renders them itself.
  tz_columns = [c for c in df.columns if isinstance(df[c].dtype, DatetimeTZDtype)]
  return df.assign(**{c: df[c].astype("string") for c in tz_columns}) if tz_columns else df


def _native_as_text(df: PDDataFrame) -> PDDataFrame:
  """Text-file writers: each Arrow-typed column `native_text` renders becomes a string column; the frame is returned untouched when none does."""
  out = df
  for i, (_, column) in enumerate(df.items()):
    if isinstance(column.dtype, ArrowDtype) and (text := native_text(source := column.array.__arrow_array__())) is not source:
      if out is df: out = df.copy(deep=False)
      out.isetitem(i, ArrowExtensionArray(text))
  return out


def _logical_schema(schema: pa.Schema) -> pa.Schema:
  metadata = dict(schema.metadata or {})
  metadata.pop(b"pandas", None)
  return schema.with_metadata(metadata or None)


def _empty_table(schema: pa.Schema) -> pa.Table:
  return pa.Table.from_batches([], schema=schema)


def _existing_bytes(compression: str | None, path: str):
  """Yield the decompressed blocks of the file an append extends; an error of the consumer stays as it is."""
  with _reading(path), _INPUT_OPENERS[compression](path) as source:
    while chunk := source.read(1024 * 1024):
      yield chunk


def _require_same_schema(current: pa.Schema | None, table: pa.Table) -> pa.Schema:
  candidate = _logical_schema(table.schema)
  if current is not None and not current.equals(candidate, check_metadata=False):
    raise RandEngineError(f"schema drift: expected {current}, received {candidate}")
  return candidate


class _Session:
  """One output file: ``write`` frames, then ``close``; a ``with`` block that raises releases the file without finishing it."""

  def __init__(self, path: str, append_from, expected_schema):
    self._path = path
    self._append_from = append_from
    self._schema = _logical_schema(expected_schema) if expected_schema is not None else None
    self._closed = False

  @property
  def schema(self) -> pa.Schema | None:
    return self._schema

  def __enter__(self):
    return self

  def __exit__(self, exc_type, _exc, _tb):
    if exc_type is None:
      try:
        self.close()
      except BaseException:
        self._discard()  # a close that raises leaves no file open
        raise
    else:
      self._discard()

  def _discard(self):
    """Release after a failure, which stays the error the caller sees."""
    with suppress(Exception):
      self._release()


class _TextSession(_Session):
  """A session that writes bytes through the codec of its compression."""

  def __init__(self, path: str, compression: str | None, append_from, expected_schema):
    super().__init__(path, append_from, expected_schema)
    self._compression = compression
    self._file = None
    self._file_context = None
    self._has_content = False

  def _open(self):
    if self._file is not None:
      return
    self._file_context = creating(_OUTPUT_OPENERS[self._compression], self._path)
    self._file = creating(self._file_context.__enter__)
    if self._append_from is not None:
      last = b""
      for chunk in _existing_bytes(self._compression, self._append_from):
        self._file.write(chunk)
        last = chunk[-1:]
      self._has_content = bool(last)
      if self._has_content and last != b"\n":
        self._file.write(b"\n")

  def _release(self):
    if self._file is not None:
      self._file_context.__exit__(None, None, None)
      self._file = None
      self._file_context = None
    self._closed = True


class _CsvFile(_TextSession):
  ACCEPTED = ("index", "sep", "compression")

  def __init__(self, path: str, options: dict, *, append_from=None, expected_schema=None):
    _documented("csv", options, self.ACCEPTED)
    super().__init__(path, options.get("compression"), append_from, expected_schema)
    self._write_options = pa_csv.WriteOptions(delimiter=options.get("sep", ","))

  def write(
    self,
    frame: PDDataFrame,
    catalog_def: Callable[[], pa.Schema | None] | None = None,
  ) -> None:
    if self._closed:
      raise RandEngineError("csv file session is closed")
    table = _typed_null_table(
      _native_as_text(_tz_aware_as_text(frame)), self._schema, catalog_def
    )
    self._schema = _require_same_schema(self._schema, table)
    self._open()
    options = pa_csv.WriteOptions(
      delimiter=self._write_options.delimiter,
      include_header=not self._has_content,
    )
    with converting():
      pa_csv.write_csv(table, self._file, options)
    self._has_content = True

  def close(self) -> None:
    if self._closed:
      return
    if not self._has_content:
      if self._schema is None and self._append_from is None:
        self._closed = True
        raise RandEngineError("csv schema is indeterminate for an empty file")
      self._open()
      if not self._has_content:
        with converting():
          pa_csv.write_csv(_empty_table(self._schema), self._file, self._write_options)
        self._has_content = True
    self._release()


class _JsonFile(_TextSession):
  ACCEPTED = ("orient", "force_ascii", "compression")

  def __init__(self, path: str, options: dict, *, append_from=None, expected_schema=None):
    _documented("json", options, self.ACCEPTED)
    super().__init__(path, options.get("compression"), append_from, expected_schema)
    self._options = {k: v for k, v in options.items() if k not in ("orient", "compression")}

  def write(
    self,
    frame: PDDataFrame,
    catalog_def: Callable[[], pa.Schema | None] | None = None,
  ) -> None:
    if self._closed:
      raise RandEngineError("json file session is closed")
    frame = _native_as_text(frame)
    try:
      table = _typed_null_table(frame, self._schema, catalog_def)
    except RandEngineError:
      # Pandas can serialize heterogeneous object columns that Arrow cannot type; the schema stays None.
      if self._schema is not None:
        raise
      table = None
    if table is not None:
      self._schema = _require_same_schema(self._schema, table)
    self._open()
    payload = _converted(frame, lambda part: part.to_json(None, orient="records", lines=True, **self._options).encode("utf-8"), "JSON")
    self._file.write(payload)
    self._has_content = self._has_content or bool(payload)

  def close(self) -> None:
    if self._closed:
      return
    if not self._has_content:
      if self._schema is None and self._append_from is None:
        self._closed = True
        raise RandEngineError("json schema is indeterminate for an empty file")
      self._open()
    self._release()


class _ParquetFile(_Session):
  ACCEPTED = ("compression",)

  def __init__(self, path: str, options: dict, *, append_from=None, expected_schema=None):
    _documented("parquet", options, self.ACCEPTED)
    super().__init__(path, append_from, expected_schema)
    compression = options.get("compression", "snappy")
    self._compression = None if compression is None else compression.lower()  # pyarrow refuses a str subclass
    if self._compression is not None and not pa.Codec.is_available(self._compression):
      raise RandEngineError(f"parquet compression '{self._compression}' is not available", fix="pass a compression this PyArrow build has, such as 'snappy'")
    self._physical_schema = expected_schema
    self._source = self._writer = None

  def _open(self, table: pa.Table | None = None):
    if self._writer is not None:
      return
    source = None
    if self._append_from is not None:
      with _reading(self._append_from):
        # ours to close; "~" is a folder's name here, as for the writer and for exists()
        self._source = pa.OSFile(os.path.realpath(self._append_from))
        source = pq.ParquetFile(self._source)
    source_schema = _logical_schema(source.schema_arrow) if source is not None else None
    candidate = self._schema or source_schema
    if candidate is None:
      raise RandEngineError("parquet schema is indeterminate for an empty file")
    if source_schema is not None and not candidate.equals(source_schema, check_metadata=False):
      raise RandEngineError(f"schema drift: expected {source_schema}, received {candidate}")
    physical = source.schema_arrow if source is not None else self._physical_schema
    if physical is None and table is not None:
      physical = table.schema
    if physical is None:
      physical = candidate
    self._schema = candidate
    self._physical_schema = physical
    with converting():
      # the writer leaves a file open when it refuses the schema of a path, so memory is asked first
      pq.ParquetWriter(pa.BufferOutputStream(), physical, compression=self._compression).close()
      self._writer = creating(pq.ParquetWriter, self._path, physical, compression=self._compression)
    if source is not None:
      for row_group in range(source.metadata.num_row_groups):
        with _reading(self._append_from):
          group = source.read_row_group(row_group)
        self._writer.write_table(group)

  def _release(self):
    writer, source = self._writer, self._source
    self._writer = self._source = None
    self._closed = True
    errors = []
    # a writer whose footer fails keeps the file it opened from the path
    for handle in (writer, getattr(writer, "file_handle", None), source):
      try:
        if handle is not None:
          handle.close()
      except Exception as error:
        errors.append(error)
    if errors:
      raise errors[0]

  def write(
    self,
    frame: PDDataFrame,
    catalog_def: Callable[[], pa.Schema | None] | None = None,
  ) -> None:
    if self._closed:
      raise RandEngineError("parquet file session is closed")
    table = _typed_null_table(frame, self._schema, catalog_def)
    self._schema = _require_same_schema(self._schema, table)
    if self._physical_schema is None:
      self._physical_schema = table.schema
    self._open(table)
    table = table.replace_schema_metadata(self._physical_schema.metadata)
    with converting():
      self._writer.write_table(table)

  def close(self) -> None:
    if self._closed:
      return
    self._open()
    self._release()


_SESSIONS = {"csv": _CsvFile, "json": _JsonFile, "parquet": _ParquetFile}


def _session(format: str):
  if not isinstance(format, str) or format not in _SESSIONS:
    raise RandEngineError(f"unsupported write format '{format}'", fix="pass format 'csv', 'json', 'parquet' or, with write.save, 'sqlite'")
  return _SESSIONS[format]


class FileHandler:

  @staticmethod
  def open_session(format: str, path: str, options: dict, *, append_from=None, expected_schema=None, by_budget=True):
    """Open a ``format`` writer; ``by_budget``: successive writes are chunks of the memory budget."""
    session = _session(format)(path, dict(options), append_from=append_from, expected_schema=expected_schema)
    if by_budget:
      session.write = _budget_write(session.write)
    return session

  @staticmethod
  def to_file(format: str, dataframe: Callable, full_path: str, write_options: dict, writer_keys: tuple = ()) -> Callable:
    _documented(format, write_options, (*_session(format).ACCEPTED, *writer_keys))
    session = FileHandler.open_session(format, full_path, {key: value for key, value in write_options.items() if key not in writer_keys})
    def write():
      with session:
        session.write(dataframe())
    return write

  @staticmethod
  def handle_path(path: str, format: str, write_options: dict) -> tuple:
    file_format = format
    file_name = os.path.basename(path)
    base_path = os.path.dirname(path)
    comp_type = write_options.get("compression", None)
    comp_type = "gz" if comp_type == "gzip" else comp_type
    file_name_cleaned = file_name.replace(f".{file_format}", "").replace(f".{comp_type}", "")
    if comp_type and file_format != "parquet":
      ext = f"{file_format}.{comp_type}"
    else:
      ext = file_format
    return os.path.join(base_path, file_name_cleaned), ext
