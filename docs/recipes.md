---
description: Runnable recipes for Faker pools, specs from an Arrow schema, spec factories, a record stream, a Parquet lake, related tables, S3 and a database.
---
# Recipes

Short, runnable patterns. Every `python` block runs in CI, in order, in one namespace.
The examples on this page build on each other: run them in order.

## Faker pools

`RandSpecs.faker_pool` draws a pool of values from Faker once and returns a `choice` spec.
Install the optional extra first: `pip install "rand-engine[faker]"`. It accepts a Faker provider
such as `name` or `email`, a locale (default `en_US`), a positive `pool_size` (default 100), and
an optional seed. The seed fixes the materialized pool, then NumPy samples that pool for every row.
Invalid pool sizes, unavailable Faker, unsupported locales/providers, provider failures and
non-scalar provider values raise `RandEngineError`.

```python
from rand_engine import DataGenerator, RandSpecs

name_spec = RandSpecs.faker_pool("name", locale="pt_BR", pool_size=500, seed=0)
people = DataGenerator({
    "name": name_spec,
    "email": RandSpecs.faker_pool("email", pool_size=500, seed=0),
}, seed=1).size(2_000).get_df()
assert people["name"].isin(name_spec["values"]).all()

from rand_engine import RandEngineError

try:
    RandSpecs.faker_pool("name", pool_size=0)
except RandEngineError:
    pass
else:
    raise AssertionError("expected positive pool_size")
```

## Spec from an Arrow schema

`RandSpecs.from_schema` turns a `pyarrow` schema into a validated RandSpec:

| Arrow type | RandSpec method | Column you get |
| --- | --- | --- |
| `bool` | `boolean`, `true_rate` 0.5 | `bool` |
| any integer | `integer`, 0 to 100, with the field's `int_type` | the same integer type |
| `float16`, `float32`, `float64` | `float`, 0 to 1, 2 decimals | `float64` |
| `string`, `large_string` | `uuid4` | `string[pyarrow]` |
| `date32`, `date64` | `date`, 2000-01-01 to 2030-12-31 | `date32[day][pyarrow]` |
| `timestamp`, any unit and time zone | `timestamp`, the same range | `timestamp[us, tz=UTC][pyarrow]` |
| `decimal32`, `decimal64`, `decimal128` of scale 0 to 18 | `decimal`, the same scale, from 0 to 1000 or the field's largest value (counted to 15 digits), whichever is smaller | `decimal128[pyarrow]` |
| `null` | `constant` with `None` | `object` |

A nullable field gets the same method: no `null_rate` is added.

For an override, its parameters merge into the default recipe. An override containing `method` replaces
the whole field recipe. The builder refuses non-schemas, unknown fields, duplicate schema names,
non-dict overrides, unsupported Arrow families without a complete `method` replacement, and any
resulting invalid RandSpec with `SpecValidationError`.

```python
import pyarrow as pa
from rand_engine import SpecValidationError

schema = pa.schema([
    ("active", pa.bool_()), ("id", pa.int64()), ("score", pa.float64()),
    ("label", pa.string()), ("note", pa.large_string()), ("day", pa.date32()),
    ("at", pa.timestamp("s")), ("missing", pa.null()),
])
spec = RandSpecs.from_schema(schema, overrides={
    "score": {"min": 0, "max": 10},
    "label": {"method": "choice", "values": ["trial", "paid"]},
})
df = DataGenerator(spec, seed=1).size(500).get_df()
assert list(spec) == list(schema.names) and df["score"].between(0, 10).all()
assert spec["label"] == {"method": "choice", "values": ["trial", "paid"]}

try:
    RandSpecs.from_schema(pa.schema([("amount", pa.binary())]))
except SpecValidationError:
    pass
else:
    raise AssertionError("expected unsupported Arrow type")

try:
    RandSpecs.from_schema(pa.schema([("id", pa.int32())]), overrides={"missing": {}})
except SpecValidationError:
    pass
else:
    raise AssertionError("expected unknown override")

```

## Ready-made specifications

`RandSpecs` is the top-level alias for `CommonRandSpecs`: its ten factories work with both
`DataGenerator` and `SparkGenerator`. `AdvancedRandSpecs` has ten factories for `DataGenerator`
only; they demonstrate correlated and template methods. Use the factory pages as a compact inventory,
then run a returned spec with the generator that family supports.

::: rand_engine.examples.common_rand_specs.CommonRandSpecs

::: rand_engine.examples.advanced_rand_specs.AdvancedRandSpecs

## Kafka or any queue

`stream_dict` yields Python record dicts; send them with your client. Pass a rate in records per
second to bound it.

```python
import json
from itertools import islice

events = DataGenerator({
    "event_id": {"method": "pk", "start": 1},
    "kind": {"method": "choice", "values": ["click", "view"]},
}, seed=1).size(100)

records = [json.dumps(r).encode() for r in islice(events.stream_dict(min_throughput=500, max_throughput=1000), 20)]
assert json.loads(records[0])["event_id"] == 1
```

With `kafka-python` (not a test dependency, so this block is not executed):

```python no-run
from kafka import KafkaProducer

producer = KafkaProducer(bootstrap_servers="localhost:9092")
for record in events.stream_dict(min_throughput=10, max_throughput=50):
    producer.send("events", json.dumps(record).encode())
```

## Parquet lake

One folder per partition value, several files each.

