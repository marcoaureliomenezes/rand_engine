---
description: Every RandSpec method with its parameters, whether Spark has it, an example column and three sample values.
---
# Methods

A column is written as `{"method": <name>, <parameter>: <value>}`. This page has one section per method,
with an example you can copy and three values it gives with `seed=42`. `Spark: refused` means
`SparkGenerator` does not have the method. `fk` works only inside a dataset: see [Keys](keys.md).

<!-- catalog:reference:begin -->
## `integer`

ints in range

- Required: `min` (int), `max` (int)
- Optional: `int_type` (text, one of int8, int16, int32, int64, uint8, uint16, uint32, uint64, default `int32`)
- Spark: yes

```json
{"method": "integer", "min": 18, "max": 65}
```

Three values with seed 42: `24`, `58`, `48`

## `float`

uniform floats

- Required: `min` (number), `max` (number)
- Optional: `decimals` (int, -308 to 308, default `2`)
- Spark: yes

```json
{"method": "float", "min": 0, "max": 1000}
```

Three values with seed 42: `142.88`, `846.33`, `631.21`

## `normal`

normal floats

- Required: `mean` (number), `std` (number, at least 0)
- Optional: `decimals` (int, -308 to 308, default `2`)
- Spark: yes

```json
{"method": "normal", "mean": 170, "std": 10}
```

Three values with seed 42: `185.06`, `170.33`, `162.75`

## `boolean`

bools

- Required: —
- Optional: `true_rate` (number, 0 to 1, default `0.5`)
- Spark: yes

```json
{"method": "boolean", "true_rate": 0.7}
```

Three values with seed 42: `false`, `true`, `false`

## `digit_string`

zero-padded digit string

- Required: `length` (int, 1 to 18)
- Optional: —
- Spark: yes

```json
{"method": "digit_string", "length": 8}
```

Three values with seed 42: `"14288596"`, `"84632641"`, `"63120857"`

## `epoch_seconds`

epoch seconds

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- Spark: yes

```json
{"method": "epoch_seconds", "start": "1970-01-01", "end": "2023-01-01"}
```

Three values with seed 42: `238981236`, `1055716041`, `1049049457`

## `exponential`

skewed positive floats

- Required: —
- Optional: `scale` (number, above 0, default `1.0`), `decimals` (int, 0 to 308, default `2`)
- Spark: refused

```json
{"method": "exponential"}
```

Three values with seed 42: `1.67`, `0.74`, `0.64`

## `lognormal`

heavy-tailed floats

- Required: —
- Optional: `mean` (number, default `0.0`), `std` (number, at least 0, default `1.0`), `decimals` (int, 0 to 308, default `2`)
- Spark: refused

```json
{"method": "lognormal"}
```

Three values with seed 42: `4.51`, `1.03`, `0.48`

## `poisson`

counts

- Required: —
- Optional: `mean` (number, 0 to 1000000, default `1.0`)
- Spark: refused

```json
{"method": "poisson"}
```

Three values with seed 42: `2`, `1`, `2`

## `zipf`

rank-skewed ints

- Required: —
- Optional: `exponent` (number, above 1, default `2.0`)
- Spark: refused

```json
{"method": "zipf"}
```

Three values with seed 42: `3`, `1`, `2`

## `constant`

the same scalar in every row

- Required: `value` (scalar)
- Optional: —
- Spark: refused

```json
{"method": "constant", "value": null}
```

Three values with seed 42: `null`, `null`, `null`

## `uuid4`

uuid strings

- Required: —
- Optional: —
- Spark: yes

```json
{"method": "uuid4"}
```

Three values with seed 42: `"b82c9424-14d9-48d8-aae2-96a1f0a991a0"`, `"9681c6a9-8491-4fcd-96ba-bfd5542aa082"`, `"7ffbe920-b017-4b4e-80e7-49fc45c39d67"`

## `choice`

uniform pick from a list

- Required: `values` (list)
- Optional: —
- Spark: yes

```json
{"method": "choice", "values": ["free", "premium"]}
```

Three values with seed 42: `"free"`, `"premium"`, `"premium"`

## `weighted_choice`

weighted pick from a dict

- Required: `weights` (dict)
- Optional: —
- Spark: yes

```json
{"method": "weighted_choice", "weights": {"mobile": 70, "desktop": 30}}
```

Three values with seed 42: `"mobile"`, `"desktop"`, `"mobile"`

## `date_text`

date strings

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- Spark: yes

```json
{"method": "date_text", "start": "1970-01-01", "end": "2023-01-01"}
```

Three values with seed 42: `"1977-07-28"`, `"2003-06-15"`, `"2003-03-30"`

## `date`

UTC days

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- Spark: yes

```json
{"method": "date", "start": "1970-01-01", "end": "2023-01-01"}
```

Three values with seed 42: `"1977-07-28"`, `"2003-06-15"`, `"2003-03-30"`

## `timestamp`

UTC instants, whole seconds

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- Spark: yes

```json
{"method": "timestamp", "start": "1970-01-01", "end": "2023-01-01"}
```

Three values with seed 42: `"1977-07-28 23:40:36+00:00"`, `"2003-06-15 22:27:21+00:00"`, `"2003-03-30 18:37:37+00:00"`

## `decimal`

exact decimals

- Required: `min` (number), `max` (number)
- Optional: `scale` (int, 0 to 18, default `2`)
- Spark: yes

```json
{"method": "decimal", "min": 0, "max": 1000}
```

Three values with seed 42: `"142.88"`, `"846.33"`, `"631.21"`

## `choice_map`

correlated key/value columns

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```json
{"method": "choice_map", "map": {"smartphone": ["android", "ios"]}, "cols": ["device", "os"]}
```

Three values with seed 42: `["smartphone", "android"]`, `["smartphone", "ios"]`, `["smartphone", "ios"]`

## `weighted_choice_map`

weighted correlated pair

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```json
{"method": "weighted_choice_map", "map": {"a": [["b", 1], ["c", 2]]}, "cols": ["k", "v"]}
```

Three values with seed 42: `["a", "c"]`, `["a", "c"]`, `["a", "c"]`

## `choice_levels`

correlated columns, one per level

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```json
{"method": "choice_levels", "map": {"a": [["b", "c"], ["d"]]}, "cols": ["k", "l", "m"]}
```

Three values with seed 42: `["a", "b", "d"]`, `["a", "c", "d"]`, `["a", "c", "d"]`

## `compose`

strings built from parts

- Required: `parts` (list)
- Optional: `pattern` (text, default `x.x.x-x`), `slot` (text, default `x`)
- Spark: refused

```json
{"method": "compose", "pattern": "x.x", "slot": "x", "parts": [{"method": "digit_string", "length": 3}, {"method": "choice", "values": ["a", "b"]}]}
```

Three values with seed 42: `"142.b"`, `"846.b"`, `"631.b"`

## `pk`

unique keys

- Required: —
- Optional: `style` (text, one of sequence, permuted, default `sequence`), `start` (int, default `0`), `step` (int, default `1`), `domain` (int), `key` (int), `format` (text)
- Spark: yes

```json
{"method": "pk"}
```

Three values with seed 42: `0`, `1`, `2`

## `fk`

references to parent keys

- Required: `references` (text)
- Optional: `skew` (number, at least 0, default `0.0`), `born_before` (dict)
- Spark: yes

```json
{"method": "fk", "references": "customers.id"}
```

Three values with seed 42: `3`, `8`, `4`
<!-- catalog:reference:end -->
