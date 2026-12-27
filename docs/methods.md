---
description: Every RandSpec method with its parameters, whether Spark has it, an example column and three sample values.
---
# Methods

A column is written as `{"method": <name>, <parameter>: <value>}`. This page has one section per method,
with an example you can run and the three values it gives. `Spark: refused` means `SparkGenerator` does not
have the method.

In each example the column is named after the method. The values depend on the column name and on the seed,
so another name gives other values.

`pk` and `fk` make the keys that link tables; the [Keys](keys.md) page explains them. An example run as a script needs `print` to show its values, and the map methods list one row per value.

<!-- catalog:reference:begin -->
## `integer`

ints in range

- Required: `min` (int), `max` (int)
- Optional: `int_type` (text, one of int8, int16, int32, int64, uint8, uint16, uint32, uint64, default `int32`)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'integer': {'method': 'integer', 'min': 18, 'max': 65}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `32`, `18`, `44`

## `float`

uniform floats

- Required: `min` (number), `max` (number)
- Optional: `decimals` (int, -308 to 308, default `2`)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'float': {'method': 'float', 'min': 0, 'max': 1000}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `49.37`, `557.17`, `763.28`

## `normal`

normal floats

- Required: `mean` (number), `std` (number, at least 0)
- Optional: `decimals` (int, -308 to 308, default `2`)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'normal': {'method': 'normal', 'mean': 170, 'std': 10}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `173.13`, `169.47`, `181.73`

## `boolean`

bools

- Required: —
- Optional: `true_rate` (number, 0 to 1, default `0.5`)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'boolean': {'method': 'boolean', 'true_rate': 0.7}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `True`, `True`, `True`

## `digit_string`

zero-padded digit string

- Required: `length` (int, 1 to 18)
- Optional: —
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'digit_string': {'method': 'digit_string', 'length': 8}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"47853581"`, `"39501842"`, `"58286010"`

## `epoch_seconds`

epoch seconds

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- `end` is not included: every value is before it
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'epoch_seconds': {'method': 'epoch_seconds',
                          'start': '1970-01-01',
                          'end': '2023-01-01'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `166790662`, `1036057579`, `285960785`

## `exponential`

skewed positive floats

- Required: —
- Optional: `scale` (number, above 0, default `1.0`), `decimals` (int, 0 to 308, default `2`)
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'exponential': {'method': 'exponential'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `0.03`, `1.15`, `0.1`

## `lognormal`

heavy-tailed floats

- Required: —
- Optional: `mean` (number, default `0.0`), `std` (number, at least 0, default `1.0`), `decimals` (int, 0 to 308, default `2`)
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'lognormal': {'method': 'lognormal'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `0.27`, `0.21`, `0.64`

## `poisson`

counts

- Required: —
- Optional: `mean` (number, 0 to 1000000, default `1.0`)
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'poisson': {'method': 'poisson'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `0`, `3`, `1`

## `zipf`

rank-skewed ints

- Required: —
- Optional: `exponent` (number, above 1, default `2.0`)
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'zipf': {'method': 'zipf'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `54`, `2`, `8`

## `constant`

the same scalar in every row

- Required: `value` (scalar)
- Optional: —
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'constant': {'method': 'constant', 'value': None}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `None`, `None`, `None`

## `uuid4`

uuid strings

- Required: —
- Optional: —
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'uuid4': {'method': 'uuid4'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"fd8e0e1c-0dcc-49df-a03a-f6713bec8583"`, `"cd8dfe74-7a04-494f-b8b0-621aa978c486"`, `"973baa76-a6e7-45ec-8278-f6f0183c00cf"`

## `choice`

uniform pick from a list

- Required: `values` (list)
- Optional: —
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'choice': {'method': 'choice', 'values': ['free', 'premium']}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"premium"`, `"free"`, `"free"`

## `weighted_choice`

weighted pick from a dict

- Required: `weights` (dict)
- Optional: —
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'weighted_choice': {'method': 'weighted_choice',
                            'weights': {'mobile': 70, 'desktop': 30}}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"mobile"`, `"desktop"`, `"desktop"`

