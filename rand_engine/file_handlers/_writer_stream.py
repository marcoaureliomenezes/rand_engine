"""Stream file writer: ``start`` writes one microbatch file per pass until its timeout."""
import os
from pathlib import Path
import time
from typing import Generator, Self
import uuid
from rand_engine.file_handlers._memory import chunk_rows
from rand_engine.file_handlers.file_handler import FileHandler, creating
from rand_engine.file_handlers.writer import FileWriter
from rand_engine.validators import arguments
from rand_engine.validators.exceptions import RandEngineError


class FileStreamWriter(FileWriter):
  """
  Write a DataGenerator stream to a directory, one microbatch file per pass.

  Built by ``DataGenerator.writeStream``; chain ``format``, ``trigger`` and
  ``option("timeout", seconds)`` first, then call ``start(path)``.

  Examples
  --------
  >>> from rand_engine import DataGenerator
  >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
  >>> stream = DataGenerator(spec, seed=42).size(10).writeStream
  >>> stream.format("csv").trigger(interval=0.1).option("timeout", 0.3) is stream
  True
  """

  def __init__(self, size_def, microbatch_def, file_def=None, max_memory=None):
    super().__init__(size_def, microbatch_def, file_def, max_memory)
    self._freq = 1
  

  def trigger(self, interval: float) -> Self:
    """
    Set the pause between two microbatch writes of the next ``start``.

    Parameters
    ----------
    interval : float
        Seconds to sleep after each write, fractions allowed; default 1.

    Returns
    -------
    FileStreamWriter
        This writer, for chaining.

    Raises
    ------
    RandEngineError
        If ``interval`` is not a number of seconds from 0 the platform can sleep.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> stream = DataGenerator(spec, seed=42).size(10).writeStream
    >>> stream.trigger(interval=0.5) is stream
    True
    """
    self._freq = arguments.interval(interval)
    return self


  def __handle_filenames(self, path: str, ext: str) -> Generator:
    while True:
      yield os.path.join(path, f"part-{uuid.uuid4()}.{ext}")

  def __write_pass(self, path: str, size: int, offset: int, options: dict) -> None:
    """Write one microbatch of ``size`` rows from row ``offset`` as the file ``path``, removed when the pass raises."""
    catalog_def, batch, row_bytes = self._file_def()
    step = max(chunk_rows(size, row_bytes, self._write_format, self._max_memory), 1)
    try:
      with FileHandler.open_session(self._write_format, path, options) as session:
        for start in range(0, max(size, 1), step):
          session.write(batch(min(step, size - start), offset + start), catalog_def if size > step else None)
    except BaseException:
      Path(path).unlink(missing_ok=True)
      raise


  def start(self, path: str) -> None:
    """
    Write one microbatch file per pass under ``path`` until the ``timeout`` option elapses.

    Each pass writes ``size`` rows to ``path/part-<uuid>.<ext>`` and sleeps ``trigger``
    seconds. The ``timeout`` option (default 20 seconds) ends the loop after the pass that
    crosses it. Blocks for that duration. In ``overwrite`` mode, the regular files named ``part[_-]<uuid>.<ext>`` that ``path`` held before the call (the batch writer's parts included) are removed once the first pass has written its part, so a first pass that fails leaves them untouched.

    Parameters
    ----------
    path : str or os.PathLike
        Directory to write the part files into, created if missing.

    Raises
    ------
    RandEngineError
        If ``size`` is unset, or is not a non-negative integer (a callable's return value is judged).
        If ``path`` is not a non-empty text without NUL (or an ``os.PathLike`` of one), or the system refuses to create the folder or a part file.
        If the format is ``"sqlite"`` (batch only) or is not ``"csv"``, ``"json"`` or ``"parquet"``, an option is not documented for it (``numFiles`` and ``maxRowsPerBatch`` are batch options), or an option value is refused (``timeout``; csv ``index``, ``sep`` or ``compression``; json ``orient``, ``force_ascii`` or ``compression``; parquet ``compression``).
        If ``path`` exists and is a regular file, refused before anything is written.
        If a csv or parquet column mixes types.
        If a column's type varies between the chunks of a microbatch above the memory budget; ``max_memory=None`` judges the whole column.

    Examples
    --------
    >>> import os, tempfile
    >>> import pandas as pd
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> target = os.path.join(tempfile.mkdtemp(), "ages")
    >>> stream = DataGenerator(spec, seed=42).size(10).writeStream
    >>> stream.format("csv").trigger(interval=0.1).option("timeout", 0.3).start(target)
    >>> files = os.listdir(target)
    >>> bool(files) and all(len(pd.read_csv(os.path.join(target, name))) == 10 for name in files)
    True
    """
    path = arguments.path(path, self._write_format)
    if isinstance(self._write_format, str) and self._write_format == "sqlite":
      raise RandEngineError("sqlite is available only through write.save", fix="call write.save, or pick format 'csv', 'json' or 'parquet'")
    write_options = dict(self._write_options)
    # Refuses a format or option before the path is rewritten or anything is created.
    FileHandler.to_file(self._write_format, lambda: None, path, write_options, ("timeout",))
    path, ext = FileHandler.handle_path(path, self._write_format, write_options)
    size, offset = self._size_def(), 0
    timeout = write_options.pop("timeout", 20)
    file_gen = self.__handle_filenames(path, ext)
    self._refuse_wrong_shape(path, True)
    creating(os.makedirs, path, exist_ok=True)
    replaced = self._owned_parts(path, ext) if self._write_mode == "overwrite" else []
    start_time = time.monotonic()
    while True:
      self.__write_pass(next(file_gen), size, offset, write_options)
      while replaced:
        replaced.pop().unlink(missing_ok=True)
      time.sleep(self._freq)
      if time.monotonic() - start_time > timeout: break
      offset += size
      size = self._size_def()
