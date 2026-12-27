---
description: Design model covering RandSpec as a plain dict, a NumPy core with optional Spark, sink-agnostic output, Faker through pools, seeds and stateless keys.
---
# Explanation

## The RandSpec model

A RandSpec is a plain dict: each column names a `method` and its parameters. The library validates it, never mutates it, and a spec that validates generates.

## NumPy core, Spark supported

`DataGenerator` is Python, NumPy and pandas alone. `SparkGenerator` runs the same idea natively on Spark, but Spark is never the center and never required. For measured speed see [Benchmarks](BENCHMARKS.md).

## Sink-agnostic output

The generator produces frames and record streams; where they go is yours: Kafka and other queues, a data lake or object storage, files, a database, Spark.

## Faker on top, through pools

`RandSpecs.faker_pool` asks Faker for a small pool of values once, and rand-engine then draws the rows from that
pool. Faker is optional. See [Faker pools](recipes.md#faker-pools).

```python
from rand_engine import DataGenerator

names = ["Ana", "Bruno", "Carla"]
df = DataGenerator({"name": {"method": "choice", "values": names}}, seed=1).size(100).get_df()
assert df["name"].isin(names).all()
```

## Seeds and reproducibility

Each generator owns its NumPy `Generator`, so the same spec, seed and size give the same frame and the global NumPy state is never touched.

## Keys without state

`pk` and `fk` values are computed, not stored, so related tables match across batches, streams, processes and
Spark. See [Keys](keys.md).

## Output choices

The built-in batch writer handles CSV, JSON, Parquet and a bounded SQLite table sink. SQLite is
output-only: it quotes spec-supplied identifiers and parameter-binds values; generation never
uses database state or lookup SQL. `stream_dict` yields one Python
dict per row.
