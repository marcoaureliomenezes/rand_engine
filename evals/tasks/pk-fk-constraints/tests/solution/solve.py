from rand_engine import DataGenerator

dataset = {"tables": {
    "customers": {"rows": 1000, "columns": {"customer_id": {"method": "pk", "start": 1}}},
    "orders": {"rows": 5000, "columns": {
        "order_id": {"method": "pk", "start": 1},
        "customer_id": {"method": "fk", "references": "customers.customer_id"},
    }},
}}
DataGenerator.from_dataset(dataset, "customers", seed=1).get_df().to_parquet("customers.parquet")
DataGenerator.from_dataset(dataset, "orders", seed=2).get_df().to_parquet("orders.parquet")
