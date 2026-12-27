"""Synthetic test data from one Python dict: pandas or Spark DataFrames, Parquet, CSV and JSON files, dict streams for Kafka, and related tables with foreign keys."""
import importlib.metadata

from rand_engine.main.data_generator import DataGenerator
from rand_engine.main.spark_generator import SparkGenerator
from rand_engine.examples import RandSpecs
from rand_engine.randspec_types import RandSpec
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError

try:
    __version__ = importlib.metadata.version("rand-engine")
except importlib.metadata.PackageNotFoundError:
    __version__ = "0.0.0+unknown"

# Define public API
__all__ = ["DataGenerator", "SparkGenerator", "RandSpecs", "SpecValidationError", "RandSpec", "RandEngineError"]
