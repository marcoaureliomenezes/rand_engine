---
description: When rand-engine fits a job, and when Faker, Mimesis, DuckDB or dbldatagen is the better choice.
---
# Why rand-engine

rand-engine builds test data from one Python dict. You name each column and say how to fill it:

```python
from rand_engine import DataGenerator

spec = {"id": {"method": "pk", "start": 1}, "amount": {"method": "float", "min": 5, "max": 200}}
df = DataGenerator(spec, seed=42).size(1_000).get_df()
```

It fits when you need:

- a pandas DataFrame, Parquet, CSV or JSON files, or an endless stream of records;
- related tables in which every foreign key points at a real row;
- the same rows again from the same spec, seed and size;
- most of the same methods on a Spark session you already have.

## When another tool is the better choice

- **[Faker](https://faker.readthedocs.io/en/stable/)**: you want values that look real, such as names, addresses and text. For many rows, rand-engine can [draw from a pool of Faker values](recipes.md#faker-pools).
- **[Mimesis](https://github.com/lk-geimfari/mimesis)**: you want realistic values in many languages.
- **[DuckDB](https://duckdb.org/)**: you already work in SQL and want the data inside a database. On the [benchmark page](benchmark.md), DuckDB is quicker than rand-engine for JSON Lines and records at 1,000,000 and 10,000,000 rows, and for Parquet at 1,000,000 and 100,000,000 rows. rand-engine is quicker than DuckDB for CSV at every size measured, and for Parquet at 10,000,000 rows. Measure your own case.
- **[dbldatagen](https://github.com/databrickslabs/dbldatagen)**: your data is made with Spark on Databricks. On Spark it [was measured faster](spark-generator.md). See its [API reference](https://databrickslabs.github.io/dbldatagen/public_docs/reference/api/dbldatagen.data_generator.html).

To compare the tools side by side, see the [which-tool table](index.md#which-tool). For measured speed, see [Benchmarks](benchmark.md).
