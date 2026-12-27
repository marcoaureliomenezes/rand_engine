---
description: Same-runner A/B timing table for each generation method and sink, with base and head columns, ratios and peak memory
---

# Speed benchmark (same-runner A/B)

head `e1bc55f103d4bc58b5afb006a4e06fcbec096c1d` · base `46ce1b1508406b7f071d45f5ad0d7c606106d116` · Python 3.12.16 · NumPy 2.1.1 · GitHub Actions 1000043731

`weighted_choice`, `weighted_choice_map`: exempt from the base gate until the 1.0.0 tag
base rows 2/54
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
- `exponential`: base raised ❌ Column 'c': unknown column key 'scale'
- `lognormal`: base raised ❌ Column 'c': unknown column key 'mean'
- `poisson`: base raised ❌ Column 'c': unknown column key 'mean'
- `zipf`: base raised ❌ Column 'c': unknown column key 'exponent'
- `constant`: base raised ❌ Column 'c': unknown column key 'value'
- `pk`: base raised ❌ Column 'c': unknown column key 'style'
- `fk`: base raised ❌ Column 'c': unknown column key 'parent'
- `csv`: base raised ❌ Column 'age': unknown column key 'min'
- `parquet`: base raised ❌ Column 'age': unknown column key 'min'
- `json`: base raised ❌ Column 'age': unknown column key 'min'
- `stream_dict`: base raised ❌ Column 'age': unknown column key 'min'

