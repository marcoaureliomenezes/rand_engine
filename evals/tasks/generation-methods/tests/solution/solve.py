from rand_engine import DataGenerator

spec = {
    "product_id": {"method": "pk", "style": "sequence", "start": 1},
    "views": {"method": "zipf", "exponent": 1.5},
}
DataGenerator(spec, seed=42).size(5000).get_df().to_csv("product_views.csv", index=False)