```python
import pandas as pd

for day in ["2024-01-01", "2024-01-02"]:
    sales = DataGenerator({
        "sale_id": {"method": "pk", "start": 1, "format": day.replace("-", "") + "{:06d}"},
        "amount": {"method": "float", "min": 1, "max": 500},
    }, seed=int(day[-2:])).size(1_000)
    sales.write.format("parquet").options(numFiles=2, compression="zstd").save(f"lake/sales/day={day}")

lake = pd.read_parquet("lake/sales")
assert len(lake) == 2_000 and lake["sale_id"].is_unique
```

## Related tables

Declare the tables in one dataset and point each `fk` at a parent column with `references: "table.column"`; see [keys.md](keys.md).

```python
dataset = {"tables": {
    "customers": {"rows": 500, "columns": {"customer_id": {"method": "pk", "start": 1, "format": "C{:05d}"}}},
    "orders": {"rows": 2_000, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id", "skew": 1.0},
    }},
    "items": {"rows": 3_000, "columns": {
        "order_id": {"method": "fk", "references": "orders.order_id"},
        "qty": {"method": "integer", "min": 1, "max": 5},
    }},
}}

customers = DataGenerator.from_dataset(dataset, "customers", seed=1).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=1).get_df()
items = DataGenerator.from_dataset(dataset, "items", seed=1).get_df()

assert orders.merge(customers, on="customer_id").shape[0] == 2_000
assert items.merge(orders, on="order_id").shape[0] == 3_000
```

## Orphan keys

To test that a pipeline catches a child row with no parent, break a share of the keys on the child table.
An `fk` refuses `anomaly_rate`, so use a `transformers()` function. Keep the column's type: here an int key
turns negative, and no parent key is negative because `start` is 1.

```python
import numpy as np

from rand_engine import DataGenerator

shop = {"tables": {
    "buyers": {"rows": 500, "columns": {"buyer_id": {"method": "pk", "start": 1}}},
    "purchases": {"rows": 2_000, "columns": {"buyer_id": {"method": "fk", "references": "buyers.buyer_id"}}},
}}


def orphans(share, seed):
    rng = np.random.default_rng(seed)

    def break_keys(df):
        broken = rng.random(len(df)) < share
        df.loc[broken, "buyer_id"] = -df.loc[broken, "buyer_id"]
        return df

    return break_keys


buyers = DataGenerator.from_dataset(shop, "buyers", seed=1).get_df()
purchases = DataGenerator.from_dataset(shop, "purchases", seed=1).transformers([orphans(0.05, seed=7)]).get_df()

orphan = ~purchases["buyer_id"].isin(buyers["buyer_id"])
print(orphan.sum(), purchases["buyer_id"].dtype)
```

```text
93 int64
```

The share is a chance for each row, so 0.05 gives about 5% of the rows, not exactly 100 of 2,000.
The same two seeds break the same rows in every run. A second `get_df` on the same generator goes on and
breaks other rows. If the key is text, write a text value no parent has, such as `"orphan-" + key`. Do not
put text in an int column: the column changes type.

## IPv4 and hex text

`compose` joins parts into text. Each `x` of `pattern` takes one part. Every other character is kept.

```python
octet = {"method": "integer", "min": 0, "max": 255}
hex_pair = {"method": "choice", "values": [f"{i:02x}" for i in range(256)]}

hosts = DataGenerator({
    "ip": {"method": "compose", "pattern": "192.0.2.x", "parts": [octet]},
    "mac": {"method": "compose", "pattern": "02:x:x:x:x:x", "parts": [hex_pair] * 5},
}, seed=1).size(3).get_df()
print(hosts.to_string(index=False))
```

```text
         ip               mac
192.0.2.235 02:e2:43:ad:4e:4c
 192.0.2.60 02:96:35:0a:fe:87
 192.0.2.77 02:b9:47:37:36:ea
```

## S3 or other object storage

Write the Parquet file in memory, then hand the bytes to your own S3 client. `upload` takes any object with a
`put_object` method, such as a `boto3` S3 client. rand-engine does not install one. Here a small class stands in
for it:

```python
from io import BytesIO

import pandas as pd
from rand_engine import DataGenerator


def upload(client, bucket, key, spec, rows):
    buffer = BytesIO()
    DataGenerator(spec, seed=1).size(rows).get_df().to_parquet(buffer)
    client.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())


class RecordingClient:
    def put_object(self, **request):
        self.request = request


client = RecordingClient()
upload(client, "my-bucket", "sales/part-1.parquet",
       {"sale_id": {"method": "pk", "start": 1}, "amount": {"method": "float", "min": 1, "max": 500}}, 1_000)
assert len(pd.read_parquet(BytesIO(client.request["Body"]))) == 1_000
```

## A database

Python's own `sqlite3` is enough. Load a whole frame with `to_sql`, or insert records one by one from
`stream_dict`:

```python
import sqlite3
from itertools import islice

from rand_engine import DataGenerator

db = sqlite3.connect(":memory:")  # or a file path, to keep the data

orders = DataGenerator({
    "order_id": {"method": "pk", "start": 1},
    "amount": {"method": "float", "min": 5, "max": 200},
}, seed=1).size(1_000).get_df()
orders.to_sql("orders", db, index=False)
assert db.execute("select count(*) from orders").fetchone()[0] == 1_000

events = DataGenerator({
    "event_id": {"method": "pk", "start": 1},
    "kind": {"method": "choice", "values": ["click", "view"]},
}, seed=1).size(10)
db.execute("create table events (event_id integer, kind text)")
db.executemany("insert into events values (:event_id, :kind)", islice(events.stream_dict(), 25))
db.commit()
assert db.execute("select count(*) from events").fetchone()[0] == 25
db.close()
```
