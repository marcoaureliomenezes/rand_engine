"""Batch file writer: one ``save`` generates the rows and writes one file or several parts."""
from contextlib import closing
import datetime as dt
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from typing import Iterator
import uuid

import numpy as np
import pandas as pd
import pyarrow as pa

from rand_engine.file_handlers._memory import chunk_rows
from rand_engine.file_handlers.file_handler import ONE_FRAME_ADVICE, FileHandler, _documented, _native_as_text, chunk_check, converting, creating
from rand_engine.file_handlers.writer import FileWriter
from rand_engine.validators import arguments
from rand_engine.validators.exceptions import RandEngineError


class FileBatchWriter(FileWriter):
  """
  Write the rows of a DataGenerator to files or one SQLite table, once per ``save``.

  Built by ``DataGenerator.write``; chain ``format``, ``mode`` and ``option`` first. SQLite
  accepts only a table name, quotes identifiers, binds values, and supports overwrite or append.

  Examples
  --------
  >>> import os, tempfile
  >>> import pandas as pd
  >>> from rand_engine import DataGenerator
  >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
  >>> path = os.path.join(tempfile.mkdtemp(), "batch_ages.csv")
  >>> DataGenerator(spec, seed=42).size(10).write.format("csv").save(path)
  >>> len(pd.read_csv(path))
  10
  """

  @staticmethod
  def _file_sizes(total: int, count: int) -> Iterator[int]:
    rows, extra = divmod(total, count)
    return (rows + (index < extra) for index in range(count))


  @staticmethod
  def _batches(size: int, limit: int | None) -> Iterator[int]:
    if size == 0:
      return
    if limit is None:
      yield size
      return
    remaining = size
    while remaining:
      batch_size = min(limit, remaining)
      yield batch_size
      remaining -= batch_size


  def _commit_parts(self, staging: Path, destination: Path, extension: str, append: bool) -> None:
    owned = [] if append else self._owned_parts(destination, extension)
    creating(os.makedirs, destination, exist_ok=True)
    moved = []
    try:
      for part in staging.iterdir():
        target = destination / part.name
        # The first move creates the output: nothing has moved when the system refuses it.
        if moved:
          os.replace(part, target)
        else:
          creating(os.replace, part, target)
        moved.append(target)
    except Exception:
      for path in moved:
        path.unlink(missing_ok=True)
      raise
    for path in owned:
      path.unlink()


  @staticmethod
  def _sqlite_identifier(value: str) -> str:
    return f'"{value.replace(chr(34), chr(34) * 2)}"'


  @staticmethod
  def _sqlite_value(value: object) -> tuple[object, str]:
    if value is None or value is pd.NA or value is pd.NaT:
      return None, "TEXT"
    if isinstance(value, (float, np.floating)) and np.isnan(value):
      return None, "REAL"
    if isinstance(value, (bool, np.bool_)):
      return int(value), "INTEGER"
    if isinstance(value, (int, np.integer)):
      converted = int(value)
      if not -(2 ** 63) <= converted < 2 ** 63:
        raise OverflowError("integers must fit in signed 64 bits")
      return converted, "INTEGER"
    if isinstance(value, (float, np.floating)):
      return float(value), "REAL"
    if isinstance(value, str):
      return value, "TEXT"
    if isinstance(value, bytes):
      return value, "BLOB"
    if isinstance(value, dt.datetime):
      return value.isoformat(), "TEXT"
    if isinstance(value, dt.date):
      return value.isoformat(), "TEXT"
    raise TypeError(f"no type for a value of '{type(value).__name__}'")


  @classmethod
  def _sqlite_frame(cls, frame) -> tuple[list[str], list[str | None], list[tuple[object, ...]]]:
    columns = list(frame.columns)
    if (
      any(not isinstance(column, str) or "\x00" in column for column in columns)
      or len(set(columns)) != len(columns)
    ):
      raise RandEngineError("sqlite column labels must be unique, NUL-free strings", fix="rename the column in a transformer")
    types = [set() for _ in columns]
    rows = []
    for row in frame.itertuples(index=False, name=None):
      converted = []
      for index, value in enumerate(row):
        with converting(columns[index], "SQLite"):
          sqlite_value, sqlite_type = cls._sqlite_value(value)
        if sqlite_value is not None:
          types[index].add(sqlite_type)
        converted.append(sqlite_value)
      rows.append(tuple(converted))
    # A declared SQLite affinity coerces values on insert.  Leave heterogeneous
    # and all-null columns untyped so their bound values keep their storage class.
    return columns, [None if not values else next(iter(values)) if len(values) == 1 else "" for values in types], rows


  @classmethod
  def _sqlite_create(cls, database, table: str, columns: list[str], types: list[str | None]) -> None:
    definitions = ", ".join(
      f"{cls._sqlite_identifier(column)}{f' {sqlite_type}' if sqlite_type else ''}"
      for column, sqlite_type in zip(columns, types)
    )
    database.execute(f"CREATE TABLE {cls._sqlite_identifier(table)} ({definitions})")


  @classmethod
  def _sqlite_existing_schema(cls, database, table: str) -> list[tuple[str, str]]:
    return [
      (row[1], row[2].upper())
      for row in database.execute(f"PRAGMA table_info({cls._sqlite_identifier(table)})")
    ]


  @classmethod
  def _sqlite_insert(cls, database, table: str, columns: list[str], rows: list[tuple[object, ...]]) -> None:
    quoted_columns = ", ".join(cls._sqlite_identifier(column) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    with converting(target="SQLite"):
      database.executemany(
        f"INSERT INTO {cls._sqlite_identifier(table)} ({quoted_columns}) VALUES ({placeholders})",
        rows,
      )


  @staticmethod
  def _sqlite_schema_matches(existing: list[tuple[str, str]], columns: list[str], types: list[str | None]) -> bool:
    if [column for column, _type in existing] != columns:
      return False
    for (_column, existing_type), expected_type in zip(existing, types):
      if expected_type is None:
        continue
      if expected_type == "":
        if existing_type:
          return False
        continue
      if existing_type and existing_type != expected_type:
        return False
      if not existing_type:
        continue
    return True


  @classmethod
  def _sqlite_fill(cls, database, table: str, first: tuple, rest: Iterator[tuple], created: bool) -> None:
    """
    Insert the ``first`` frame, then each of ``rest`` once it matches the table's schema.

    A table ``created`` from ``first`` also refuses a later type in a column ``first`` holds only nulls in.
    """
    cls._sqlite_insert(database, table, first[0], first[2])
    undeclared = [index for index, kind in enumerate(first[1]) if created and kind is None]
    for columns, types, rows in rest:
      if any(types[index] for index in undeclared) or not cls._sqlite_schema_matches(cls._sqlite_existing_schema(database, table), columns, types):
        raise RandEngineError(f"sqlite batches differ in schema; {ONE_FRAME_ADVICE}", fix=ONE_FRAME_ADVICE)
      cls._sqlite_insert(database, table, columns, rows)


  def _save_sqlite(self, path: str) -> None:
    # A missing table is judged as the value None.
    options = {"table": None, **self._write_options}
    _documented("sqlite", options, ("table",))
    table = options["table"]

    total = self._size_def()
    _catalog_def, batch, row_bytes = self._file_def()
    step = chunk_rows(total, row_bytes, "sqlite", self._max_memory)

    def frames():
      check, offset = chunk_check(), 0
      for size in list(self._batches(total, step)) or [0]:
        yield self._sqlite_frame(_native_as_text(check(batch(size, offset))))
        offset += size

    chunks = frames()
    first = next(chunks)
    columns, types, _rows = first
    destination = Path(path)
    creating(os.makedirs, destination.parent, exist_ok=True)

    if self._write_mode == "append":
      destination_existed = creating(destination.exists)
      try:
        with closing(sqlite3.connect(str(destination))) as database:
          database.execute("BEGIN")
          existing = self._sqlite_existing_schema(database, table)
          if existing:
            if not self._sqlite_schema_matches(existing, columns, types):
              raise RandEngineError("sqlite append schema does not match the existing table")
          else:
            self._sqlite_create(database, table, columns, types)
          self._sqlite_fill(database, table, first, chunks, not existing)
          database.commit()
      except BaseException:
        if not destination_existed and destination.is_file():
          destination.resolve().unlink()
        raise
      if not destination_existed and not destination.exists():
        raise RandEngineError("sqlite append did not create its destination")
      return

    descriptor, staging_name = creating(
      tempfile.mkstemp, prefix=f".{destination.name}.", suffix=".staging", dir=destination.parent
    )
    os.close(descriptor)
    staging = Path(staging_name)
    try:
      if destination.exists():
        source = sqlite3.connect(str(destination))
        try:
          target = sqlite3.connect(str(staging))
          try:
            source.backup(target)
          finally:
            target.close()
        finally:
          source.close()
      database = sqlite3.connect(str(staging))
      try:
        database.execute("BEGIN")
        database.execute(f"DROP TABLE IF EXISTS {self._sqlite_identifier(table)}")
        self._sqlite_create(database, table, columns, types)
        self._sqlite_fill(database, table, first, chunks, True)
        database.commit()
      finally:
        database.close()
      os.replace(staging, destination)
    finally:
      staging.unlink(missing_ok=True)


  def _open_session(
    self,
    path: Path,
    options: dict,
    *,
    append_from: Path | None = None,
    expected_schema: pa.Schema | None = None,
    by_budget: bool = True,
  ):
    return FileHandler.open_session(
      self._write_format,
      str(path),
      options,
      append_from=str(append_from) if append_from is not None else None,
      expected_schema=expected_schema,
      by_budget=by_budget,
    )


  def _stage_files(
    self,
    staging: Path,
    total: int,
    num_files: int,
    extension: str,
    options: dict,
    batch_limit: int | None,
    append_from: Path | None,
  ) -> None:
    single = num_files == 1
    offset, stable_schema = 0, None
    for file_size in self._file_sizes(total, num_files):
      file_path = staging / f"output.{extension}" if single else staging / f"part_{str(uuid.uuid4())[:18]}.{extension}"
      # One spec evaluation per final file; a row-less file reuses the previous file's schema.
      catalog_def, batch, row_bytes = self._file_def() if file_size or stable_schema is None else (None, None, None)
      limit = batch_limit
      if limit is None and (step := chunk_rows(file_size, row_bytes, self._write_format, self._max_memory)) < file_size:
        limit = step
      if not file_size:
        expected_schema = stable_schema or catalog_def(True)
      else:
        expected_schema = stable_schema if batch_limit else None
      with self._open_session(
        file_path,
        options,
        append_from=append_from,
        expected_schema=expected_schema,
        by_budget=not batch_limit,
      ) as session:
        for batch_size in self._batches(file_size, limit):
          session.write(batch(batch_size, offset), catalog_def)
          offset += batch_size
          if batch_limit is not None and session.schema is None:
            raise RandEngineError("schema is indeterminate when row batching is enabled")
      if session.schema is not None:
        stable_schema = session.schema.remove_metadata()


  def save(self, path: str) -> None:
    """
    Generate ``size`` rows and write them to ``path``.

    Writes one file at ``path`` by default; with the ``numFiles`` option, a directory of
    that many part files. ``mode("append")`` adds the rows to what is already there.

    A file (or SQLite table) of more than 100000 rows that does not fit the generator's
    ``max_memory`` is generated and written in chunks, in order; ``maxRowsPerBatch``, when
    set, decides the batch of a file instead. A transformer then receives one chunk at a time.

    A ``numFiles`` overwrite writes the new parts into the folder, then removes the regular files it
    owned before (``part[_-]<uuid>.<ext>``, the one name pattern of both writers); a foreign file, a
    subfolder, a link, a name with a prefix or suffix and a part of another extension stay. A symlinked
    folder is written into while its target is on the filesystem of the staging folder beside the link;
    on another one the first move raises ``RandEngineError`` and the target keeps what it held. A part that
    fails to move in removes the parts already moved and raises, leaving an existing folder as it was
    and a folder that did not exist as an empty one. A process killed
    after the move, or a failure while the earlier parts are removed, leaves old parts beside the new
    ones. A single-file overwrite is atomic.

    Parameters
    ----------
    path : str or os.PathLike
        Relative or absolute path; a single file gets the format's extension.

    Raises
    ------
    RandEngineError
        If ``size`` is unset, or is not a non-negative integer (a callable's return value is judged), or ``numFiles`` or ``maxRowsPerBatch`` is not a positive integer.
        If ``path`` is not a non-empty text without NUL (or an ``os.PathLike`` of one), names no file for a single-file save, or the system refuses to create the output, its staging or a folder of it.
        If the format is not ``"csv"``, ``"json"``, ``"parquet"`` or ``"sqlite"``, an option is not documented for it, or an option value is refused (csv ``index``, ``sep`` or ``compression``; json ``orient``, ``force_ascii`` or ``compression``; parquet ``compression``).
        For SQLite: a ``table`` option that is missing or not a non-empty NUL-free string, any other option, an append whose schema differs from the table, or a write that fails.
        For SQLite: a column label that is not a unique NUL-free string, an integer outside signed 64 bits, a value of a type SQLite cannot store, or an append that does not create its database file (for example ``:memory:``).
        If ``mode`` is not ``"overwrite"`` or ``"append"``.
        If the destination has the wrong shape, checked before anything is written: ``numFiles`` onto a regular file, or a single-file save onto a folder.
        If a csv or parquet column mixes types; or, appending, a parquet schema differs from the file's, or a zip output does not hold exactly one file.
        If, with ``maxRowsPerBatch``, two batches of one output differ in schema (within a file or across its ``numFiles`` parts), or a json batch's column mixes types (its schema is indeterminate).
        If a chunk that ``max_memory`` cut would change a value, or a later one is refused for its schema or type; the message ends with ``max_memory=None judges the whole column in one frame``.

    Examples
    --------
    >>> import os, tempfile
    >>> import pandas as pd
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> path = os.path.join(tempfile.mkdtemp(), "save_parts")
    >>> DataGenerator(spec, seed=42).size(10).write.option("numFiles", 2).format("csv").save(path)
    >>> len(os.listdir(path))
    2
    >>> sum(len(pd.read_csv(os.path.join(path, name))) for name in os.listdir(path))
    10
    """
    path = arguments.path(path, self._write_format)
    if isinstance(self._write_format, str) and self._write_format == "sqlite":
      try:
        self._save_sqlite(arguments.file_path(path))
      except sqlite3.Error as error:
        raise RandEngineError(f"sqlite write failed: {error}", fix="pass a table name SQLite does not reserve and a path you can write that holds a SQLite database or nothing") from error
      return

    write_options = dict(self._write_options)
    batch_limit = write_options.pop("maxRowsPerBatch", None)
    # Refuses a format or option before anything is generated or created.
    _documented(self._write_format, {"maxRowsPerBatch": batch_limit}, ("maxRowsPerBatch",))
    FileHandler.to_file(self._write_format, lambda: None, path, write_options, ("numFiles",))
    num_files = write_options.pop("numFiles", 1)
    if num_files == 1:
      arguments.file_path(path)
    total = self._size_def()

    stem, extension = FileHandler.handle_path(path, self._write_format, write_options)
    destination = Path(stem if num_files > 1 else f"{stem}.{extension}")
    parent = destination.parent
    self._refuse_wrong_shape(destination, num_files > 1)
    creating(os.makedirs, parent, exist_ok=True)
    # resolved as the system reads it, and never led by "~", which PyArrow reads as the home folder
    staging = Path(creating(tempfile.mkdtemp, prefix=f".{destination.name}.", suffix=".staging", dir=os.path.realpath(parent)))
    try:
      append = self._write_mode == "append"
      append_from = destination if num_files == 1 and append and destination.exists() else None
      self._stage_files(
        staging,
        total,
        num_files,
        extension,
        write_options,
        batch_limit,
        append_from,
      )

      if num_files == 1:
        os.replace(staging / f"output.{extension}", destination)
      else:
        self._commit_parts(staging, destination, extension, append)
    finally:
      shutil.rmtree(staging)
