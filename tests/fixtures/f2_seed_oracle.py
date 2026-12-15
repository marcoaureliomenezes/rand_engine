"""Expected seeded columns, computed without DataGenerator: the core gen_* functions driven by the documented per-column streams."""
import calendar
import time
import zlib
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
import numpy as np
import pyarrow as pa
from rand_engine.core._py_core import METHODS
from rand_engine.validators.catalog import call_args

CHUNK_INVARIANT = {
  "integer": {"min": 0, "max": 10**6, "int_type": "int64"},
  "digit_string": {"length": 10},
  "float": {"min": 0, "max": 10**6, "decimals": 2},
  "normal": {"mean": 0, "std": 10**6, "decimals": 2},
  "boolean": {"true_rate": 0.3},
  "poisson": {"mean": 3.5},
  "choice": {"values": ["A", "B", "C", "D", "E"]},
  "weighted_choice": {"weights": {"gold": 10, "silver": 30, "bronze": 60}},
  "epoch_seconds": {"start": "2020-01-01", "end": "2025-12-31", "date_format": "%Y-%m-%d"},
  "date_text": {"start": "2020-01-01", "end": "2025-12-31", "date_format": "%Y-%m-%d"},
  "date": {"start": "2020-01-01", "end": "2025-12-31", "date_format": "%Y-%m-%d"},
  "timestamp": {"start": "2020-01-01", "end": "2025-12-31", "date_format": "%Y-%m-%d"},
  "decimal": {"min": 0, "max": 10**6, "scale": 2},
  "exponential": {"scale": 1.0, "decimals": 2},
  "lognormal": {"mean": 0.0, "std": 1.0, "decimals": 2},
  "constant": {"value": "fixed"},
  "uuid4": {},
}
ANOMALIES = {"integer": [-1, 10**7], "choice": ["ZZ", "YY"], "normal": [1e9, -1e9]}


def alias_oracle(weights, u) -> np.ndarray:
  """Bucket index per uniform in u by the one-uniform alias rule: Vose table of weights / sum * n, then x = u * n, bucket int(x), coin x - int(x)."""
  n = len(weights)
  scaled = np.asarray(weights, dtype=float) / np.sum(weights) * n
  prob, alias = np.ones(n), np.arange(n)
  small = [i for i in range(n) if scaled[i] < 1]
  large = [i for i in range(n) if scaled[i] >= 1]
  while small and large:
    s, l = small.pop(), large.pop()
    prob[s], alias[s] = scaled[s], l
    scaled[l] -= 1 - scaled[s]
    (small if scaled[l] < 1 else large).append(l)
  x = np.asarray(u) * n
  i = x.astype(np.int64)
  return np.where(x - i < prob[i], i, alias[i])


def streams(seed: int, key) -> list[np.random.Generator]:
  """The column's four generators: values, null mask, anomaly mask, anomaly pick; a non-str key hashes 0xFF then str(key)."""
  root = np.random.SeedSequence(seed)
  return [np.random.default_rng(s) for s in np.random.SeedSequence([root.entropy, zlib.crc32(key.encode() if isinstance(key, str) else b"\xff" + str(key).encode())]).spawn(4)]


def epoch_draw(seed: int, key, n: int, start: str, end: str) -> np.ndarray:
  """The n epoch seconds of an `epoch_seconds` column with `%Y-%m-%d` bounds: uniform integers on [start, end) from the key's values stream."""
  lo, hi = (calendar.timegm(time.strptime(day, "%Y-%m-%d")) for day in (start, end))
  return streams(seed, key)[0].integers(lo, hi, n, dtype=np.int64)


def decimal_values(rng: np.random.Generator, n: int, low, high, scale: int) -> list[Decimal]:
  """The n values of a `decimal` column: lattice integers k between the bounds' shortest decimal texts scaled by 10**scale (low rounded up, high down),
  drawn inclusive of both ends by `rng.integers(k_low, k_high, n, dtype=int64, endpoint=True)`, each value `k * 10**-scale` as a Decimal."""
  k_low, k_high = (int(Decimal(str(x)).scaleb(scale).to_integral_value(r)) for x, r in ((low, ROUND_CEILING), (high, ROUND_FLOOR)))
  return [Decimal(int(k)).scaleb(-scale) for k in rng.integers(k_low, k_high, n, dtype=np.int64, endpoint=True)]


def decimal_draw(seed: int, key, n: int, low, high, scale: int) -> list[Decimal]:
  """The `decimal_values` of the key's values stream."""
  return decimal_values(streams(seed, key)[0], n, low, high, scale)


def table_seed(seed: int, table: str) -> int:
  """The seed a dataset gives one table: the 128 bits of `SeedSequence([entropy(seed), crc32(table)])`, little-endian."""
  mixed = np.random.SeedSequence([np.random.SeedSequence(seed).entropy, zlib.crc32(table.encode())])
  return int.from_bytes(mixed.generate_state(4).tobytes(), "little")


def null_rows(seed: int, key, n: int, rate: float) -> np.ndarray:
  """Which of the n rows a `null_rate` blanks: the key's null-mask stream, apart from the values stream."""
  return streams(seed, key)[1].random(n) < rate


def _pylist(values):
  return values.to_pylist() if isinstance(values, (pa.Array, pa.ChunkedArray)) else values.tolist() if hasattr(values, "tolist") else list(values)


def column(seed: int, key: str, n: int, config: dict) -> list:
  """The n rows of one single-column spec entry; a masked row is None."""
  values, null_mask, anomaly_mask, pick = streams(seed, key)
  out = _pylist(METHODS[config["method"]](n, rng=values, **call_args(config)))
  if config.get("anomaly_rate"):
    pool = config["anomaly_values"]
    hits = np.flatnonzero(anomaly_mask.random(n) < config["anomaly_rate"])
    for i, j in zip(hits.tolist(), pick.choice(len(pool), size=len(hits)).tolist()): out[i] = pool[j]
  if config.get("null_rate"):
    for i in np.flatnonzero(null_mask.random(n) < config["null_rate"]).tolist(): out[i] = None
  return out


def frame(seed: int, key: str, n: int, config: dict) -> dict:
  """The output columns of one spec entry, by name: a correlated method's `cols` split its values stream's tuple."""
  cols = config.get("cols")
  if not cols: return {key: column(seed, key, n, config)}
  out = METHODS[config["method"]](n, rng=streams(seed, key)[0], **call_args(config))
  return {c: _pylist(v) for c, v in zip(cols, out)}
