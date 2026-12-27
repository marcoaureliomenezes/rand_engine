
import binascii
from itertools import chain
import math
from operator import attrgetter
import re
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
from pandas.api.types import infer_dtype

from typing import List, Any, Dict
from datetime import datetime as dt, timedelta
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR


DATE_DIRECTIVES = ("%Y", "%m", "%d", "%H", "%M", "%S", "%f")
DATE_SPLIT = re.compile(f"({'|'.join(DATE_DIRECTIVES)})")


def _parse_date_bound(value: str, date_format: str) -> dt:
  try:
    return dt.strptime(value, date_format)
  except (ValueError, re.error):
    return dt.strptime(value, "%Y-%m-%d")


def epoch_seconds(dt_start: dt, dt_end: dt) -> tuple[int, int]: return tuple((d - dt(1970, 1, 1)) // timedelta(seconds=1) for d in (dt_start, dt_end))

def float_decimals_supported(decimals) -> bool:
  return type(decimals) is int and abs(decimals) <= 308


def width_beyond_double(width: int) -> bool:
  return width > 2 ** 53


def float_lattice_bounds(min: int | float, max: int | float, decimals: int) -> tuple[int, int, bool]:
  if not float_decimals_supported(decimals): raise ValueError(f"decimals ({decimals}) must be an int with abs <= 308")
  low, high = Decimal(str(min)), Decimal(str(max))
  if not (low.is_finite() and high.is_finite()): raise ValueError("float bounds must be finite")
  if not math.isfinite(float(high - low)): raise ValueError(f"span between min ({min}) and max ({max}) overflows float64")
  low, high = (int(x.scaleb(decimals, Context(prec=400)).to_integral_value(r)) for x, r in ((low, ROUND_CEILING), (high, ROUND_FLOOR)))
  if low > high: raise ValueError(f"no multiple of 10**{-decimals} between min ({min}) and max ({max})")
  return low, high, width_beyond_double(high - low + 1) or low < -2 ** 63 or high >= 2 ** 63


# the kinds `infer_dtype` gives a collection that cannot hold np.datetime64
_NO_DATETIME64 = ("string", "bytes", "integer", "floating", "boolean", "decimal", "date")


def arrow_safe(values, outer=frozenset()):
  """
  Return ``values``; raise ``pa.ArrowTypeError`` when one field of them holds ``np.datetime64`` beside another NumPy type: ``pa.array`` ends the
  process on such a mix. A field is its values at every depth of lists, tuples, sets and arrays, ``outer`` the types of the depths above; each
  dict key is a field of its own.
  """
  if not outer and infer_dtype(values, skipna=False) in _NO_DATETIME64: return values  # one pass in C: a column of one type pays no walk
  kinds = set(map(type, values))

  def of(*types):  # the values of these types, with no pass per value when they are all there is
    held = sum(issubclass(kind, types) for kind in kinds)
    return values if held == len(kinds) else [value for value in values if isinstance(value, types)] if held else []

  numpy = {kind for kind in kinds if issubclass(kind, np.generic)}
  if np.float64 in numpy and all(value != value for value in of(np.float64)): numpy.discard(np.float64)  # Arrow reads it as a null
  arrays, dicts = of(np.ndarray), of(dict)
  dtypes = set(map(attrgetter("dtype"), arrays))
  found = outer | numpy | {dtype.type for dtype in dtypes if dtype.kind != "O"}  # whatever the size and shape of its array
  if np.datetime64 in found and len(found) > 1: raise pa.ArrowTypeError("np.datetime64 mixed with another NumPy type")
  inner = list(chain.from_iterable(of(list, tuple, set)))
  if np.dtype(object) in dtypes: inner += [item for array in arrays if array.dtype.kind == "O" for item in array.flat]
  if inner: arrow_safe(inner, found)
  for key in set().union(*dicts): arrow_safe([value[key] for value in dicts if key in value])
  return values


def decimal_type(min: int | float, max: int | float, scale: int) -> tuple[int, int]:
  """(precision, scale) of a `decimal` column: the digits of the larger lattice integer, at least `scale` and 1; raises ValueError for an empty lattice or a precision above 18."""
  low, high, _ = float_lattice_bounds(min, max, scale)
  digits = len(str(abs(low) if abs(low) > abs(high) else abs(high)))
  precision = digits if digits > scale else scale
  if precision > 18: raise ValueError(f"min ({min}) and max ({max}) at scale={scale} need precision {precision}, above 18")
  return precision, scale


POISSON_LAM_MAX = 10**6
ZIPF_TABLE = 1000  # the table covers k <= 1000 and the exact tail sampler covers the rest, so this only trades build cost against tail draws
_INT64_TOP = 9223372036854774784.0  # largest float64 below 2**63


def _alias_draw(weights: np.ndarray, size: int, rng: np.random.Generator) -> np.ndarray:
  """Walker/Vose alias draw of bucket indexes proportional to weights."""
  n = len(weights)
  scaled = weights / weights.sum() * n
  prob, alias = np.ones(n), np.arange(n)
  small = [i for i in range(n) if scaled[i] < 1]
  large = [i for i in range(n) if scaled[i] >= 1]
  while small and large:
    s, l = small.pop(), large.pop()
    prob[s], alias[s] = scaled[s], l
    scaled[l] -= 1 - scaled[s]
    (small if scaled[l] < 1 else large).append(l)
  x = rng.random(size) * n  # ponytail: the coin x - i has resolution n * 2**-53, exact enough up to n = 2**23 buckets; draw it as an integer (rng.integers) for larger pools
  i = x.astype(np.int64)
  return np.where(x - i < prob[i], i, alias[i])


def _zipf_tail(count: int, a: float, first: int, rng: np.random.Generator) -> np.ndarray:
  """Exact draws of k >= first with P(k) proportional to k**-a, by rejection from floor(Pareto).

  The proposal q(k) is the integral of x**-a over [k, k+1); p/q is r(k) below, decreasing in k,
  so r(first) bounds it. Draws are limited to int64 by truncating the Pareto uniform, not by redrawing.
  """
  def ratio(k):
    return (a - 1) / (k * -np.expm1((1 - a) * np.log1p(1 / k)))
  bound, floor_u = ratio(float(first)), (first / 2.0 ** 63) ** (a - 1)
  out, pending = np.empty(count, np.int64), np.arange(count)
  while pending.size:
    u = floor_u + (1 - floor_u) * (1 - rng.random(pending.size))
    k = np.floor(np.minimum(first * u ** (-1 / (a - 1)), _INT64_TOP))
    accepted = rng.random(pending.size) * bound < ratio(k)
    out[pending[accepted]] = k[accepted]
    pending = pending[~accepted]
  return out


def _round_finite(x: np.ndarray, decimals: int) -> np.ndarray:
  if float(max(x.max(initial=0), -x.min(initial=0))) * 10.0 ** abs(decimals) < 1e308: return np.round(x, decimals, out=x)
  with np.errstate(over='ignore'): r = np.round(x, decimals)
  return np.where(np.isinf(r), x, r)

_DIGIT_PAIRS = np.array([f"{i:02d}".encode() for i in range(100)]).view(np.uint16).ravel()


def fixed_text(rows: np.ndarray, max_chunk_bytes: int = 2 ** 31 - 1) -> pa.Array | pa.ChunkedArray:
  """C-contiguous (n, width) uint8 UTF-8 rows of equal byte width -> pa.string(); a ChunkedArray when the data exceeds max_chunk_bytes."""
  n, width = rows.shape
  step = max(1, max_chunk_bytes // max(width, 1))
  chunks = [pa.StringArray.from_buffers(len(r), pa.py_buffer(np.arange(0, (len(r) + 1) * width, width, dtype=np.int32)), pa.py_buffer(r))
            for r in (rows[i:i + step] for i in range(0, n, step))]
  if not chunks: return pa.array([], pa.string())
  return chunks[0] if len(chunks) == 1 else pa.chunked_array(chunks, pa.string())


def native_text(array: pa.Array | pa.ChunkedArray) -> pa.Array | pa.ChunkedArray:
  """date32, timestamp("us", tz="UTC") and decimal128 of precision <= 18 and scale >= 0 -> pa.string() in the one text form (`2024-01-02`, `2024-01-02T03:04:05Z`, the exact decimal with its scale digits); nulls stay null.

  The type alone decides; any other type is returned as it came. A timestamp batch holding a sub-second value gets six fraction digits; never raises.
  """
  t = array.type
  if pa.types.is_date32(t): return array.cast(pa.string())
  if t == pa.timestamp("us", tz="UTC"):
    us = array.cast(pa.int64())
    whole = pc.all(pc.equal(pc.multiply(pc.divide(us, 10 ** 6), 10 ** 6), us)).as_py()
    naive = us.cast(pa.timestamp("us"))
    return pc.binary_join_element_wise(pc.replace_substring((naive.cast(pa.timestamp("s")) if whole else naive).cast(pa.string()), " ", "T"), "Z", "")
  if not (pa.types.is_decimal128(t) and t.precision <= 18 and t.scale >= 0): return array
  if isinstance(array, pa.Array): return _decimal_text(array)
  return pa.chunked_array([_decimal_text(c) for c in array.chunks], pa.string())


def _decimal_text(a: pa.Array) -> pa.Array:
  lo, null = np.frombuffer(a.buffers()[1], "<i8")[2 * a.offset:2 * (a.offset + len(a))].reshape(-1, 2)[:, 0], np.asarray(a.is_null())
  scale = a.type.scale
  digits = pc.utf8_lpad(pc.cast(pa.array(np.abs(lo), mask=null), pa.string()), scale + 1, "0")
  sign = pc.if_else(pa.array(lo < 0), "-", "")
  if scale == 0: return pc.binary_join_element_wise(sign, digits, "")
  return pc.binary_join_element_wise(sign, pc.utf8_slice_codeunits(digits, 0, -scale), ".", pc.utf8_slice_codeunits(digits, -scale), "")


def _render(ts: np.ndarray, tokens: list) -> np.ndarray:
  s = ts.astype("datetime64[s]")
  y, m, d = (s.astype(f"datetime64[{u}]") for u in "YMD")
  sec = (s - d).astype(np.int64)
  fields = {"%Y": y.astype(np.int64) + 1970, "%m": (m - y).astype(np.int64) + 1, "%d": (d - m).astype(np.int64) + 1,
            "%H": sec // 3600, "%M": sec // 60 % 60, "%S": sec % 60}
  lits = {t: np.frombuffer(t.encode(), np.uint8) for t in tokens if t not in fields}
  widths = [(4 if t == "%Y" else 2) if t in fields else len(lits[t]) for t in tokens]
  buf, c = np.empty((len(ts), sum(widths)), np.uint8), 0
  for t, w in zip(tokens, widths):
    if t in fields:
      for k in range(w): buf[:, c + k] = fields[t] // 10 ** (w - 1 - k) % 10 + 48
    else: buf[:, c:c + w] = lits[t]
    c += w
  return buf


def _format_dates(ts: np.ndarray, tokens: list) -> pa.Array | pa.ChunkedArray:
  """Render each run of directives once per distinct day (or second of day) and gather; format every row when distinct keys outnumber rows."""
  runs, time, cols = [], False, []
  for t in tokens:
    time = t in ("%H", "%M", "%S") or (time and t not in ("%Y", "%m", "%d"))
    if runs and runs[-1][0] == time: runs[-1][1].append(t)
    else: runs.append((time, [t]))
  for time, toks in runs:
    key, unit = (ts % 86400, 1) if time else (ts // 86400, 86400)
    lo, hi = int(key.min()), int(key.max())
    keys = np.arange(lo, hi + 1, dtype=np.int64) if hi - lo + 1 <= len(ts) else key
    table = _render(keys * unit, toks)
    cols.append(table if keys is key else np.take(table, key - lo, axis=0))
  return fixed_text(cols[0] if len(cols) == 1 else np.concatenate(cols, axis=1))


def pool_draw(pool: list, idx: np.ndarray) -> pa.Array | pa.ChunkedArray | np.ndarray:
  """Rows idx of np.asarray(pool): Arrow text for a text pool, else the NumPy array."""
  a = np.asarray(pool)
  return pa.array(a.tolist(), pa.string()).take(pa.array(idx)) if a.dtype.kind == "U" else a[idx]


class NPCore:


  @classmethod
  def gen_uuid4(cls, size: int, *, rng: np.random.Generator) -> pa.Array | pa.ChunkedArray:
    b = np.frombuffer(rng.bytes(16 * size), np.uint8).reshape(size, 16).copy()
    b[:, 6] = b[:, 6] & 0x0F | 0x40
    b[:, 8] = b[:, 8] & 0x3F | 0x80
    hexed = np.frombuffer(binascii.hexlify(b.tobytes()), np.uint8).reshape(size, 32)
    buf = np.full((size, 36), ord("-"), np.uint8)
    for (a, c), d in zip(((0, 8), (8, 12), (12, 16), (16, 20), (20, 32)), (0, 9, 14, 19, 24)): buf[:, d:d + c - a] = hexed[:, a:c]
    return fixed_text(buf)
    
  @classmethod
  def gen_booleans(cls, size: int, true_prob=0.5, *, rng: np.random.Generator) -> np.ndarray:
    return rng.random(size) < true_prob
  

  @classmethod
  def gen_ints(cls, size: int, min: int, max: int, int_type: str = 'int32', *, rng: np.random.Generator) -> np.ndarray:
    allowed_integers = ['int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32', 'uint64']
    assert int_type in allowed_integers, f"int_type must be one of {allowed_integers}"
    if np.iinfo(int_type).bits >= 32: return rng.integers(min, max + 1, size, dtype=int_type)
    if min < np.iinfo(int_type).min or max > np.iinfo(int_type).max: raise ValueError(f"min {min} and max {max} do not fit {int_type}")
    return rng.integers(min, max + 1, size, dtype="int32").astype(int_type, copy=False)
  

  @classmethod
  def gen_ints_zfilled(cls, size: int, length: int, *, rng: np.random.Generator) -> pa.Array | pa.ChunkedArray:
    v = rng.integers(0, 10**length, size, dtype=np.int64)
    pairs = (length + 1) // 2
    cols = np.empty((pairs, size), np.uint16)
    q, r = np.empty_like(v), np.empty_like(v)
    for c in range(pairs - 1, -1, -1):
      np.floor_divide(v, 100, out=q); np.multiply(q, 100, out=r); np.subtract(v, r, out=r)
      np.take(_DIGIT_PAIRS, r, out=cols[c]); v, q = q, v
    b = np.ascontiguousarray(cols.T).view(np.uint8)
    return fixed_text(b if length % 2 == 0 else np.ascontiguousarray(b[:, 1:]))


  @classmethod
  def gen_floats(cls, size: int, min: int | float, max: int | float, decimals: int = 2, *, rng: np.random.Generator) -> np.ndarray:
    low, high, fine = float_lattice_bounds(min, max, decimals)
    if fine: return rng.uniform(min, max, size)
    scale = float(10 ** abs(decimals))
    values = rng.integers(low, high, size, dtype=np.int64, endpoint=True)
    return values / scale if decimals >= 0 else values * scale


  @classmethod
  def gen_floats_normal(cls, size: int, mean: int, std: int, decimals: int = 2, *, rng: np.random.Generator) -> np.ndarray:
    return _round_finite(rng.normal(mean, std, size), decimals)


  @classmethod
  def gen_exponential(cls, size: int, scale: int | float = 1.0, decimals: int = 2, *, rng: np.random.Generator) -> np.ndarray:
    return _round_finite(rng.exponential(scale, size), decimals)


  @classmethod
  def gen_lognormal(cls, size: int, mean: int | float = 0.0, std: int | float = 1.0, decimals: int = 2, *, rng: np.random.Generator) -> np.ndarray:
    return _round_finite(rng.lognormal(mean, std, size), decimals)


  @classmethod
  def gen_poisson(cls, size: int, lam: int | float = 1.0, *, rng: np.random.Generator) -> np.ndarray:
    if lam == 0: return np.zeros(size, np.int64)
    width = 12 * lam ** 0.5 + 20  # P(|X - lam| > width) is below 1e-16, folded into the normalisation
    low = max(0, int(lam - width))
    k = np.arange(low, int(lam + width) + 1)
    log_pmf = -lam + k * np.log(lam) - np.array([math.lgamma(x + 1) for x in k])
    return low + _alias_draw(np.exp(log_pmf - log_pmf.max()), size, rng).astype(np.int64)


  @classmethod
  def gen_zipf(cls, size: int, a: int | float = 2.0, *, rng: np.random.Generator) -> np.ndarray:
    n = ZIPF_TABLE + 1  # exact tail weight sum_{k>n-1}: Euler-Maclaurin to the n**-(a+3) term, error below 1e-20 relative
    tail = n ** (1 - a) / (a - 1) + n ** -a / 2 + a * n ** (-a - 1) / 12 - a * (a + 1) * (a + 2) * n ** (-a - 3) / 720
    weights = np.append(np.arange(1, n, dtype=float) ** -a, tail)
    out = _alias_draw(weights, size, rng).astype(np.int64) + 1
    in_tail = out == n
    out[in_tail] = _zipf_tail(int(in_tail.sum()), a, n, rng)
    return out


  @classmethod
  def gen_constant(cls, size: int, value: Any, *, rng: np.random.Generator) -> pa.Array | np.ndarray:
    return pa.repeat(value, size) if isinstance(value, str) else np.full(size, value)



  @classmethod
  def gen_distincts(cls, size: int, distincts: List[Any], *, rng: np.random.Generator) -> pa.Array | pa.ChunkedArray | np.ndarray:
    assert len(list(set([type(x) for x in distincts]))) == 1
    return pool_draw(distincts, rng.integers(0, len(distincts), size))


  @classmethod
  def gen_distincts_prop(cls, size: int, distincts: Dict[str, int], *, rng: np.random.Generator) -> pa.Array | pa.ChunkedArray | np.ndarray:
    drawable = {k: w for k, w in distincts.items() if w > 0}
    return pool_draw(list(drawable), _alias_draw(np.array(list(drawable.values()), dtype=float), size, rng))
  

  @classmethod
  def gen_unix_timestamps(cls, size: int, start: str, end: str, date_format: str = "%Y-%m-%d", *, rng: np.random.Generator) -> np.ndarray:
    timestamp_start, timestamp_end = epoch_seconds(*(_parse_date_bound(value, date_format) for value in (start, end)))
    # Use int64 to handle large Unix timestamps on Windows
    int_array = rng.integers(timestamp_start, timestamp_end, size, dtype=np.int64)
    return int_array
  

  @classmethod
  def gen_date(cls, size: int, start: str, end: str, date_format: str = "%Y-%m-%d", *, rng: np.random.Generator) -> pa.Array:
    """The `gen_unix_timestamps` draw as UTC days since 1970-01-01, an Arrow `date32` view of the day numbers."""
    days = cls.gen_unix_timestamps(size, start, end, date_format, rng=rng) // 86400
    return pa.array(days.astype(np.int32)).view(pa.date32())


  @classmethod
  def gen_timestamp(cls, size: int, start: str, end: str, date_format: str = "%Y-%m-%d", *, rng: np.random.Generator) -> pa.Array:
    """The `gen_unix_timestamps` draw as whole-second UTC instants, an Arrow `timestamp[us, tz=UTC]` view of the microseconds."""
    return pa.array(cls.gen_unix_timestamps(size, start, end, date_format, rng=rng) * 10**6).view(pa.timestamp("us", tz="UTC"))


  @classmethod
  def gen_decimal(cls, size: int, min: int | float, max: int | float, scale: int = 2, *, rng: np.random.Generator) -> pa.Array:
    """Exact decimals `k * 10**-scale`, k uniform over the lattice integers between min and max (both ends inclusive), as Arrow `decimal128(precision, scale)`."""
    precision, _ = decimal_type(min, max, scale)
    low, high, _ = float_lattice_bounds(min, max, scale)
    return pa.array(rng.integers(low, high, size, dtype=np.int64, endpoint=True)).cast(pa.decimal128(19, 0)).view(pa.decimal128(precision, scale))


  @classmethod
  def gen_dates(cls, size: int, start: str, end: str, date_format: str = "%Y-%m-%d", *, rng: np.random.Generator) -> pa.Array | pa.ChunkedArray:
    """Random UTC timestamps between start and end, formatted by date_format, as Arrow text (pa.string())."""
    ts = cls.gen_unix_timestamps(size, start, end, date_format, rng=rng)
    tokens = [{"%f": "000000"}.get(t, t) for t in DATE_SPLIT.split(date_format) if t]
    if size == 0 or not tokens: return pa.array([""] * size, pa.string())
    return _format_dates(ts, tokens)
