"""Spark generation facade: one RandSpec, one SparkSession, one DataFrame."""
import numpy as np
import pandas as pd
import pyarrow as pa

from rand_engine.core._keys import Keys
from rand_engine.core._spark_core import SparkCore
from rand_engine.main.data_generator import resolve_size
from rand_engine.validators.catalog import METHOD_CATALOG, call_args
from rand_engine.validators.dataset import compile_table, table_seed
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.spec_validator import check


class SparkGenerator:
  """
  Generate a PySpark DataFrame from a RandSpec.

  Ordinary columns use native Spark expressions. Stateless ``pk`` and ``fk`` columns use
  the shared key authority; an explicit seed applies to those key columns only.

  Parameters
  ----------
  spark : pyspark.sql.SparkSession
      Session that builds the DataFrame.
  F : module
      The ``pyspark.sql.functions`` module.
  random_spec : dict
      RandSpec mapping each column to ``{"method": ..., <parameters>}``. Validated at construction.

  Raises
  ------
  SpecValidationError
      If ``random_spec`` is invalid.

  Examples
  --------
  >>> from pyspark.sql import SparkSession, functions as F  # doctest: +SKIP
  >>> from rand_engine import SparkGenerator  # doctest: +SKIP
  >>> spark = SparkSession.builder.getOrCreate()  # doctest: +SKIP
  >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
  >>> SparkGenerator(spark, F, spec).size(100).get_df().count()  # doctest: +SKIP
  100
  """

  def __init__(self, spark, F, random_spec, seed=None):
    if records := check(random_spec, "spark"):
      raise SpecValidationError(records)
    self._setup(spark, F, random_spec, seed)

  @classmethod
  def from_dataset(cls, spark, F, dataset, table, seed=None):
    """
    Build the generator of one table of a dataset document.

    Parameters
    ----------
    spark : pyspark.sql.SparkSession
        Session that builds the DataFrame.
    F : module
        The ``pyspark.sql.functions`` module.
    dataset : dict
        ``{"tables": {name: {"rows": int, "columns": RandSpec}}}``; an fk column names its parent as ``"table.column"``.
    table : str
        The table to generate; its ``rows`` fix the row count.
    seed : int, optional
        Dataset seed; each table derives its own.

    Returns
    -------
    SparkGenerator
        A generator whose ``get_df`` yields exactly the table's rows; ``size`` raises on it.

    Raises
    ------
    SpecValidationError
        If the document is invalid.
    RandEngineError
        If ``table`` is not in the document.

    Examples
    --------
    >>> from pyspark.sql import SparkSession, functions as F  # doctest: +SKIP
    >>> from rand_engine import SparkGenerator  # doctest: +SKIP
    >>> spark = SparkSession.builder.getOrCreate()  # doctest: +SKIP
    >>> dataset = {"tables": {
    ...     "users": {"rows": 3, "columns": {"id": {"method": "pk"}}},
    ...     "orders": {"rows": 5, "columns": {"user_id": {"method": "fk", "references": "users.id"}}},
    ... }}  # doctest: +SKIP
    >>> SparkGenerator.from_dataset(spark, F, dataset, "orders", seed=42).get_df().count()  # doctest: +SKIP
    5
    """
    spec, rows = compile_table(dataset, table, "spark")
    generator = cls.__new__(cls)
    generator._setup(spark, F, spec, table_seed(seed, table))
    generator._size = rows
    generator._from_dataset = True
    return generator

  def _setup(self, spark, F, random_spec, seed):
    """Store the validated spec and derive the key seed; shared by the constructor and ``from_dataset``."""
    random_spec = {str(k): v for k, v in random_spec.items()}
    key_metadata = {c: v for c, v in random_spec.items() if v["method"] in ("pk", "fk")}

    self.spark = spark
    self.F = F
    self.random_spec = random_spec
    self._key_metadata = key_metadata
    if key_metadata:
      seed_sequence = np.random.SeedSequence(seed)
      self._key_seed = int(seed_sequence.generate_state(1)[0])
    self._size = None
    self._from_dataset = False

  def map_methods(self):
    """
    Return the RandSpec method names mapped to their Spark generator functions.

    Returns
    -------
    dict
        Method name to its Spark or stateless key generator function.

    Examples
    --------
    >>> from pyspark.sql import SparkSession, functions as F  # doctest: +SKIP
    >>> from rand_engine import SparkGenerator  # doctest: +SKIP
    >>> spark = SparkSession.builder.getOrCreate()  # doctest: +SKIP
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}  # doctest: +SKIP
    >>> "integer" in SparkGenerator(spark, F, spec).map_methods()  # doctest: +SKIP
    True
    """
    return {
      "integer": SparkCore.gen_ints,
      "digit_string": SparkCore.gen_ints_zfilled,
      "float": SparkCore.gen_floats,
      "normal": SparkCore.gen_floats_normal,
      "choice": SparkCore.gen_distincts,
      "weighted_choice": SparkCore.gen_distincts_prop,
      "epoch_seconds": SparkCore.gen_unix_timestamps,
      "uuid4": SparkCore.gen_uuid4,
      "boolean": SparkCore.gen_booleans,
      "date_text": SparkCore.gen_dates,
      "date": SparkCore.gen_date,
      "timestamp": SparkCore.gen_timestamp,
      "decimal": SparkCore.gen_decimal,
      "pk": Keys.gen_pk,
      "fk": Keys.gen_fk,
    }
 
  def size(self, size):
    """
    Set the number of rows of the DataFrame and return this generator.

    Parameters
    ----------
    size : int or callable
        Rows built by ``get_df``: a non-negative integer, or a callable returning one. A callable
        is called once per ``get_df`` call.

    Returns
    -------
    SparkGenerator
        This generator, for chaining.

    Raises
    ------
    RandEngineError
        On a ``from_dataset`` generator.

    Examples
    --------
    >>> from pyspark.sql import SparkSession, functions as F  # doctest: +SKIP
    >>> from rand_engine import SparkGenerator  # doctest: +SKIP
    >>> spark = SparkSession.builder.getOrCreate()  # doctest: +SKIP
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}  # doctest: +SKIP
    >>> gen = SparkGenerator(spark, F, spec).size(100)  # doctest: +SKIP
    """
    if self._from_dataset:
      raise RandEngineError("size() is refused on a from_dataset generator: the dataset's rows decide the row count")
    self._size = size
    return self


  def get_df(self):
    """
    Build the Spark DataFrame of ``size`` rows generated from the spec.

    Returns
    -------
    pyspark.sql.DataFrame
        One column per spec key; the technical ``id`` column is dropped unless the spec declares ``id``.

    Raises
    ------
    RandEngineError
        If ``size`` is unset, or is not a non-negative integer (a callable's return value is judged).

    Examples
    --------
    >>> from pyspark.sql import SparkSession, functions as F  # doctest: +SKIP
    >>> from rand_engine import SparkGenerator  # doctest: +SKIP
    >>> spark = SparkSession.builder.getOrCreate()  # doctest: +SKIP
    >>> spec = {"age": {"method": "integer", "min": 18, "max": 80}}
    >>> SparkGenerator(spark, F, spec).size(100).get_df().count()  # doctest: +SKIP
    100
    """
    size = resolve_size(self._size)
    mapped_methods = self.map_methods()
    dataframe = self.spark.range(size)
    source_index = next(
      f"__rand_engine_source_index_{index}"
      for index in range(len(self.random_spec) + 1)
      if f"__rand_engine_source_index_{index}" not in self.random_spec
    )
    if self._key_metadata:
      dataframe = dataframe.withColumn(source_index, self.F.col("id"))
    for k, v in self.random_spec.items():
      if v["method"] in ("pk", "fk"):
        continue
      generator_method = mapped_methods[v["method"]]
      defaults = {p.arg: p.default for p in METHOD_CATALOG[v["method"]].params if p.default is not None}
      dataframe = generator_method(self.spark, F=self.F, df=dataframe, col_name=k, **{**defaults, **call_args(v)})
    if self._key_metadata:
      if "id" in self._key_metadata:
        dataframe = dataframe.drop("id")
      dataframe = self._add_key_columns(dataframe, source_index)
      return dataframe.select(*(
        self.F.col(f"`{column.replace('`', '``')}`").alias(column)
        for column in self.random_spec
      ))
    # Remove the technical 'id' column from spark.range() only if not in spec
    if "id" not in self.random_spec:
      return dataframe.drop("id")
    return dataframe


  def _add_key_columns(self, dataframe, source_index):
    """Build stateless key columns from the source indexes carried by Spark."""
    from pyspark.sql.types import LongType, StringType, StructField, StructType

    key_metadata = self._key_metadata
    key_seed = self._key_seed
    for column, config in key_metadata.items():
      if config["method"] != "fk":
        continue
      born_before = config.get("born_before")
      if born_before is None:
        continue
      eligible = Keys._eligible_parent_counts(
        np.asarray([0], dtype=np.int64), call_args(config)["parent_size"], born_before
      )
      if not eligible[0]:
        raise RandEngineError(f"fk column '{column}' has a child with no eligible parent")

    def key_field(column, config):
      arrow_type = METHOD_CATALOG[config["method"]].out(config)[0]
      return StructField(column, StringType() if pa.types.is_string(arrow_type) else LongType(), False)

    schema = StructType([
      StructField(source_index, LongType(), False),
      *(key_field(column, config) for column, config in key_metadata.items()),
    ])

    def generate_keys(batches):
      for batch in batches:
        indexes = batch[source_index].to_numpy(dtype=np.int64)
        values = {source_index: indexes}
        for column, config in key_metadata.items():
          kwargs = call_args(config)
          if config["method"] == "pk":
            values[column] = Keys._pk_at(
              indexes, int(indexes.min()) if indexes.size else 0,
              int(indexes.max()) if indexes.size else -1, **kwargs
            )
          else:
            values[column] = Keys._fk_at(
              indexes, kwargs["parent"], kwargs["parent_size"], kwargs.get("skew", 0),
              key_seed, column, kwargs.get("born_before")
            )
        yield pd.DataFrame(values)

    keys = dataframe.select(source_index).mapInPandas(generate_keys, schema)
    return dataframe.join(keys, source_index)
