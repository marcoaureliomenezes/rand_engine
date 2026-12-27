"""Settings shared by the batch and stream file writers: format, mode and options."""
import os
import re
from pathlib import Path
from typing import Any, Self

from rand_engine.validators.exceptions import RandEngineError

class FileWriter:
  """
  Configure the file format, write mode and options of ``write`` and ``writeStream``.

  SQLite is an output-only batch format with a required ``table`` option; stream writers refuse it.

  Examples
  --------
  >>> import os, tempfile
  >>> import pandas as pd
  >>> from rand_engine import DataGenerator
  >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
  >>> path = os.path.join(tempfile.mkdtemp(), "class.csv")
  >>> DataGenerator(spec, seed=42).size(10).write.format("csv").save(path)
  >>> len(pd.read_csv(path))
  10
  """

  def __init__(self, size_def, microbatch_def, file_def=None, max_memory=None):
    self._size_def = size_def
    # file_def() -> (catalog schema def, batch factory, bytes-per-row sample), evaluated once per final file.
    self._file_def = file_def or (
      lambda: (lambda exact=False: None, lambda size, offset: microbatch_def(size, offset)(), None)
    )
    self._max_memory = max_memory
    self._write_format = "csv"
    self._write_mode = "overwrite"
    self._write_options = {}


  @staticmethod
  def _refuse_wrong_shape(destination, folder: bool) -> None:
    """Raise ``RandEngineError`` when ``destination`` exists and is a folder where a file is wanted or a file where a folder is wanted; touches nothing."""
    destination = Path(destination)
    if destination.exists() and destination.is_dir() != folder:
      raise RandEngineError(f"destination '{destination}' is {'a folder, not a file' if not folder else 'a file, not a folder'}")


  @staticmethod
  def _make_folder(folder) -> None:
    """Create ``folder`` and its missing parents; raise ``RandEngineError`` when the system refuses."""
    try:
      os.makedirs(folder, exist_ok=True)
    except OSError as error:
      raise RandEngineError(f"cannot create the folder '{folder}': {error.strerror}", fix="pass a path whose folders you can create") from error


  @staticmethod
  def _owned_parts(folder, extension: str) -> list:
    """Return the regular files of ``folder`` the writers own: ``part[_-]<uuid>.<extension>``; a link, a folder or any other name is not owned."""
    folder = Path(folder)
    if not folder.is_dir():
      return []
    pattern = re.compile(rf"part[_-][0-9a-f]{{8}}-[0-9a-f]{{4}}-[0-9a-f]{{4}}(-[0-9a-f]{{4}}-[0-9a-f]{{12}})?\.{re.escape(extension)}")
    return [p for p in folder.iterdir() if pattern.fullmatch(p.name) and not p.is_symlink() and p.is_file()]


  def mode(self, write_mode: str) -> Self:
    """
    Set the write mode of the next ``save`` or ``start``.

    Parameters
    ----------
    write_mode : str
        ``"overwrite"`` (default) replaces a single file, or removes the part files the writers own in a folder; ``"append"`` adds to it.
        Any other value is refused.

    Returns
    -------
    FileWriter
        This writer, for chaining.

    Raises
    ------
    RandEngineError
        If ``write_mode`` is not ``"overwrite"`` or ``"append"``.

    Examples
    --------
    >>> import os, tempfile
    >>> import pandas as pd
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> gen = DataGenerator(spec, seed=42).size(10)
    >>> path = os.path.join(tempfile.mkdtemp(), "mode.csv")
    >>> gen.write.format("csv").save(path)
    >>> gen.write.mode("append").format("csv").save(path)
    >>> len(pd.read_csv(path))
    20
    """
    if write_mode not in ("overwrite", "append"):
      raise RandEngineError(f"mode must be 'overwrite' or 'append', not {write_mode!r}", fix="pass 'overwrite' or 'append'")
    self._write_mode = write_mode
    return self


  def format(self, format: str) -> Self:
    """
    Set the output file format of the next ``save`` or ``start``.

    Parameters
    ----------
    format : str
        ``"csv"``, ``"parquet"``, ``"json"`` or batch-only ``"sqlite"``.

    Returns
    -------
    FileWriter
        This writer, for chaining.

    Examples
    --------
    >>> import os, tempfile
    >>> import pandas as pd
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> path = os.path.join(tempfile.mkdtemp(), "format.parquet")
    >>> DataGenerator(spec, seed=42).size(10).write.format("parquet").save(path)
    >>> len(pd.read_parquet(path))
    10
    """
    self._write_format = format
    return self
  

  def option(self, key: str, value: Any) -> Self:
    """
    Set one write option of the next ``save`` or ``start``.

    Parameters
    ----------
    key : str
        Option name: ``"compression"`` (file codec), ``"numFiles"`` (parts per ``save``),
        ``"maxRowsPerBatch"`` (rows per write batch) or ``"timeout"`` (seconds a
        ``start`` runs, default 20). SQLite accepts only ``"table"``.
    value : Any
        Option value, judged by ``save`` or ``start``.

    Returns
    -------
    FileWriter
        This writer, for chaining.

    Raises
    ------
    RandEngineError
        If ``key`` is not a text.

    Examples
    --------
    >>> import os, tempfile
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> path = os.path.join(tempfile.mkdtemp(), "parts")
    >>> DataGenerator(spec, seed=42).size(10).write.option("numFiles", 2).format("csv").save(path)
    >>> len(os.listdir(path))
    2
    """
    if not isinstance(key, str):
      raise RandEngineError(f"writer option name must be a text, got {key!r}", fix="pass the option name as a str")
    self._write_options[key] = value
    return self
  

  def options(self, **kwargs) -> Self:
    """
    Set several write options of the next ``save`` or ``start`` at once.

    Parameters
    ----------
    **kwargs : Any
        Option names and values, such as ``numFiles=2``; the keys are those of ``option``.

    Returns
    -------
    FileWriter
        This writer, for chaining.

    Examples
    --------
    >>> import os, tempfile
    >>> import pandas as pd
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> path = os.path.join(tempfile.mkdtemp(), "options")
    >>> gen = DataGenerator(spec, seed=42).size(10).write.options(numFiles=2, maxRowsPerBatch=3)
    >>> gen.format("csv").save(path)
    >>> sum(len(pd.read_csv(os.path.join(path, name))) for name in os.listdir(path))
    10
    """
    for key, value in kwargs.items():
      self._write_options[key] = value
    return self
