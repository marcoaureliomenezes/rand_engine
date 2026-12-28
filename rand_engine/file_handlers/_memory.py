"""Memory budget of the pandas engine: parse ``max_memory`` and decide the rows per frame."""
import re
from typing import Callable

from rand_engine.validators.exceptions import RandEngineError

# Measured on one machine (i5-1135G7, Python 3.12.3, NumPy 2.1.1, pandas 3.1.2, pyarrow 23.0.1), 2026-12: peak memory above the baseline per byte of frame.
BASELINE_BYTES = 150_000_000
FACTORS = {"get_df": 2, "parquet": 3, "csv": 5, "json": 15, "sqlite": 14, "stream_dict": 12}
MIN_CHUNK, FLOOR_CHUNK, MAX_CHUNK = 1_000, 10_000, 1_000_000
FLOOR_BYTES = 20_000_000  # estimated peak (row bytes * factor) a chunk may take even above the budget; between MIN_CHUNK and FLOOR_CHUNK rows
SAMPLE_ROWS = 100
SMALL_ROWS = 100_000  # at or below: no sample, one frame, no refusal
_UNITS = {"KB": 10**3, "MB": 10**6, "GB": 10**9}


def parse_max_memory(value: int | str | None) -> int | None:
  """Return ``value`` (positive bytes, ``<n>KB``/``MB``/``GB`` or ``None``) as bytes or ``None``; raise ``RandEngineError`` otherwise."""
  if value is None:
    return None
  size = value
  if isinstance(value, str) and (text := re.fullmatch(r"(\d{1,18})(KB|MB|GB)", value)):
    size = int(text[1]) * _UNITS[text[2]]
  if isinstance(size, int) and not isinstance(size, bool) and 0 < size < 2**63:
    return size
  raise RandEngineError(
    f"max_memory must be None, a positive number of bytes or a text like '512MB' or '2GB', got {value!r}",
    fix="pass max_memory as bytes, '<n>KB', '<n>MB', '<n>GB' or None",
  )


def chunk_rows(rows: int, row_bytes: Callable[[], float], sink: str, max_memory: int | None) -> int:
  """Return the rows per frame of ``rows`` rows written to ``sink``: ``rows`` when they fit ``max_memory``, else the near-equal size of the chunks; ``row_bytes`` is called only above ``SMALL_ROWS``."""
  if max_memory is None or rows <= SMALL_ROWS:
    return rows
  estimate = row_bytes() * FACTORS[sink]
  fit = int((max_memory - BASELINE_BYTES) // estimate)
  if rows <= fit:
    return rows
  floor = min(max(int(FLOOR_BYTES // estimate), MIN_CHUNK), FLOOR_CHUNK)
  chunks = -(-rows // min(max(fit, floor), MAX_CHUNK))
  return -(-rows // chunks)


def estimate_bytes(rows: int, row_bytes: float, sink: str) -> int:
  """Return the estimated process peak, in bytes, of one frame of ``rows`` rows written to ``sink``."""
  return BASELINE_BYTES + int(rows * row_bytes * FACTORS[sink])
