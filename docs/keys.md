---
description: Stateless pk and fk keys in a dataset, pk parameters, fk with skew, born_before event-time eligibility, row-index continuation.
---
# Keys — related tables with `pk` and `fk`

The examples on this page build on each other: run them in order.

Relations live in a dataset: one document of tables, each with its `rows` and its `columns`.
A `pk` value is a pure function of its parameters and the row index. An `fk` value names a `pk`
column of another table (`references`) and is drawn from that column's values by the child table's own stream.
Nothing is stored between generators: each table rebuilds its parents' keys from the dataset document.

```python
from rand_engine import DataGenerator

dataset = {"tables": {
    "customers": {"rows": 1_000, "columns": {
        "customer_id": {"method": "pk", "start": 1},
        "city": {"method": "choice", "values": ["Rio", "Recife"]},
    }},
    "orders": {"rows": 2_000, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id"},
    }},
}}

customers = DataGenerator.from_dataset(dataset, "customers", seed=1).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=1).get_df()

assert customers["customer_id"].is_unique
assert orders["customer_id"].isin(customers["customer_id"]).all()
```

One seed for the whole dataset gives each table its own stream: two tables with the same random column
spec and the same `seed` draw different values.

## `pk`

| kwarg | Default | Meaning |
|---|---|---|
| `style` | `"sequence"` | `"sequence"`: `start + i * step`; `"permuted"`: `start` + a bijection of `i` over `[0, domain)` |
| `start` | `0` | first value / offset |
| `step` | `1` | `sequence` only; never `0` |
| `domain` | — | `permuted` only, required, in `[1, 2**62]`; row indices must stay below it |
| `key` | `0` | `permuted` only; another `key` gives another order |
| `format` | — | renders each value with `str.format`; exactly one integer field, e.g. `"C-{:06d}"` |

`i` is the row index. Both styles are unique by construction, and neither depends on the seed.

```python
spec = {
    "seq": {"method": "pk", "start": 100, "step": 10},
    "shuffled": {"method": "pk", "style": "permuted", "domain": 1_000, "key": 7},
    "code": {"method": "pk", "start": 1, "format": "C-{:06d}"},
}
df = DataGenerator(spec, seed=1).size(1_000).get_df()
assert df["seq"].tolist()[:3] == [100, 110, 120]
assert sorted(df["shuffled"]) == list(range(1_000))
assert df["code"].iloc[0] == "C-000001"
assert DataGenerator(spec, seed=99).size(1_000).get_df().equals(df)
```

### UUID keys

A `uuid4` column cannot be a parent: an `fk` follows only a `pk`. For keys that look like UUIDs, give a
permuted `pk` a `format` with a fixed head and 12 hex digits at the end:

```python
uuid_key = {"method": "pk", "style": "permuted", "domain": 2**48, "format": "9f1c2b7e-5d3a-4c11-8e42-{:012x}"}
uuid_dataset = {"tables": {
    "accounts": {"rows": 1_000, "columns": {"account_id": uuid_key}},
    "payments": {"rows": 2_000, "columns": {"account_id": {"method": "fk", "references": "accounts.account_id"}}},
}}
accounts = DataGenerator.from_dataset(uuid_dataset, "accounts", seed=1).get_df()
payments = DataGenerator.from_dataset(uuid_dataset, "payments", seed=1).get_df()

assert accounts["account_id"].is_unique and payments["account_id"].isin(accounts["account_id"]).all()
print("\n".join(accounts["account_id"].head(3)))
```

```text
9f1c2b7e-5d3a-4c11-8e42-6c532bb5793a
9f1c2b7e-5d3a-4c11-8e42-f2998668438b
9f1c2b7e-5d3a-4c11-8e42-d20af363b668
```

Each key is unique and reads as a version 4 UUID. It is not a random UUID: the first four groups are the
same in every key, and only the last one changes. A version 4 parser accepts it because the third group
starts with `4` and the fourth with `8`, so keep those two when you change the head. Two `pk` columns with
the same `format`, `domain` and `key` hold the same keys: give each table its own head.

## `fk`