| method / sink | rows | rows/µs | base s | head s | ratio (modifier: overhead ÷ unmodified column) | peak MiB |
|---|---|---|---|---|---|---|
| exponential | 1,000,000 | 90.328 | — | 0.011 | absent → recorded | 15.3 |
| lognormal | 1,000,000 | 42.647 | — | 0.023 | absent → recorded | 15.3 |
| poisson | 1,000,000 | 50.356 | — | 0.020 | absent → recorded | 31.5 |
| zipf | 1,000,000 | 47.893 | — | 0.020 | absent → recorded | 31.5 |
| constant | 1,000,000 | 197.516 | — | 0.004 | absent → recorded | 0.0 |
| uuid4 | 1,000,000 | 10.695 | 0.103 | 0.088 | 0.86 | 83.9 |
| pk | 1,000,000 | 311.843 | — | 0.002 | absent → recorded | 15.3 |
| fk | 1,000,000 | 57.765 | — | 0.016 | absent → recorded | 38.2 |
| exponential | 10,000,000 | 106.443 | — | 0.094 | absent → recorded | 152.6 |
| lognormal | 10,000,000 | 47.053 | — | 0.212 | absent → recorded | 152.6 |
| poisson | 10,000,000 | 67.954 | — | 0.147 | absent → recorded | 314.7 |
| zipf | 10,000,000 | 59.854 | — | 0.167 | absent → recorded | 314.8 |
| constant | 10,000,000 | 151.302 | — | 0.065 | absent → recorded | 0.0 |
| uuid4 | 10,000,000 | 8.252 | 1.370 | 1.195 | 0.87 | 839.2 |
| pk | 10,000,000 | 302.367 | — | 0.032 | absent → recorded | 152.6 |
| fk | 10,000,000 | 38.753 | — | 0.252 | absent → recorded | 381.5 |
| csv | 1,000,000 | 2.961 | — | 0.337 | absent → recorded | — |
| parquet | 1,000,000 | 2.396 | — | 0.411 | absent → recorded | — |
| json | 1,000,000 | 0.419 | — | 2.372 | absent → recorded | — |
| stream_dict | 1,000,000 | 0.268 | — | 3.714 | absent → recorded | — |
| integer | 1,000,000 | 258.102 | — | 0.004 | absent → recorded | 15.3 |
| digit_string | 1,000,000 | 40.086 | — | 0.024 | absent → recorded | 45.8 |
| float | 1,000,000 | 206.807 | — | 0.005 | absent → recorded | 15.3 |
| decimal | 1,000,000 | 84.088 | — | 0.011 | absent → recorded | 7.6 |
| normal | 1,000,000 | 66.122 | — | 0.015 | absent → recorded | 15.3 |
| choice | 1,000,000 | 108.117 | — | 0.009 | absent → recorded | 7.6 |
| weighted_choice | 1,000,000 | 56.853 | — | 0.017 | absent → recorded | 31.5 |
| epoch_seconds | 1,000,000 | 217.896 | — | 0.005 | absent → recorded | 15.3 |
| date | 1,000,000 | 186.684 | — | 0.005 | absent → recorded | 11.5 |
| timestamp | 1,000,000 | 225.599 | — | 0.004 | absent → recorded | 7.6 |
| boolean | 1,000,000 | 71.390 | — | 0.014 | absent → recorded | 16.2 |
| date_text | 1,000,000 | 102.586 | — | 0.010 | absent → recorded | 32.5 |
| choice_map | 1,000,000 | 55.512 | — | 0.017 | absent → recorded | 7.6 |
| choice_levels | 1,000,000 | 45.952 | — | 0.020 | absent → recorded | 7.6 |
| weighted_choice_map | 1,000,000 | 30.083 | — | 0.032 | absent → recorded | 31.5 |
| compose | 1,000,000 | 7.602 | — | 0.127 | absent → recorded | 19.1 |
| date_text_time | 1,000,000 | 25.482 | — | 0.038 | absent → recorded | 56.6 |
| integer | 10,000,000 | 250.661 | — | 0.040 | absent → recorded | 152.6 |
| digit_string | 10,000,000 | 35.077 | — | 0.284 | absent → recorded | 457.8 |
| float | 10,000,000 | 181.189 | — | 0.055 | absent → recorded | 152.7 |
| decimal | 10,000,000 | 57.996 | — | 0.172 | absent → recorded | 76.3 |
| normal | 10,000,000 | 62.750 | — | 0.158 | absent → recorded | 152.6 |
| choice | 10,000,000 | 96.889 | — | 0.103 | absent → recorded | 76.3 |
| weighted_choice | 10,000,000 | 37.785 | — | 0.261 | absent → recorded | 314.7 |
| epoch_seconds | 10,000,000 | 215.846 | — | 0.046 | absent → recorded | 152.6 |
| date | 10,000,000 | 197.808 | — | 0.051 | absent → recorded | 114.4 |
| timestamp | 10,000,000 | 241.242 | — | 0.041 | absent → recorded | 76.3 |
| boolean | 10,000,000 | 71.571 | — | 0.140 | absent → recorded | 162.1 |
| date_text | 10,000,000 | 95.496 | — | 0.104 | absent → recorded | 324.3 |
| choice_map | 10,000,000 | 41.487 | — | 0.240 | absent → recorded | 76.3 |
| choice_levels | 10,000,000 | 26.699 | — | 0.373 | absent → recorded | 76.3 |
| weighted_choice_map | 10,000,000 | 25.292 | — | 0.394 | absent → recorded | 314.7 |
| compose | 10,000,000 | 6.760 | — | 1.454 | absent → recorded | 190.8 |
| date_text_time | 10,000,000 | 28.420 | — | 0.352 | absent → recorded | 554.5 |
| null_rate | 1,000,000 | 118.790 | — | 0.008 | 1.20 × column | — |
| anomaly_rate | 1,000,000 | 96.297 | — | 0.010 | 1.70 × column | — |
| fk_null_rate | 1,000,000 | 47.945 | — | 0.021 | 0.28 × column | — |
| null_rate | 10,000,000 | 107.597 | — | 0.092 | 1.31 × column | — |
| anomaly_rate | 10,000,000 | 87.935 | — | 0.113 | 1.85 × column | — |
| fk_null_rate | 10,000,000 | 33.112 | — | 0.300 | 0.19 × column | — |
