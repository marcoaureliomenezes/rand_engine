---
description: Four realistic specs written out in full, each run in CI and followed by the first rows it prints.
---
# Gallery

Copy a block, change the column names and run it. The text under each block is what it prints.

## Orders

A key with a text format, a status with weights and a date in a range.

```python
from rand_engine import DataGenerator

spec = {
    "order_id": {"method": "pk", "start": 1, "format": "ORD-{:05d}"},
    "status": {"method": "weighted_choice", "weights": {"paid": 80, "pending": 15, "refunded": 5}},
    "amount": {"method": "float", "min": 5, "max": 500},
    "ordered_on": {"method": "date", "start": "2024-01-01", "end": "2024-12-31"},
}
df = DataGenerator(spec, seed=42).size(1_000).get_df()
print(df.head(3))
```

```text
    order_id   status  amount  ordered_on
0  ORD-00001  pending  285.32  2024-07-06
1  ORD-00002     paid  278.02  2024-06-22
2  ORD-00003     paid  386.37  2024-05-09
```

## User sign-ups

Some users leave a field empty: `null_rate` sets the share of rows with no value.

```python
from rand_engine import DataGenerator

spec = {
    "user_id": {"method": "pk", "start": 1000},
    "plan": {"method": "choice", "values": ["free", "pro", "team"]},
    "age": {"method": "integer", "min": 18, "max": 80, "null_rate": 0.2},
    "referrer": {"method": "choice", "values": ["ad", "friend", "search"], "null_rate": 0.5},
}
df = DataGenerator(spec, seed=7).size(1_000).get_df()
print(df.head(3))
```

```text
   user_id  plan  age referrer
0     1000  free   27       ad
1     1001  free   57   friend
2     1002  team   60     <NA>
```

## Sensor readings

`normal` draws values around a mean; `timestamp` gives instants in UTC.

```python
from rand_engine import DataGenerator

spec = {
    "sensor": {"method": "choice", "values": ["north", "south"]},
    "read_at": {"method": "timestamp", "start": "2024-03-01", "end": "2024-03-02"},
    "celsius": {"method": "normal", "mean": 22.0, "std": 1.5},
    "online": {"method": "boolean", "true_rate": 0.98},
}
df = DataGenerator(spec, seed=3).size(1_000).get_df()
print(df.head(3))
```

```text
  sensor                    read_at  celsius  online
0  north  2024-03-01 10:43:03+00:00    21.83    True
1  north  2024-03-01 12:32:14+00:00    25.18    True
2  south  2024-03-01 16:44:48+00:00    22.06    True
```

## Two related tables

A dataset declares each table. `fk` picks a `pk` value of the parent table, so every order has a customer.

```python
from rand_engine import DataGenerator

dataset = {"tables": {
    "customers": {"rows": 100, "columns": {
        "customer_id": {"method": "pk", "start": 1},
        "city": {"method": "choice", "values": ["Lisbon", "Porto", "Braga"]},
    }},
    "orders": {"rows": 500, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id"},
        "total": {"method": "decimal", "min": 1, "max": 200},
    }},
}}
customers = DataGenerator.from_dataset(dataset, "customers", seed=1).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=1).get_df()
print(customers.head(3))
print(orders.head(3))
```

```text
   customer_id    city
0            1  Lisbon
1            2   Porto
2            3   Porto
   order_id  customer_id   total
0         1           68   83.36
1         2           99   83.68
2         3           64  179.00
```

Next: [every method](methods.md), and how to [write files](writing-files.md).
