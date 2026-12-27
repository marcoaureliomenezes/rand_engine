"""Judges of the arguments of public calls: each returns the value the caller uses, or raises ``RandEngineError`` with a ``fix``."""
import numbers
import os
from threading import TIMEOUT_MAX

import numpy as np

from rand_engine.validators.exceptions import RandEngineError


def _real(value) -> bool:
  # NumPy registers timedelta64 as an integer.
  return isinstance(value, numbers.Real) and not isinstance(value, (bool, np.timedelta64))


def _whole(value) -> bool:
  return _real(value) and isinstance(value, numbers.Integral)


def is_text(value, errors: str = "strict") -> bool:
  """Return whether ``value`` is a non-empty ``str`` without NUL that UTF-8 encodes under ``errors``."""
  if not isinstance(value, str) or not value or "\x00" in value:
    return False
  try:
    value.encode("utf-8", errors)
  except UnicodeEncodeError:
    return False
  return True


def is_seconds(value, longest: float) -> bool:
  """Return whether ``value`` is a number of seconds from 0 to ``longest``; a bool or NaN is not."""
  # A NumPy float16 would overflow against a large `longest`.
  return _real(value) and 0 <= (value.item() if isinstance(value, np.number) else value) <= longest


def is_count(value) -> bool:
  """Return whether ``value`` is an ``int`` from 1 below ``2**63``; a bool is not."""
  return isinstance(value, int) and not isinstance(value, bool) and 0 < value < 2**63


def count(argument: str, value) -> int:
  """Return ``value``, the positive integer ``argument`` takes."""
  if not is_count(value):
    raise RandEngineError(f"{argument} must be a positive integer, got {value!r}", fix=f"pass {argument} as an int of 1 or more")
  return value


def name(argument: str, value) -> str:
  """Return ``value``, the non-empty text ``argument`` takes."""
  if not is_text(value):
    raise RandEngineError(f"{argument} must be a non-empty text, got {value!r}", fix=f"pass {argument} as a text")
  return value


def locales(value):
  """Return the Faker ``locale`` ``value``: ``None``, a name, or a non-empty list, tuple or dict of names."""
  names = value if isinstance(value, (list, tuple, dict)) else [value]
  if value is not None and not (names and all(map(is_text, names))):
    raise RandEngineError(f"locale must be None, a locale name or several of them, got {value!r}", fix="pass a locale such as 'en_US'")
  return value


def seed(value):
  """Return ``value``, ``None`` or a non-negative integer (NumPy integers included, a bool excluded)."""
  if value is not None and not (_whole(value) and value >= 0):
    raise RandEngineError(f"seed must be None or a non-negative integer, got {value!r}", fix="pass None or a whole number from 0")
  return value


def size(value) -> int:
  """
  Return the row count a size setting resolves to.

  Parameters
  ----------
  value : int, callable or None
      A non-negative integer below ``2**63``, or a callable returning one; ``None`` means unset.

  Returns
  -------
  int
      The resolved size.

  Raises
  ------
  RandEngineError
      If the size is unset, or is not a non-negative integer below ``2**63`` (a callable's return value is judged).
  """
  fix = "call .size(n) with a non-negative integer or a callable returning one"
  if value is None:
    raise RandEngineError("No size set: call .size(n) with an int or a callable returning one.", fix=fix)
  rows = value() if callable(value) else value
  if not (_whole(rows) and 0 <= rows < 2**63):
    raise RandEngineError(f"size must be a non-negative integer, got {rows!r}", fix=fix)
  return rows


def path(value, format=None) -> str:
  """
  Return the ``str`` of ``value``, a non-empty text without NUL or an ``os.PathLike`` of one.

  A ``"parquet"`` path must also encode as UTF-8; the other formats take a file name the system could not decode.
  """
  if isinstance(value, (str, os.PathLike)):
    text = value if isinstance(value, str) else value.__fspath__()  # os.fspath raises TypeError for a result that is no text
    if is_text(text, "surrogateescape"):
      if isinstance(format, str) and format == "parquet" and not is_text(text):
        raise RandEngineError(f"a parquet path must encode as UTF-8, got {value!r}", fix="rename the path, or write csv or json")
      return text
  raise RandEngineError(f"path must be a non-empty text or os.PathLike of text without NUL, got {value!r}", fix="pass the path as a text or a pathlib.Path")


def file_path(value: str) -> str:
  """Return the path ``value`` when it names a file: ``"."``, ``".."`` and a trailing separator do not."""
  if os.path.basename(value) in ("", ".", ".."):
    raise RandEngineError(f"path must name a file, got {value!r}", fix="end the path with a file name")
  return value


def transformers(value):
  """Return ``value``, a list or tuple of callables; an iterator would be consumed by the first batch."""
  if not (isinstance(value, (list, tuple)) and all(map(callable, value))):
    raise RandEngineError(f"transformers must be a list or tuple of functions, got {value!r}", fix="pass a list of functions, such as transformers([step])")
  return value


def interval(value) -> float:
  """Return ``value``, the pause between two writes, in seconds the platform can sleep."""
  if not is_seconds(value, TIMEOUT_MAX):
    raise RandEngineError(f"trigger interval must be a number of seconds, 0 or more, got {value!r}", fix="pass trigger a number of seconds, 0 or more")
  return float(value)


def stream(rows: int, min_throughput, max_throughput) -> tuple[float | None, float | None]:
  """
  Return the ``(low, high)`` rates of a stream of ``rows`` rows per microbatch, both ``None`` without a rate.

  One bound alone sets both. Raises ``RandEngineError`` for a size of 0, whose stream would never yield, and unless the rates are positive real numbers with
  ``low <= high`` and the platform can sleep a pause of ``rows / low`` seconds.
  """
  if not rows:
    raise RandEngineError("stream_dict needs a size of at least 1, got 0", fix="call .size(n) with n of 1 or more")
  low = max_throughput if min_throughput is None else min_throughput
  high = min_throughput if max_throughput is None else max_throughput
  if low is None:
    return None, None
  try:
    # The type is judged before float(): a float16 overflows the comparison, a text converts.
    if _real(low) and _real(high):
      low, high = float(low), float(high)
      # rows <= low * TIMEOUT_MAX: the longest pause, rows / low, is one the platform can sleep
      if 0 < low <= high and rows <= low * TIMEOUT_MAX:
        return low, high
  except OverflowError:
    pass
  raise RandEngineError(
    f"min_throughput and max_throughput must be positive records per second with min <= max, got {min_throughput!r} and {max_throughput!r}",
    fix="give min_throughput and max_throughput as positive numbers with min <= max",
  )