## `date_text`

date strings

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- `end` is not included: every value is before it
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'date_text': {'method': 'date_text',
                      'start': '1970-01-01',
                      'end': '2023-01-01'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"1999-07-21"`, `"2008-12-29"`, `"1986-04-23"`

## `date`

UTC days

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- `end` is not included: every value is before it
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'date': {'method': 'date', 'start': '1970-01-01', 'end': '2023-01-01'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"2022-07-22"`, `"1989-11-18"`, `"1986-07-02"`

## `timestamp`

UTC instants, whole seconds

- Required: `start` (text), `end` (text)
- Optional: `date_format` (text, default `%Y-%m-%d`)
- `end` is not included: every value is before it
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'timestamp': {'method': 'timestamp',
                      'start': '1970-01-01',
                      'end': '2023-01-01'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"2014-10-16 14:32:07+00:00"`, `"2009-11-08 16:12:12+00:00"`, `"2022-09-07 17:44:45+00:00"`

## `decimal`

exact decimals

- Required: `min` (number), `max` (number)
- Optional: `scale` (int, 0 to 18, default `2`)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'decimal': {'method': 'decimal', 'min': 0, 'max': 1000}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"176.89"`, `"540.82"`, `"836.04"`

## `choice_map`

correlated key/value columns

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'choice_map': {'method': 'choice_map',
                       'map': {'smartphone': ['android', 'ios']},
                       'cols': ['device', 'os']}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `["smartphone", "android"]`, `["smartphone", "ios"]`, `["smartphone", "android"]`

## `weighted_choice_map`

weighted correlated pair

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'weighted_choice_map': {'method': 'weighted_choice_map',
                                'map': {'a': [['b', 1], ['c', 2]]},
                                'cols': ['k', 'v']}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `["a", "b"]`, `["a", "b"]`, `["a", "b"]`

## `choice_levels`

correlated columns, one per level

- Required: `map` (dict)
- Optional: —
- Column field: `cols`
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'choice_levels': {'method': 'choice_levels',
                          'map': {'a': [['b', 'c'], ['d']]},
                          'cols': ['k', 'l', 'm']}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `["a", "c", "d"]`, `["a", "c", "d"]`, `["a", "c", "d"]`

## `compose`

strings built from parts

- Required: `parts` (list)
- Optional: `pattern` (text, default `x.x.x-x`), `slot` (text, default `x`)
- Spark: refused

```python
from rand_engine import DataGenerator

spec = {'compose': {'method': 'compose',
                    'pattern': 'x.x',
                    'slot': 'x',
                    'parts': [{'method': 'digit_string', 'length': 3},
                              {'method': 'choice', 'values': ['a', 'b']}]}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `"434.b"`, `"539.a"`, `"494.a"`

## `pk`

unique keys

- Required: —
- Optional: `style` (text, one of sequence, permuted, default `sequence`), `start` (int, default `0`), `step` (int, default `1`), `domain` (int), `key` (int), `format` (text)
- Spark: yes

```python
from rand_engine import DataGenerator

spec = {'pk': {'method': 'pk'}}
DataGenerator(spec, seed=42).size(3).get_df()
```

Its three values: `0`, `1`, `2`

## `fk`

references to parent keys

- Required: `references` (text)
- Optional: `skew` (number, at least 0, default `0.0`), `born_before` (dict)
- Spark: yes

```python
from rand_engine import DataGenerator

dataset = {'tables': {'customers': {'rows': 10, 'columns': {'id': {'method': 'pk'}}},
                      'child': {'rows': 3,
                                'columns': {'fk': {'method': 'fk',
                                                   'references': 'customers.id'}}}}}
DataGenerator.from_dataset(dataset, "child", seed=42).get_df()
```

Its three values: `9`, `3`, `7`
<!-- catalog:reference:end -->