| kwarg | Meaning |
|---|---|
| `references` | `"table.column"`: a `pk` column of a table of the same dataset; every value of the child column is one of its values |
| `skew` | `0` (default): uniform; `> 0`: Zipf with exponent `skew`, the hot parents scattered rather than the first rows |
| `born_before` | optional event-time mapping, see below |

The child names no parent size: the parent table's `rows` decide how many parents exist, so every child
value sits in its parent's `pk` values by construction. A `references` that names no `pk` column of the
dataset is refused with `key_rule` at the `references` path.

An fk column given to `DataGenerator(...)` or `SparkGenerator(...)` directly is refused with `key_rule`,
and its fix names `from_dataset`: an fk exists only in a table built by `from_dataset`.

A table built by `from_dataset` yields exactly its `rows`; `size(...)` on it is refused, since the dataset decides the row count.

```python
dataset = {"tables": {
    "products": {"rows": 200, "columns": {
        "product_id": {"method": "pk", "style": "permuted", "domain": 10_000, "format": "P{:05d}"},
    }},
    "sales": {"rows": 4_000, "columns": {
        "product_id": {"method": "fk", "references": "products.product_id", "skew": 1.2},
    }},
}}
products = DataGenerator.from_dataset(dataset, "products", seed=1).get_df()
sales = DataGenerator.from_dataset(dataset, "sales", seed=1).get_df()

assert sales["product_id"].isin(products["product_id"]).all()
top_share = sales["product_id"].value_counts().iloc[0] / len(sales)
assert top_share > 1 / 200 * 10  # a few parents take most of the rows
```

### Event-time eligibility

`born_before` is an optional FK mapping with exactly four fields: `parent_start`, `parent_rate`,
`child_start`, and `child_rate`. Each is a finite built-in `int` or `float` (never `bool`), and
the rates are positive. For child row `i`, every parent born at or before that child's event time
is eligible, inclusively. Eligibility only grows with the row index, so a table whose first child row has
no eligible parent is refused, and the exception depends on the engine. `DataGenerator.from_dataset`
raises `SpecValidationError` (a `RandEngineError`) when it builds the table. `SparkGenerator.from_dataset`
builds the table, and its `get_df` raises `RandEngineError` (not `SpecValidationError`). Both name the FK column.
The key calculation is stateless and supports exact large integer inputs.

```python
from rand_engine import RandEngineError

event_time_born_before = {
    "parent_start": 0,
    "parent_rate": 1.0,
    "child_start": 2,
    "child_rate": 1.0,
}
event_time_dataset = {"tables": {
    "customers": {"rows": 4, "columns": {"customer_id": {"method": "pk", "start": 1}}},
    "orders": {"rows": 4, "columns": {"customer_id": {
        "method": "fk", "references": "customers.customer_id", "born_before": event_time_born_before}}},
}}
event_time_parents = DataGenerator.from_dataset(event_time_dataset, "customers", seed=1).get_df()
event_time_orders = DataGenerator.from_dataset(event_time_dataset, "orders", seed=1).get_df()
try:
    DataGenerator.from_dataset({"tables": {
        "customers": {"rows": 4, "columns": {"customer_id": {"method": "pk", "start": 1}}},
        "orders": {"rows": 1, "columns": {"customer_id": {
            "method": "fk", "references": "customers.customer_id",
            "born_before": {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1}}}},
    }}, "orders", seed=2).get_df()
except RandEngineError as error:
    event_time_zero_eligible = "customer_id" in str(error)
else:
    event_time_zero_eligible = False
assert event_time_orders["customer_id"].isin(event_time_parents["customer_id"]).all()
```

## Streams and multi-file writes continue the row index

Each microbatch of `stream_dict`, `writeStream`, and each part of `write` with `numFiles` starts at
the row index where the previous one ended, so `pk` values never repeat across batches.

```python
from itertools import islice

stream = DataGenerator({"event_id": {"method": "pk", "start": 1}}, seed=1).size(10)
records = list(islice(stream.stream_dict(min_throughput=500, max_throughput=1000), 25))
assert [r["event_id"] for r in records] == list(range(1, 26))
```

## Spark

`SparkGenerator.from_dataset(spark, F, dataset, table, seed=None)` builds one table of a dataset on Spark, with the same
`pk` and `fk` rules as the pandas form. An explicit seed controls those keys only; ordinary Spark columns remain native and unseeded.
