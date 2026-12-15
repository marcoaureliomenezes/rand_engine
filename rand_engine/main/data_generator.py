"""Generate pandas DataFrames, dict streams and files from one RandSpec and one seed."""
from functools import partial
import numbers
import time
import pandas as pd
import numpy as np
import pyarrow as pa
from typing import Callable, Generator, Hashable, List
from rand_engine.randspec_types import RandSpec
from rand_engine.main._rand_generator import RandGenerator
from rand_engine.file_handlers._writer_batch import FileBatchWriter
from rand_engine.file_handlers._writer_stream import FileStreamWriter
from rand_engine.utils.stream_handler import StreamHandler
from rand_engine.validators.catalog import METHOD_CATALOG
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.dataset import compile_table, table_seed
from rand_engine.validators.spec_validator import check, recorder, stream_key


def resolve_size(size) -> int:
  """
  Return the row count a size setting resolves to.

  Parameters
  ----------
  size : int, callable or None
      A non-negative integer, or a callable returning one; ``None`` means unset.

  Returns
  -------
  int
      The resolved size.

  Raises
  ------
  RandEngineError
      If ``size`` is unset, or is not a non-negative integer (a callable's return value is judged).
  """
  if size is None:
    raise RandEngineError("No size set: call .size(n) with an int or a callable returning one.")
  value = size() if callable(size) else size
  if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 0:
    raise RandEngineError(f"size must be a non-negative integer, got {value!r}")
  return value


