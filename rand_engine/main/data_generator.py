"""Generate pandas DataFrames, dict streams and files from one RandSpec and one seed."""
from functools import cache, partial
import math
import time
import pandas as pd
import numpy as np
import pyarrow as pa
from typing import Callable, Generator, Hashable, List, Self
from rand_engine.randspec_types import RandSpec
from rand_engine.main._rand_generator import RandGenerator
from rand_engine.file_handlers._memory import FACTORS, SAMPLE_ROWS, chunk_rows, estimate_bytes, parse_max_memory
from rand_engine.file_handlers._writer_batch import FileBatchWriter
from rand_engine.file_handlers.file_handler import _native_as_text, chunk_check
from rand_engine.file_handlers._writer_stream import FileStreamWriter
from rand_engine.utils.stream_handler import StreamHandler
from rand_engine.validators import arguments
from rand_engine.validators.catalog import METHOD_CATALOG
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.dataset import compile_table, table_seed
from rand_engine.validators.spec_validator import check, recorder, stream_key

# The rows of a stream microbatch from which casting its text columns costs less than it saves in ``to_dict``.
TEXT_CAST_ROWS = 300
ARROW_TEXT = (pd.ArrowDtype(pa.string()), pd.ArrowDtype(pa.large_string()))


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
  max_memory : int, str or None, default "1GB"
      Estimated peak of process memory: a positive number of bytes, a text such as
      ``"512MB"`` or ``"2GB"`` (decimal units), or ``None`` for no budget. Above 100000
      rows, ``write``, ``writeStream`` and ``stream_dict`` generate what does not fit in
      chunks, and ``get_df`` refuses it. It is an estimate, not a limit. Above the budget each
      chunk is typed by its own values; a column whose type shows only in rare values can be
      refused, and ``max_memory=None`` judges it whole. Above 100000 rows in a ``get_df``
      call, file part or stream microbatch, estimating calls the spec's ``apply`` functions
      on 100 extra rows for each, which a stateful ``apply`` sees; ``None`` skips the
      estimate. A budget near or under about 150 MB generates in small chunks, which is
      slow, and may be exceeded.

  Raises
  ------
  SpecValidationError
      If the evaluated spec is invalid.
  RandEngineError
      If ``seed`` is not ``None`` or a non-negative integer, or ``max_memory`` is not one of the forms above.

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
      
  def __init__(self, random_spec: Callable[[], RandSpec] | RandSpec | Callable[[], dict] | dict, seed: int | None = None, max_memory: int | str | None = "1GB"):
    if not callable(random_spec):
      self.__refuse_invalid(random_spec)
    self._setup(random_spec, arguments.seed(seed), max_memory)


  def _setup(self, random_spec, seed, max_memory):
    """Evaluate ``random_spec``, refuse what cannot generate, and seed this generator; the one point both construction paths pass."""
    self._lazy_random_spec = random_spec
    self._max_memory = parse_max_memory(max_memory)
    self.__refuse_ungeneratable(self.__evaluate_spec())
    seed_sequence = np.random.SeedSequence(seed)
    self._entropy = seed_sequence.entropy
    self._column_streams: dict[object, list[np.random.Generator]] = {}
    self._key_seed = int(seed_sequence.generate_state(1)[0])
    self._size = None
    self._from_dataset = False
    self._transformers: List[Callable] = []


  @classmethod
  def from_dataset(cls, dataset: dict, table: str, seed: int | None = None, max_memory: int | str | None = "1GB") -> Self:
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
    max_memory : int, str or None, default "1GB"
        The memory budget of the generator, as on the constructor. Above 100000 rows in a
        ``get_df`` call, file part or stream microbatch, estimating calls the columns'
        ``apply`` functions on 100 extra rows for each, which a stateful ``apply`` sees;
        ``None`` skips the estimate. A budget near or under about 150 MB generates in
        small chunks, which is slow, and may be exceeded.

    Returns
    -------
    DataGenerator
        A generator whose ``get_df`` yields exactly the table's rows.

    Raises
    ------
    SpecValidationError
        If the document is invalid.
    RandEngineError
        If ``table`` is not in the document, ``seed`` is not ``None`` or a non-negative integer, or ``max_memory`` is not a documented form.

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
    generator._setup(spec, table_seed(seed, table), max_memory)
    generator._size, generator._from_dataset = rows, True
    return generator


  def _streams(self, key: Hashable) -> list[np.random.Generator]:
    """Return the spec key's four generators (values, null mask, anomaly mask, anomaly pick), created once and kept across calls."""
    if key not in self._column_streams:
      children = np.random.SeedSequence([self._entropy, stream_key(key)]).spawn(4)
      self._column_streams[key] = [np.random.default_rng(child) for child in children]
    return self._column_streams[key]


  def __evaluate_spec(self):
    if callable(self._lazy_random_spec):
      evaluated_spec = self._lazy_random_spec()
      self.__refuse_invalid(evaluated_spec)
      return evaluated_spec
    return self._lazy_random_spec


  @staticmethod
  def __refuse_invalid(evaluated_spec: dict):
    if records := check(evaluated_spec, "numpy"):
      raise SpecValidationError(records)


  @staticmethod
  def __refuse_ungeneratable(evaluated_spec: dict):
    """Generate one row per column on a private generator, modifiers included unless the column has `apply`; raise SpecValidationError with one record per failing column, its fix the one its cause carries, else none."""
    private = lambda _key: [np.random.default_rng(0) for _ in range(4)]
    records = []
    for column, config in evaluated_spec.items():
      generator = RandGenerator({column: config})
      try:
        frame = generator.generate_first_level(1, private, key_seed=0)
        if not config.get("apply"):
          generator.apply_modifiers(frame, private)
      except Exception as error:
        recorder(records, column)(str(column), "cannot_generate", str(cause := error.__cause__ or error).replace("\n", " "), getattr(cause, "fix", None))
    if records:
      raise SpecValidationError(records)


  @staticmethod
  def _refuse_repeated(names) -> None:
    """Raise ``RandEngineError`` for the first name that ``names`` holds twice."""
    names = pd.Index(list(names), dtype=object)
    if names.has_duplicates:
      raise RandEngineError(f"two columns are named '{names[names.duplicated()][0]}'; a file or a record holds each name once", fix="rename or drop one of them")


  def _file_seam(self) -> tuple[Callable[..., pa.Schema], Callable[[int, int], pd.DataFrame], Callable[[], float]]:
    """Evaluate the spec once; return its catalog schema, a batch factory and a bytes-per-row sample over that mapping."""
    evaluated_spec = self.__evaluate_spec()
    rand_generator = RandGenerator(evaluated_spec)

    def batch(size: int, offset: int = 0, shown: Callable | None = str) -> pd.DataFrame:
      frame = rand_generator.generate_first_level(size=size, streams=self._streams, key_seed=self._key_seed, offset=offset)
      frame = rand_generator.apply_embedded_transformers(frame)
      frame = rand_generator.apply_global_transformers(frame, self._transformers)
      if not isinstance(frame, pd.DataFrame) or len(frame.index) != size:
        actual = len(frame.index) if isinstance(frame, pd.DataFrame) else "non-DataFrame"
        raise RandEngineError(f"global transformers must preserve row count {size}; got {actual}", fix="return a DataFrame of the rows the transformer receives")
      if shown:
        self._refuse_repeated(map(shown, frame.columns))
      return rand_generator.apply_modifiers(frame, self._streams)

    def row_bytes() -> float:
      private = lambda _key: [np.random.default_rng(0) for _ in range(4)]
      frame = rand_generator.generate_first_level(size=SAMPLE_ROWS, streams=private, key_seed=self._key_seed)
      frame = rand_generator.apply_modifiers(rand_generator.apply_embedded_transformers(frame), private)
      return float(frame.memory_usage(deep=True, index=False).sum()) / SAMPLE_ROWS

    return partial(self._catalog_schema, evaluated_spec), batch, row_bytes


  def _batch_def(self, size: int, offset: int = 0) -> Callable[[], pd.DataFrame]:
    """Return a zero-argument callable that generates the ``size`` rows from row ``offset``."""
    return lambda: self._file_seam()[1](size, offset)


  def transformers(self, transformers: List[Callable]) -> Self:
    """
    Set the functions that transform each generated batch, in order.

    Parameters
    ----------
    transformers : list or tuple of callable
        Functions ``DataFrame -> DataFrame``; each must keep the batch's row count.

    Returns
    -------
    DataGenerator
        This generator, for chaining.

    Raises
    ------
    RandEngineError
        If ``transformers`` is not a list or tuple of functions; when a batch is generated, if one changes its row count.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> gen = DataGenerator(spec, seed=42).transformers([lambda df: df.assign(double=df["age"] * 2)]).size(10)
    >>> list(gen.get_df().columns)
    ['age', 'double']
    """
    self._transformers = arguments.transformers(transformers)
    return self
  

  def size(self, size: int | Callable[[], int]) -> Self:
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
      raise RandEngineError("size() is refused on a from_dataset generator: the dataset's rows decide the row count", fix="remove the size() call, or change the table's rows in the dataset")
    self._size = size
    return self


  def _resolve_size(self) -> int:
    return arguments.size(self._size)


  def _catalog_schema(self, evaluated_spec: dict, exact: bool = False) -> pa.Schema:
    """Return the spec's declared columns as a schema; `exact` (an empty file) refuses when transformers can change it."""
    if exact and (self._transformers or any(config.get("apply") for config in evaluated_spec.values())):
      raise RandEngineError("empty output schema is indeterminate when transformers are configured", fix="set size to 1 or more, or remove apply and transformers()")
    if exact:  # no frame reaches the writer
      self._refuse_repeated(str(name) for key, config in evaluated_spec.items() for name in config.get("cols", [key]))
    fields = []
    try:
      for spec_name, config in evaluated_spec.items():
        names = config.get("cols", [spec_name])
        types = METHOD_CATALOG[config["method"]].out(config)
        if len(names) != len(types):
          raise RandEngineError(
            f"method '{config['method']}' declares {len(types)} output types for {len(names)} columns"
          )
        fields.extend(pa.field(str(name), type_, nullable=True) for name, type_ in zip(names, types))  # as a file of rows names it
    except RandEngineError:
      raise
    except Exception as error:
      fix = f"give column {spec_name!r} values that are numbers or UTF-8 text"
      raise RandEngineError(f"empty output schema cannot be derived: {type(error).__name__}", fix=fix) from error
    return pa.schema(fields)


  def get_df(self) -> pd.DataFrame:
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
        Above 100000 rows, if the estimated peak exceeds ``max_memory``.

    Examples
    --------
    >>> from rand_engine import DataGenerator, RandSpecs
    >>> df = DataGenerator(RandSpecs.customers(), seed=42).size(10).get_df()
    >>> len(df)
    10
    """
    size = self._resolve_size()
    _, batch, row_bytes = self._file_seam()
    row_bytes, budget = cache(row_bytes), self._max_memory
    if chunk_rows(size, row_bytes, "get_df", budget) < size:
      need = estimate_bytes(size, row_bytes(), "get_df")
      text = lambda count: f"{count / 1e9:.1f} GB" if count >= 1e9 else f"{round(count / 1e6)} MB" if count >= 1e6 else f"{round(count / 1e3)} KB"
      fix = "generate fewer rows, pass a larger max_memory or None, or use write.save(), which generates in chunks"
      raise RandEngineError(f"get_df of {size:,} rows needs about {text(need)}, above max_memory {text(budget)}; {fix}", fix=fix)
    return batch(size, 0, shown=None)  # a DataFrame may repeat a name


  def plan(self, format: str = "parquet", max_memory: int | str | None = ...) -> dict:
    """
    Return how ``size`` rows written as ``format`` split into chunks, and the estimated peak.

    A 100-row sample of the spec, apply included and ``transformers`` excluded, gives the
    bytes per row; no seeded value moves. A stateful ``apply`` sees those 100 rows at any
    ``size`` and budget. The plan is for one file without ``maxRowsPerBatch``: ``numFiles``
    and that option are not counted.

    Parameters
    ----------
    format : str, default "parquet"
        ``"get_df"``, ``"parquet"``, ``"csv"``, ``"json"``, ``"sqlite"`` or ``"stream_dict"``.
    max_memory : int, str or None, optional
        Budget to plan for, in the constructor's forms; the generator's when omitted.

    Returns
    -------
    dict
        ``rows``, ``row_bytes``, ``chunk_rows``, ``chunks`` and ``peak_bytes`` (estimated
        process peak of one chunk). ``get_df`` is always one chunk.

    Raises
    ------
    RandEngineError
        If ``format`` or ``max_memory`` is not a documented value, or ``size`` is unset or invalid.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80, "int_type": "int64"}}
    >>> DataGenerator(spec, seed=42).size(10).plan()["chunks"]
    1
    """
    if not isinstance(format, str) or format not in FACTORS:
      raise RandEngineError(f"plan format must be one of {', '.join(FACTORS)}, got {format!r}", fix=f"pass one of {', '.join(FACTORS)}")
    budget = self._max_memory if max_memory is ... else parse_max_memory(max_memory)
    rows = self._resolve_size()
    row_bytes = self._file_seam()[2]()
    chunk = rows if format == "get_df" else chunk_rows(rows, lambda: row_bytes, format, budget)
    return {
      "rows": rows, "row_bytes": row_bytes, "chunk_rows": chunk, "chunks": math.ceil(rows / chunk) if rows else 0,
      "peak_bytes": estimate_bytes(chunk, row_bytes, format),
    }


  def stream_dict(self, min_throughput: float | None = None, max_throughput: float | None = None) -> Generator:
    """
    Yield the rows of an endless stream as dicts, one microbatch of ``size`` rows at a time.

    Each record gains a ``timestamp_created`` key (epoch seconds, 3 decimals); text columns,
    dates included, are ``str`` and nulls are ``None``. With a rate, each microbatch draws
    ``uniform(min_throughput, max_throughput)`` records per second and, after its last record,
    sleeps ``size`` / rate seconds minus the time since it started, never below 0. Without one
    there is no sleep. A microbatch that does not fit ``max_memory`` is generated in chunks.

    Parameters
    ----------
    min_throughput : float, optional
        Lowest rate, in records per second. No limit by default; one bound alone sets both.
    max_throughput : float, optional
        Highest rate, in records per second.

    Yields
    ------
    dict
        One row of the spec's columns plus ``timestamp_created``; nulls are ``None``.

    Raises
    ------
    RandEngineError
        On the first ``next()``, if ``size`` is unset, 0 or not a non-negative integer (a callable's return value is judged),
        or if a given rate is not a positive real number (a bool, a ``Decimal`` or NaN is not one), ``min_throughput``
        exceeds ``max_throughput``, or a pause of ``size`` / ``min_throughput`` seconds is longer than the platform can sleep.
        On a later ``next()``, if a chunk above ``max_memory`` changes a column's type within its microbatch, after the records of the earlier chunks were yielded; ``max_memory=None`` avoids it.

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
    low, high = arguments.stream(size, min_throughput, max_throughput)
    while True:
      started = time.monotonic()
      _, batch, row_bytes = self._file_seam()
      step, check = max(chunk_rows(size, row_bytes, "stream_dict", self._max_memory), 1), chunk_check()
      for start in range(0, size, step):
        df_data_microbatch = check(batch(min(step, size - start), offset + start, shown=lambda name: name))  # a record's keys, not text
        frame = _native_as_text(df_data_microbatch)
        # The handler's null mask turns an Arrow list or struct into NumPy arrays: it gets Python values, on a copy of the transformer's frame.
        nested = [index for index, dtype in enumerate(frame.dtypes) if isinstance(dtype, pd.ArrowDtype) and pa.types.is_nested(dtype.pyarrow_dtype)]
        if nested:
          frame = frame.copy(deep=False)
          for index in nested:
            values = frame.iloc[:, index].array.__arrow_array__().to_pylist()
            frame.isetitem(index, pd.Series(values, index=frame.index, dtype=object))
        df_data_parsed = StreamHandler.convert_dt_to_str(frame)
        # ``to_dict`` reads Arrow text one value at a time, an object column at once. Only text: a list would become an array.
        if len(df_data_parsed) >= TEXT_CAST_ROWS:
          for index, dtype in enumerate(df_data_parsed.dtypes):
            if isinstance(dtype, pd.StringDtype) or dtype in ARROW_TEXT:
              df_data_parsed.isetitem(index, df_data_parsed.iloc[:, index].astype(object))
        # pandas 2.2 gives no record for a frame with rows and no columns.
        list_of_records = df_data_parsed.to_dict('records') if df_data_parsed.shape[1] else [{} for _ in range(len(df_data_parsed))]
        for record in list_of_records:
          record["timestamp_created"] = round(time.time(), 3)
          yield record
      if low is not None:
        StreamHandler.sleep_to_contro_throughput(size, low, high, started)
      offset += size
  

  @property
  def write(self) -> FileBatchWriter:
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
    return FileBatchWriter(self._resolve_size, self._batch_def, self._file_seam, self._max_memory)


  @property
  def writeStream(self) -> FileStreamWriter:
    """
    Return the stream file writer of this generator.

    Chain ``format``, ``trigger(interval)`` and ``option("timeout", seconds)`` (default
    20), then call ``start(path)``: each pass writes one microbatch of ``size`` rows to
    ``path/part-<uuid>.<ext>``, sleeps ``interval`` seconds, and repeats until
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
    >>> stream.format("json").trigger(interval=0.1).option("timeout", 0.3).start(target)
    >>> bool(os.listdir(target))
    True
    """
    return FileStreamWriter(self._resolve_size, self._batch_def, self._file_seam, self._max_memory)
