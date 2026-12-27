# rand-engine

Synthetic test data from one Python dict that describes each column: millions of rows in seconds, in batch or as a stream.

You get a pandas DataFrame, related tables whose foreign keys match, files or a stream of records. The same seed gives the same rows.

Not for: copying or masking real data, numbers that depend on each other (such as a price that follows a quantity), or reading values from a database.

[![PyPI](https://img.shields.io/pypi/v/rand-engine)](https://pypi.org/project/rand-engine/)
[![Python](https://img.shields.io/pypi/pyversions/rand-engine)](https://pypi.org/project/rand-engine/)
[![License](https://img.shields.io/pypi/l/rand-engine)](https://github.com/marcoaureliomenezes/rand_engine/blob/master/LICENSE)
[![Tests](https://img.shields.io/github/actions/workflow/status/marcoaureliomenezes/rand_engine/test_on_push.yml)](https://github.com/marcoaureliomenezes/rand_engine/actions)

```bash
pip install rand-engine
pip install "rand-engine[faker]"  # optional: Faker pools
```

## One dict in, one DataFrame out

The examples on this page build on each other: run them in order.

That dict is called a RandSpec. It maps each column to a `method` and its parameters; the seed makes it reproducible.

```python
from rand_engine import DataGenerator

spec = {
    "order_id": {"method": "pk", "start": 1},
    "amount":   {"method": "float", "min": 5, "max": 200, "null_rate": 0.05},
    "status":   {"method": "weighted_choice", "weights": {"paid": 9, "refunded": 1}},
    "day":      {"method": "date_text", "start": "2024-01-01", "end": "2024-12-31"},
}
df = DataGenerator(spec, seed=42).size(1_000_000).get_df()
print(df.head(3))
print(len(df), "rows,", int(df["amount"].isna().sum()), "null amounts")
```
```text
   order_id  amount    status         day
0         1  115.43      paid  2024-02-01
1         2  112.55      paid  2024-10-07
2         3  155.24  refunded  2024-08-04
1000000 rows, 49750 null amounts
```

## Related tables: every order points at a real customer

```python
dataset = {"tables": {
    "customers": {"rows": 1_000, "columns": {"customer_id": {"method": "pk", "start": 1, "format": "C-{:04d}"}}},
    "orders": {"rows": 5_000, "columns": {
        "order_id":    {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id"},
    }},
}}
customers = DataGenerator.from_dataset(dataset, "customers", seed=1).get_df()
orders = DataGenerator.from_dataset(dataset, "orders", seed=1).get_df()
print(orders.head(3))
print("orphans:", int((~orders["customer_id"].isin(customers["customer_id"])).sum()))
```
```text
   order_id customer_id
0         1      C-0781
1         2      C-0545
2         3      C-0136
orphans: 0
```

## An event stream, ready for Kafka

```python
import json
from itertools import islice

events = DataGenerator({
    "event_id": {"method": "pk", "start": 1},
    "kind":     {"method": "choice", "values": ["click", "view", "buy"]},
    "amount":   {"method": "float", "min": 1, "max": 300},
}, seed=7).size(100).stream_dict(min_throughput=500, max_throughput=1000)
for event in islice(events, 3):
    event.pop("timestamp_created")  # wall-clock field added by stream_dict
    print(json.dumps(event))        # or producer.send("events", json.dumps(event).encode())
```
```text
{"event_id": 1, "kind": "click", "amount": 214.26}
{"event_id": 2, "kind": "click", "amount": 101.15}
{"event_id": 3, "kind": "view", "amount": 271.0}
```

## Which tool?

| Tool | Reach for it when | You get |
|---|---|---|
| **rand-engine** | you need test data for pipelines from one spec: DataFrames, files, streams and related tables | pandas or Spark DataFrames, Parquet, CSV and JSON files, dict streams, `pk`/`fk` keys |
| [Faker](https://github.com/joke2k/faker) | you need fake values such as names, addresses and text, to fill a database or stress test | one value per `fake.<kind>()` call; use both with `pip install "rand-engine[faker]"` |
| [Mimesis](https://github.com/lk-geimfari/mimesis) | you need fake but realistic values in several languages | 47 locales, schema-based generators, related data with foreign keys |
| [dbldatagen](https://github.com/databrickslabs/dbldatagen) | your data is made with Spark in the Databricks environment | Spark DataFrames from a code specification; repeatable multi-table data with consistent primary and foreign keys |

When another tool is the better choice: [Why rand-engine](https://marcoaureliomenezes.github.io/rand_engine/why/).

## Get-started starters

`rand-engine list` prints six starters. Five are runnable examples: `rand-engine get-started <slug>` writes `<slug>-example.py` (also `python -m rand_engine get-started <slug>`, with `--out DIR` to choose the folder).

- `test-data`: a DataFrame for pipeline tests with `null_rate` and `anomaly_rate`.
- `lake`: `pk`/`fk` related tables written to a Parquet lake.
- `kafka`: an event stream for Kafka, JSON lines to stdout by default.
- `databricks`: a Spark/Databricks notebook on native `SparkGenerator`.
- `faker`: Faker pools sampled through `RandSpecs.faker_pool`.

The optional `agent` starter writes `AGENTS.md` with package-use context for an existing project:

```bash
rand-engine get-started agent --out PROJECT
```

It begins in 0.8.0 and does not overwrite an existing `PROJECT/AGENTS.md`; review and merge it with the project's own instructions.

## Generate files from a JSON document

`rand-engine generate dataset.json --out DIR` writes one file per table of a JSON dataset, or one file of a column map with `--rows N`; `--format parquet|csv|json` and `--seed` are optional. `rand-engine benchmark --max-memory 1GB` times this machine's Parquet, CSV and JSON writes under the memory budget. The [getting-started page](https://marcoaureliomenezes.github.io/rand_engine/getting-started/#generate-files-from-a-json-document) has an example, the rules for existing files and the exit codes.

## Documentation and support

Full guides and the method reference live on the [docs site](https://marcoaureliomenezes.github.io/rand_engine/). Start with [compatibility, migration and recovery](https://marcoaureliomenezes.github.io/rand_engine/compatibility/) when choosing Python or Spark, read [what 1.0 keeps](https://marcoaureliomenezes.github.io/rand_engine/stability/), and use the [rand-engine skill](https://github.com/marcoaureliomenezes/rand_engine/blob/master/skills/rand-engine/SKILL.md) or the Agent context starter for an AI agent.

Contributions use [CONTRIBUTING.md](https://github.com/marcoaureliomenezes/rand_engine/blob/master/CONTRIBUTING.md); questions and ordinary bugs belong in [GitHub Issues](https://github.com/marcoaureliomenezes/rand_engine/issues). Potential vulnerabilities use the private route in [SECURITY.md](https://github.com/marcoaureliomenezes/rand_engine/blob/master/SECURITY.md).
