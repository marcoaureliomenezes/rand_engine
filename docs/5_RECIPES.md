---
description: Runnable recipes for Faker pools, specs from an Arrow schema, ready-made spec factories, a Kafka-style record stream, a Parquet lake and related tables.
---
# Recipes

Short, runnable patterns. Every `python` block runs in CI, in order, in one namespace.

## Faker pools

<!-- derived-from: generation-methods sha256:882f79034f7d -->
<!-- derived-from: templates-and-examples sha256:fa66c7f7252b -->

In one CI run (three samples, medians; [comparison](comparison.md)), Faker took 0.769 s for 100,000 dicts against rand-engine's 0.159 s; `RandSpecs.faker_pool` draws a pool once and returns a `choice` spec.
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

from rand_engine.validators.exceptions import RandEngineError

try:
    RandSpecs.faker_pool("name", pool_size=0)
except RandEngineError:
    pass
else:
    raise AssertionError("expected positive pool_size")
```

## Spec from an Arrow schema

<!-- derived-from: templates-and-examples sha256:fa66c7f7252b -->

`RandSpecs.from_schema` maps Arrow metadata to a validated RandSpec. Boolean fields become
`boolean(true_rate=0.5)`; integer fields become `integer(min=0, max=min(100, type maximum),
int_type=<Arrow type>)`; floating fields become `float(0..1, decimals=2)`; string and large-string
fields become `uuid4`, a `string[pyarrow]` column; date fields become `date(2000-01-01..2030-12-31)`, a `date32[day][pyarrow]`
column; timestamp fields of any unit and timezone become `timestamp` over the same range, a `timestamp[us, tz=UTC][pyarrow]`
column; `decimal32`, `decimal64` and `decimal128` fields of scale 0 to 18 become `decimal` of the same scale, a
`decimal128[pyarrow]` column, from 0 to the smaller of 1000 and the largest value of the field's precision (counted up to
15 digits); and null fields
become `constant(None)`, an `object` column. Nullable fields retain
the same recipe: Arrow nullability does not add a RandSpec modifier.

For an override, its parameters merge into the default recipe. An override containing `method` replaces
the whole field recipe. The builder refuses non-schemas, unknown fields, duplicate schema names,
non-dict overrides, unsupported Arrow families without a complete `method` replacement, and any
resulting invalid RandSpec with `SpecValidationError`.

```python
import pyarrow as pa
from rand_engine.validators.exceptions import SpecValidationError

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

<!-- derived-from: data-generator sha256:59bf93827df7 -->

`stream_dict` yields Python record dicts; send them with your client. Pass a rate in records per
second to bound it.
After normalization, every microbatch uses pandas records so its public Python representation is
retained.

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

<!-- derived-from: writers-and-streaming sha256:a1bf2326d735 -->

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

<!-- derived-from: pk-fk-constraints sha256:ab5a08f95c80 -->

Declare the tables in one dataset and point each `fk` at a parent column with `references: "table.column"`; see [4_CONSTRAINTS.md](4_CONSTRAINTS.md).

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
