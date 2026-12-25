---
description: Same-runner A/B timing table for each generation method and sink, with base and head columns, ratios and peak memory
---

# Speed benchmark (same-runner A/B)

head `c66ccc49c48abc8ba2c33b10da5fad07cca518ea` · base `46ce1b1508406b7f071d45f5ad0d7c606106d116` · Python 3.12.16 · NumPy 2.1.1 · GitHub Actions 1000043491

`weighted_choice`, `weighted_choice_map`: exempt from the base gate until the 1.0.0 tag
base rows 0/54
- `integers`: deleted in head
- `int_zfilled`: deleted in head
- `floats`: deleted in head
- `floats_normal`: deleted in head
- `distincts`: deleted in head
- `distincts_prop`: deleted in head
- `unix_timestamps`: deleted in head
- `booleans`: deleted in head
- `dates`: deleted in head
- `distincts_map`: deleted in head
- `distincts_multi_map`: deleted in head
- `distincts_map_prop`: deleted in head
- `complex_distincts`: deleted in head
- `integer`: added in head
- `digit_string`: added in head
- `float`: added in head
- `normal`: added in head
- `choice`: added in head
- `weighted_choice`: added in head
- `epoch_seconds`: added in head
- `boolean`: added in head
- `date_text`: added in head
- `date`: added in head
- `timestamp`: added in head
- `decimal`: added in head
- `choice_map`: added in head
- `choice_levels`: added in head
- `weighted_choice_map`: added in head
- `compose`: added in head
- `exponential`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `lognormal`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `poisson`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `zipf`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `constant`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `uuid4`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `pk`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `fk`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `csv`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `parquet`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `json`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'
- `stream_dict`: base raised ModuleNotFoundError: No module named 'rand_engine.validators.catalog'

