import rand_engine
from rand_engine import DataGenerator

with open("version.txt", "w", encoding="utf-8") as f:
    f.write(rand_engine.__version__ + "\n")

spec = {
    "id": {"method": "integer", "min": 1, "max": 100000},
    "score": {"method": "float", "min": 0, "max": 1, "decimals": 3},
}
df = DataGenerator(spec, seed=42).size(100).get_df()
df.to_parquet("people.parquet")