class DataGenerator:
  """
  Generate pandas DataFrames, dict streams or files from a RandSpec.

  ``stream_dict`` converts normalized microbatches to pandas records. Text columns of ``get_df``
  are ``string[pyarrow]`` with ``pd.NA`` nulls; a transformer's output keeps the dtype it returns; ``stream_dict`` records hold Python ``None`` for nulls.

  Parameters
  ----------
  random_spec : dict or callable
      RandSpec mapping each column to ``{"method": ..., <parameters>}``, or a
      zero-argument callable returning one. Validated at construction.
  seed : int, optional
      Seed of this generator's own random state; the same spec, seed and size
      give the same output.

  Raises
  ------
  SpecValidationError
      If the evaluated spec is invalid.

  Examples
  --------
  >>> from rand_engine import DataGenerator
  >>> spec = {
  ...     "user_id": {"method": "digit_string", "length": 8},
  ...     "age": {"method": "integer", "min": 18, "max": 80},
  ... }
  >>> df = DataGenerator(spec, seed=42).size(100).get_df()
  >>> list(df.columns)
  ['user_id', 'age']
  >>> bool(df["age"].between(18, 80).all())
  True
  """
      
  def __init__(self, random_spec: Callable[[], RandSpec] | RandSpec | Callable[[], dict] | dict, seed: int = None):
    if not callable(random_spec):
      self.__refuse_invalid(random_spec)
    self._setup(random_spec, seed)


  def _setup(self, random_spec, seed):
    """Evaluate ``random_spec``, refuse what cannot generate, and seed this generator; the one point both construction paths pass."""
    self.lazy_random_spec = random_spec
    self.__refuse_ungeneratable(self.__evaluate_spec())
    seed_sequence = np.random.SeedSequence(seed)
    self._entropy = seed_sequence.entropy
    self._column_streams: dict[object, list[np.random.Generator]] = {}
    self._key_seed = int(seed_sequence.generate_state(1)[0])
    self._size = None
    self._from_dataset = False
    self._transformers: List[Callable] = []


  @classmethod
  def from_dataset(cls, dataset: dict, table: str, seed: int = None):
    """
    Build the generator of one table of a dataset document.

    Parameters
    ----------
    dataset : dict
        ``{"tables": {name: {"rows": int, "columns": {...}}}}``; an fk column names its
        parent as ``"table.column"`` in ``references``.
    table : str
        The table to generate; its rows are the dataset's, ``size`` is refused.
    seed : int, optional
        Dataset seed; each table draws from its own stream of it.

    Returns
    -------
    DataGenerator
        A generator whose ``get_df`` yields exactly the table's rows.

    Raises
    ------
    SpecValidationError
        If the document is invalid.
    RandEngineError
        If ``table`` is not in the document.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> dataset = {"tables": {
    ...     "users": {"rows": 3, "columns": {"id": {"method": "pk"}}},
    ...     "orders": {"rows": 5, "columns": {"user_id": {"method": "fk", "references": "users.id"}}},
    ... }}
    >>> df = DataGenerator.from_dataset(dataset, "orders", seed=42).get_df()
    >>> len(df)
    5
    >>> bool(df["user_id"].isin([0, 1, 2]).all())
    True
    """
    spec, rows = compile_table(dataset, table, "numpy")
    generator = cls.__new__(cls)
    generator._setup(spec, table_seed(seed, table))
    generator._size, generator._from_dataset = rows, True
    return generator


  def _streams(self, key: Hashable) -> list[np.random.Generator]:
    """Return the spec key's four generators (values, null mask, anomaly mask, anomaly pick), created once and kept across calls."""
    if key not in self._column_streams:
      children = np.random.SeedSequence([self._entropy, stream_key(key)]).spawn(4)
      self._column_streams[key] = [np.random.default_rng(child) for child in children]
    return self._column_streams[key]


  def __evaluate_spec(self):
    if callable(self.lazy_random_spec):
      evaluated_spec = self.lazy_random_spec()
      self.__refuse_invalid(evaluated_spec)
      return evaluated_spec
    return self.lazy_random_spec


  @staticmethod
  def __refuse_invalid(evaluated_spec: dict):
    if records := check(evaluated_spec, "numpy"):
      raise SpecValidationError(records)


  @staticmethod
  def __refuse_ungeneratable(evaluated_spec: dict):
    """Generate one row per column on a private generator, modifiers included unless the column has `apply`; raise SpecValidationError with one record per failing column, its fix naming the key of the stage that failed."""
    private = lambda _key: [np.random.default_rng(0) for _ in range(4)]
    records = []
    for column, config in evaluated_spec.items():
      generator = RandGenerator({column: config})
      fix = "change born_before so a parent exists at row 0"
      try:
        frame = generator.generate_first_level(1, private, key_seed=0)
        fix = "give anomaly_values values of the column's dtype"
        if not config.get("apply"):
          generator.apply_modifiers(frame, private)
      except Exception as error:
        recorder(records, column)(str(column), "cannot_generate", str(error.__cause__ or error).replace("\n", " "), fix)
    if records:
      raise SpecValidationError(records)


  def _file_seam(self) -> tuple[Callable[..., pa.Schema], Callable[[int, int], pd.DataFrame]]:
    """Evaluate the spec once; return its catalog schema and a batch factory over that mapping."""
    evaluated_spec = self.__evaluate_spec()
    rand_generator = RandGenerator(evaluated_spec)

    def batch(size: int, offset: int = 0) -> pd.DataFrame:
      frame = rand_generator.generate_first_level(size=size, streams=self._streams, key_seed=self._key_seed, offset=offset)
      frame = rand_generator.apply_embedded_transformers(frame)
      frame = rand_generator.apply_global_transformers(frame, self._transformers)
      if not isinstance(frame, pd.DataFrame) or len(frame.index) != size:
        actual = len(frame.index) if isinstance(frame, pd.DataFrame) else "non-DataFrame"
        raise RandEngineError(f"global transformers must preserve row count {size}; got {actual}")
      return rand_generator.apply_modifiers(frame, self._streams)

    return partial(self._catalog_schema, evaluated_spec), batch


  def wrapped_df_generator(
    self, size: int, offset: int = 0
  ) -> Callable[[], pd.DataFrame]:
    """
    Return a zero-argument callable that generates one batch of ``size`` rows.

    The callable runs generation, embedded transformers, global transformers and
    modifiers, in that order.

    Parameters
    ----------
    size : int
        Rows in the batch.
    offset : int, default 0
        Row index of the batch's first row, so streamed and multi-part rows
        continue one index.

    Returns
    -------
    callable
        ``() -> pandas.DataFrame``; each call generates a new batch.

    Raises
    ------
    RandEngineError
        When called, if a global transformer changes the row count.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> batch = DataGenerator(spec, seed=42).wrapped_df_generator(size=4)
    >>> batch().shape
    (4, 1)
    """
    return lambda: self._file_seam()[1](size, offset)
  

  def transformers(self, transformers: List[Callable]):
    """
    Set the functions that transform each generated batch, in order.

    Parameters
    ----------
    transformers : list of callable
        Functions ``DataFrame -> DataFrame``; each must keep the batch's row count.

    Returns
    -------
    DataGenerator
        This generator, for chaining.

    Raises
    ------
    RandEngineError
        When a batch is generated, if a transformer changes its row count.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> gen = DataGenerator(spec, seed=42).transformers([lambda df: df.assign(double=df["age"] * 2)]).size(10)
    >>> list(gen.get_df().columns)
    ['age', 'double']
    """
    self._transformers = transformers
    return self
  

  def size(self, size: int | Callable[[], int]):
    """
    Set the rows per batch and return this generator.

    Parameters
    ----------
    size : int or callable
        Rows per ``get_df`` call, total rows of a ``write``, or rows per stream
        microbatch. A callable returns an int and is called once per ``get_df``,
        ``write.save`` or ``stream_dict`` call, and once per pass of ``writeStream``.

    Returns
    -------
    DataGenerator
        This generator, for chaining.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> DataGenerator(spec, seed=42).size(lambda: 5).get_df().shape
    (5, 1)
    """
    if self._from_dataset:
      raise RandEngineError("size() is refused on a from_dataset generator: the dataset's rows decide the row count")
    self._size = size
    return self


  def _resolve_size(self) -> int:
    return resolve_size(self._size)


  def _catalog_schema(self, evaluated_spec: dict, exact: bool = False) -> pa.Schema:
    """Return the spec's declared columns as a schema; `exact` (an empty file) refuses when transformers can change it."""
    if exact and (self._transformers or any(config.get("apply") for config in evaluated_spec.values())):
      raise RandEngineError("empty output schema is indeterminate when transformers are configured")
    fields = []
    try:
      for spec_name, config in evaluated_spec.items():
        names = config.get("cols", [spec_name])
        types = METHOD_CATALOG[config["method"]].out(config)
        if len(names) != len(types):
          raise RandEngineError(
            f"method '{config['method']}' declares {len(types)} output types for {len(names)} columns"
          )
        fields.extend(pa.field(name, type_, nullable=True) for name, type_ in zip(names, types))
    except RandEngineError:
      raise
    except Exception as error:
      raise RandEngineError(f"empty output schema cannot be derived: {type(error).__name__}") from error
    return pa.schema(fields)


  def get_df(self):
    """
    Return one DataFrame of ``size`` rows generated from the spec.

    Returns
    -------
    pandas.DataFrame
        ``size`` rows with the spec's columns, plus any columns the transformers add.

    Raises
    ------
    RandEngineError
        If ``size`` is unset, or is not a non-negative integer (a callable's return value is judged).

    Examples
    --------
    >>> from rand_engine import DataGenerator, RandSpecs
    >>> df = DataGenerator(RandSpecs.customers(), seed=42).size(10).get_df()
    >>> len(df)
    10
    """
    lazy_dataframe = self.wrapped_df_generator(size=self._resolve_size())
    assert lazy_dataframe is not None, "You need to generate a DataFrame first."
    assert callable(lazy_dataframe), "wrapped_df_generator must return a callable"
    return lazy_dataframe()


  def stream_dict(self, min_throughput: int=1, max_throughput: int = 10) -> Generator:
    """
    Yield the rows of an endless stream as dicts, one microbatch of ``size`` rows at a time.

    Each record gains a ``timestamp_created`` key (epoch seconds, 3 decimals); text columns,
    dates included, are ``str`` and nulls are ``None``. After each record the generator sleeps
    ``1 / uniform(min_throughput, max_throughput)`` seconds.

    Parameters
    ----------
    min_throughput : int, default 1
        Lower bound of the uniform draw that sets the sleep after each record.
    max_throughput : int, default 10
        Upper bound of the uniform draw that sets the sleep after each record.

    Yields
    ------
    dict
        One row of the spec's columns plus ``timestamp_created``; nulls are ``None``.

    Raises
    ------
    RandEngineError
        On the first ``next()``, if ``size`` is unset, or is not a non-negative integer (a callable's return value is judged).

    Examples
    --------
    >>> from itertools import islice
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> stream = DataGenerator(spec, seed=42).size(5).stream_dict(min_throughput=500, max_throughput=1000)
    >>> sorted(next(stream))
    ['age', 'timestamp_created']
    """
    size, offset = self._resolve_size(), 0
    while True:
      df_data_microbatch = self.wrapped_df_generator(size, offset)()
      offset += size
      df_data_parsed = StreamHandler.convert_dt_to_str(df_data_microbatch)
      list_of_records = df_data_parsed.to_dict('records')
      for record in list_of_records:
        record["timestamp_created"] = round(time.time(), 3)
        yield record
        StreamHandler.sleep_to_contro_throughput(min_throughput, max_throughput)
  

  @property
  def write(self):
    """
    Return the batch file writer of this generator.

    Chain ``format``, ``mode``, ``option`` or ``options``, then call ``save(path)``:
    it generates ``size`` rows and writes them to ``path`` (one file, or ``numFiles``
    parts). Nothing is written until ``save`` runs.

    Returns
    -------
    FileBatchWriter
        Writer whose ``save(path)`` writes files at the relative or absolute ``path``.

    Examples
    --------
    >>> import os, tempfile
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> out = tempfile.mkdtemp()
    >>> DataGenerator(spec, seed=42).size(10).write.format("csv").save(os.path.join(out, "ages.csv"))
    >>> os.path.isfile(os.path.join(out, "ages.csv"))
    True
    """
    return FileBatchWriter(self._resolve_size, self.wrapped_df_generator, self._file_seam)


  @property
  def writeStream(self):
    """
    Return the stream file writer of this generator.

    Chain ``format``, ``trigger(frequency)`` and ``option("timeout", seconds)`` (default
    20), then call ``start(path)``: each pass writes one microbatch of ``size`` rows to
    ``path/part-<uuid>.<ext>``, sleeps ``frequency`` seconds, and repeats until
    ``timeout`` seconds have passed. ``start`` blocks for that duration.

    Returns
    -------
    FileStreamWriter
        Writer whose ``start(path)`` writes files under ``path`` and returns ``None``.

    Examples
    --------
    >>> import os, tempfile
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> out = tempfile.mkdtemp()
    >>> target = os.path.join(out, "ages")
    >>> stream = DataGenerator(spec, seed=42).size(10).writeStream
    >>> stream.format("json").trigger(frequency=0.1).option("timeout", 0.3).start(target)
    >>> bool(os.listdir(target))
    True
    """
    return FileStreamWriter(self._resolve_size, self.wrapped_df_generator)