| method / sink | rows | rows/µs | base s | head s | ratio (modifier: overhead ÷ unmodified column) | peak MiB |
|---|---|---|---|---|---|---|
| exponential | 1,000,000 | 109.826 | — | 0.008 | absent → recorded | 15.3 |
| lognormal | 1,000,000 | 51.358 | — | 0.019 | absent → recorded | 15.3 |
| poisson | 1,000,000 | 65.316 | — | 0.014 | absent → recorded | 31.5 |
| zipf | 1,000,000 | 71.539 | — | 0.013 | absent → recorded | 31.5 |
| constant | 1,000,000 | 292.970 | — | 0.003 | absent → recorded | 0.0 |
| uuid4 | 1,000,000 | 14.798 | — | 0.064 | absent → recorded | 83.9 |
| pk | 1,000,000 | 416.079 | — | 0.002 | absent → recorded | 15.3 |
| fk | 1,000,000 | 48.779 | — | 0.019 | absent → recorded | 38.2 |
| exponential | 10,000,000 | 120.968 | — | 0.079 | absent → recorded | 152.6 |
| lognormal | 10,000,000 | 52.386 | — | 0.189 | absent → recorded | 152.6 |
| poisson | 10,000,000 | 62.917 | — | 0.157 | absent → recorded | 314.7 |
| zipf | 10,000,000 | 58.446 | — | 0.169 | absent → recorded | 314.7 |
| constant | 10,000,000 | 195.734 | — | 0.049 | absent → recorded | 0.0 |
| uuid4 | 10,000,000 | 9.605 | — | 1.036 | absent → recorded | 839.2 |
| pk | 10,000,000 | 247.880 | — | 0.037 | absent → recorded | 152.6 |
| fk | 10,000,000 | 31.923 | — | 0.307 | absent → recorded | 381.5 |
| csv | 1,000,000 | 3.800 | — | 0.255 | absent → recorded | — |
| parquet | 1,000,000 | 2.852 | — | 0.344 | absent → recorded | — |
| json | 1,000,000 | 0.539 | — | 1.850 | absent → recorded | — |
| stream_dict | 1,000,000 | 0.225 | — | 4.420 | absent → recorded | — |
| integer | 1,000,000 | 291.199 | — | 0.003 | absent → recorded | 15.3 |
| digit_string | 1,000,000 | 42.920 | — | 0.023 | absent → recorded | 45.8 |
| float | 1,000,000 | 238.478 | — | 0.004 | absent → recorded | 15.3 |
| decimal | 1,000,000 | 101.901 | — | 0.010 | absent → recorded | 7.6 |
| normal | 1,000,000 | 72.478 | — | 0.014 | absent → recorded | 15.3 |
| choice | 1,000,000 | 165.815 | — | 0.006 | absent → recorded | 7.6 |
| weighted_choice | 1,000,000 | 65.188 | — | 0.014 | absent → recorded | 31.5 |
| epoch_seconds | 1,000,000 | 271.437 | — | 0.004 | absent → recorded | 15.3 |
| date | 1,000,000 | 229.498 | — | 0.004 | absent → recorded | 11.4 |
| timestamp | 1,000,000 | 288.602 | — | 0.003 | absent → recorded | 7.6 |
| boolean | 1,000,000 | 82.478 | — | 0.012 | absent → recorded | 16.2 |
| date_text | 1,000,000 | 116.417 | — | 0.008 | absent → recorded | 32.5 |
| choice_map | 1,000,000 | 71.638 | — | 0.013 | absent → recorded | 7.6 |
| choice_levels | 1,000,000 | 65.586 | — | 0.014 | absent → recorded | 7.6 |
| weighted_choice_map | 1,000,000 | 36.699 | — | 0.026 | absent → recorded | 31.5 |
| compose | 1,000,000 | 10.414 | — | 0.095 | absent → recorded | 19.1 |
| date_text_time | 1,000,000 | 34.780 | — | 0.028 | absent → recorded | 56.6 |
| integer | 10,000,000 | 228.151 | — | 0.042 | absent → recorded | 152.6 |
| digit_string | 10,000,000 | 32.111 | — | 0.304 | absent → recorded | 457.8 |
| float | 10,000,000 | 174.850 | — | 0.054 | absent → recorded | 152.7 |
| decimal | 10,000,000 | 65.979 | — | 0.148 | absent → recorded | 76.3 |
| normal | 10,000,000 | 66.443 | — | 0.149 | absent → recorded | 152.6 |
| choice | 10,000,000 | 135.486 | — | 0.072 | absent → recorded | 76.3 |
| weighted_choice | 10,000,000 | 39.381 | — | 0.250 | absent → recorded | 314.7 |
| epoch_seconds | 10,000,000 | 208.173 | — | 0.047 | absent → recorded | 152.6 |
| date | 10,000,000 | 213.367 | — | 0.046 | absent → recorded | 114.4 |
| timestamp | 10,000,000 | 266.881 | — | 0.037 | absent → recorded | 76.3 |
| boolean | 10,000,000 | 76.350 | — | 0.130 | absent → recorded | 162.1 |
| date_text | 10,000,000 | 88.697 | — | 0.111 | absent → recorded | 324.3 |
| choice_map | 10,000,000 | 51.579 | — | 0.190 | absent → recorded | 76.3 |
| choice_levels | 10,000,000 | 34.248 | — | 0.285 | absent → recorded | 76.3 |
| weighted_choice_map | 10,000,000 | 26.496 | — | 0.373 | absent → recorded | 314.7 |
| compose | 10,000,000 | 8.736 | — | 1.129 | absent → recorded | 190.8 |
| date_text_time | 10,000,000 | 31.796 | — | 0.300 | absent → recorded | 554.5 |
| null_rate | 1,000,000 | 137.646 | — | 0.007 | 1.08 × column | — |
| anomaly_rate | 1,000,000 | 116.104 | — | 0.009 | 1.64 × column | — |
| fk_null_rate | 1,000,000 | 36.111 | — | 0.023 | 0.18 × column | — |
| null_rate | 10,000,000 | 108.567 | — | 0.088 | 1.09 × column | — |
| anomaly_rate | 10,000,000 | 89.751 | — | 0.109 | 1.59 × column | — |
| fk_null_rate | 10,000,000 | 27.864 | — | 0.354 | 0.16 × column | — |
