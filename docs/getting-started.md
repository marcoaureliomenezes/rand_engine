---
description: Install rand-engine, run a first seeded DataFrame, scaffold one of six CLI starters, and choose the tutorial or guide for each use case.
---
# Getting started

## Install

```bash
pip install rand-engine
pip install "rand-engine[faker]"  # only for Faker pools
```

## Thirty seconds

A spec maps each column to a `method` and its parameters; the seed makes the frame reproducible.

```python
from rand_engine import DataGenerator

spec = {
    "user_id": {"method": "digit_string", "length": 8},
    "age": {"method": "integer", "min": 18, "max": 80},
    "plan": {"method": "weighted_choice", "weights": {"free": 8, "pro": 2}},
}

df = DataGenerator(spec, seed=42).size(1_000).get_df()
df.to_parquet("users.parquet")
assert df.shape == (1_000, 3) and df["age"].between(18, 80).all()
```

## Scaffold an example

```bash
rand-engine list
rand-engine get-started lake
```

`list` prints six starters. Five write runnable scripts into the current directory; run the written file from that directory. `--out DIR` writes to a directory of your choice.

| Use case | Command | File | Run | Prerequisite | Outcome | Guide |
| --- | --- | --- | --- | --- | --- | --- |
| Pipeline test data (`test-data`) | `rand-engine get-started test-data` | `test-data-example.py` | `python test-data-example.py` | `rand-engine` | A 1,000-row DataFrame with null and anomaly counts | [Tutorial](tutorials/test-data.md) |
| Related Parquet tables (`lake`) | `rand-engine get-started lake` | `lake-example.py` | `python lake-example.py` | `rand-engine` | Parquet customer and order tables under `lake/`, read back and joined | [Tutorial](tutorials/lake.md) |
| Kafka or another queue (`kafka`) | `rand-engine get-started kafka` | `kafka-example.py` | `python kafka-example.py` | `rand-engine`; `kafka-python` only to enable the producer | 100 JSON event lines on stdout; the optional producer sends to a configured broker | [Tutorial](tutorials/kafka.md) |
| Spark or Databricks (`databricks`) | `rand-engine get-started databricks` | `databricks-example.py` | `python databricks-example.py` | A Databricks runtime, or PySpark and Java | A native Spark DataFrame is shown with its schema | [Tutorial](tutorials/databricks.md) |
| Faker pools (`faker`) | `rand-engine get-started faker` | `faker-example.py` | `python faker-example.py` | `rand-engine[faker]` | A 10,000-row DataFrame sampled from reproducible name, email and city pools | [Tutorial](tutorials/faker.md) |

## Generate files from a JSON document

`rand-engine generate` writes the files of a JSON document without code. Save this dataset as `dataset.json`:

```json
{"tables": {
  "customers": {"rows": 3, "columns": {
    "customer_id": {"method": "pk", "start": 1},
    "city": {"method": "choice", "values": ["Rio", "Recife"]}}},
  "orders": {"rows": 5, "columns": {
    "order_id": {"method": "pk", "start": 1},
    "customer_id": {"method": "fk", "references": "customers.customer_id"}}}}}
```

Then run:

```bash
rand-engine generate dataset.json --out out --seed 7
```

```text
out/customers.parquet
out/orders.parquet
```

- The document is a dataset (`{"tables": ...}`) or a column map.
- A dataset writes one file per table, named `<table>.<format>`. It declares its rows, so `--rows` is refused.
  The two `--rows` messages are in [Move from 0.8 to 1.0](compatibility.md#move-from-08-to-10).
- A column map writes one file, named after the document. It needs `--rows N`.
- The file name of a column map is its table name. It takes only ASCII letters, digits, `_` and `-`, and no
  Windows device name. A file named `bad name.json` exits 1 and prints this on stderr:

    ```text
    out_of_domain at tables.bad name: a table name is ASCII letters, digits, _ and -, and no device name Fix: rename the table with only ASCII letters, digits, _ and -
    ```

- `--out DIR` is required and is created if missing. `--format` is `parquet` (the default), `csv` or `json`. The same `--seed` writes the same files.
- A same-named file is replaced and nothing is deleted. With `--format json` and `--out` set to the document's own folder, a column map named `spec.json` is replaced by its output, so write to another folder.
- The document is a UTF-8 JSON file, and the written files are UTF-8.
- The exit status is 0 on success. It is 1 for a refused document, which prints its validation records on stderr, and for an unreadable or non-JSON file, which prints one `error:` line. It is 2 for a usage error.

## Agent context

The sixth starter is an optional project context for an agent that uses rand-engine. It is not a runnable tutorial:

```bash
rand-engine get-started agent --out PROJECT
```

It writes only `PROJECT/AGENTS.md`. This starter begins in 0.8.0. Existing project instructions are preserved: review both files and merge the package-use context into the project's own rules.

Choose [Writing files](writing-files.md) for a direct file writer, [Keys](keys.md) for
related tables, and [Recipes](recipes.md) for the runnable Kafka-or-queue and Parquet patterns.
For Python, Spark, migration and recovery boundaries, read [Compatibility](compatibility.md).
