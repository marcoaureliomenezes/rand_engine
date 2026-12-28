"""Valid flat specs for the engine `check(spec, engine)`.

Each is accepted on NumPy. `spark` is None (accepted on Spark too) or the
`(code, column, path)` record Spark returns. `parents` is the dataset context an fk
spec is checked in (`check`'s third argument) and generated in. `bug` names the ledger bug whose
repro the spec translates. `net` is "cannot_generate" for a spec the engine
accepts and the generator's one-row net refuses (the dtype fit of an anomaly
value is the generator's, not the engine's).
"""

from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType

import numpy as np
import pandas as pd


def ok(id, spec, spark=None, bug=None, net=None, parents=None):
    return {"id": id, "spec": spec, "spark": spark, "bug": bug, "net": net, "parents": parents}


def referencing(id, spec, node=None, rows=10, **kwargs):
    """An fk spec whose `references` names the one pk column of the context: `node` (a `pk` start 1) of `rows` rows."""
    return ok(id, spec, parents={"customers.id": (node or PK, rows)}, **kwargs)


def no_spark(column):
    return ("unknown_method", column, f"{column}.method")


def no_modifier(column, key):
    return ("unknown_param", column, f"{column}.{key}")


PK = {"method": "pk", "start": 1}
REF = "customers.id"
BORN = {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0}
WIDE = ("out_of_domain", "d", "d.max")
POOL_REFUSED_BY_SPARK = ("out_of_domain", "c", "c.values")

# the pools the 0.8.1 Spark intake writes faithfully and NumPy also accepts (one type), then its weighted pools
SPARK_POOLS = [
    [datetime(2020, 1, 1, 3)], [Decimal("1.5")], [b"a", b"b"], [np.True_], [np.True_, np.False_], [pd.Timestamp("2020-01-01")],
    [np.datetime64("2020-01-01")], [np.float32(1.5)], [np.uint64(5)], [2**63 - 1, -2**63], [np.timedelta64(1, "D")],
]
SPARK_WEIGHTS = [
    {"x": 1, 1: 1, 2.5: 1}, {date(2020, 1, 1): 0, "x": 3}, {date(2020, 1, 1): 1, "x": 0, 1: 0},
    {True: 0, 2.5: 1, "x": 1}, {np.True_: 1, np.False_: 1},
]

RIGHT = [
    ok("integer", {"age": {"method": "integer", "min": 18, "max": 80}}),
    ok("integer_int64", {"n": {"method": "integer", "min": 0, "max": 3_000_000_000, "int_type": "int64"}}),
    ok("digit_string", {"z": {"method": "digit_string", "length": 8}}),
    ok("float", {"x": {"method": "float", "min": 0, "max": 1000, "decimals": 2}}),
    ok("normal", {"x": {"method": "normal", "mean": 170, "std": 10, "decimals": 2}}),
    ok("boolean", {"b": {"method": "boolean", "true_rate": 0.7}}),
    ok("epoch_seconds", {"u": {"method": "epoch_seconds", "start": "1970-01-01", "end": "2023-01-01"}}),
    ok("date_text_default_format", {"d": {"method": "date_text", "start": "2024-01-01", "end": "2024-12-31"}},
       bug="date-format-required-but-docs-omit-it"),
    ok("date_text_format", {"d": {"method": "date_text", "start": "01/01/2020", "end": "31/12/2020", "date_format": "%d/%m/%Y"}}),
    ok("date_text_literal_only_format", {"d": {"method": "date_text", "start": "2020-01-01", "end": "2021-01-01", "date_format": "abc"}}),
    ok("date_text_empty_format", {"d": {"method": "date_text", "start": "2020-01-01", "end": "2021-01-01", "date_format": ""}},
       bug="date-format-directive-rule-misses-repeat-and-empty"),
    ok("choice", {"c": {"method": "choice", "values": ["free", "premium"]}}),
    ok("weighted_choice", {"c": {"method": "weighted_choice", "weights": {"mobile": 70, "desktop": 30}}}),
    ok("uuid4", {"u": {"method": "uuid4"}}),
    ok("exponential", {"x": {"method": "exponential"}}, spark=no_spark("x")),
    ok("lognormal", {"x": {"method": "lognormal"}}, spark=no_spark("x")),
    ok("poisson", {"x": {"method": "poisson", "mean": 3}}, spark=no_spark("x")),
    ok("zipf", {"x": {"method": "zipf", "exponent": 1.5}}, spark=no_spark("x")),
    ok("constant", {"x": {"method": "constant", "value": None}}, spark=no_spark("x")),
    ok("choice_map",
       {"device_os": {"method": "choice_map", "map": {"smartphone": ["android", "ios"]}, "cols": ["device", "os"]}},
       spark=no_spark("device_os"), bug="validator-warnings-raised-as-errors"),
    ok("weighted_choice_map",
       {"c": {"method": "weighted_choice_map", "map": {"a": [["b", 1], ["c", 2]]}, "cols": ["k", "v"]}},
       spark=no_spark("c")),
    ok("choice_levels",
       {"c": {"method": "choice_levels", "map": {"a": [["b", "c"], ["d"]]}, "cols": ["k", "l", "m"]}},
       spark=no_spark("c")),
    ok("compose",
       {"c": {"method": "compose", "pattern": "x.x", "slot": "x",
              "parts": [{"method": "digit_string", "length": 3}, {"method": "choice", "values": ["a", "b"]}]}},
       spark=no_spark("c")),
    ok("pk_sequence", {"id": {"method": "pk", "style": "sequence", "start": 1, "step": 1}}),
    ok("pk_permuted", {"id": {"method": "pk", "style": "permuted", "domain": 1000, "key": 7}}),
    referencing("fk", {"id": PK, "o": {"method": "fk", "references": REF, "skew": 1.1}}),
    referencing("fk_born_before",
                {"o": {"method": "fk", "references": REF,
                       "born_before": {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0}}}, rows=100),
    ok("modifiers", {"a": {"method": "integer", "min": 0, "max": 9, "null_rate": 0.1, "anomaly_rate": 0.1, "anomaly_values": [99]}},
       spark=no_modifier("a", "null_rate")),
    ok("anomaly_values_at_rate_zero", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0, "anomaly_values": [99]}},
       spark=no_modifier("a", "anomaly_rate")),
    ok("int_key_beside_the_text_key", {1: {"method": "integer", "min": 0, "max": 9}, "1": {"method": "integer", "min": 0, "max": 9}},
       spark=("duplicate_output", "1", "1")),
    referencing("int_named_column_beside_a_pk_and_an_fk",
                {"id": PK, 1: {"method": "integer", "min": 0, "max": 9}, "o": {"method": "fk", "references": REF}}),
    ok("apply", {"n": {"method": "choice", "values": ["a", "b"], "apply": [str.upper]}}, spark=no_modifier("n", "apply")),
    ok("several_columns",
       {"id": PK, "age": {"method": "integer", "min": 18, "max": 80}, "c": {"method": "choice", "values": ["a", "b"]}}),
    ok("cols_with_a_number", {"c": {"method": "integer", "min": 0, "max": 9, "cols": [1]}},
       spark=no_modifier("c", "cols"), bug="cols-rule-refuses-non-string-names"),
    ok("spark_integer_width_2_pow_53", {"x": {"method": "integer", "min": 0, "max": 2**53, "int_type": "int64"}},
       spark=("out_of_domain", "x", "x.max"), bug="spark-integers-width-2pow53-validates-then-raises"),
    ok("spark_uint64", {"x": {"method": "integer", "min": 0, "max": 100, "int_type": "uint64"}},
       spark=("out_of_domain", "x", "x.int_type")),
    ok("spark_digit_string_length_16", {"z": {"method": "digit_string", "length": 16}},
       spark=("out_of_domain", "z", "z.length")),
    ok("anomaly_values_dtype", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.1, "anomaly_values": ["x"]}},
       spark=no_modifier("a", "anomaly_rate"), bug="anomaly-values-dtype-validates-then-raises", net="cannot_generate"),
    referencing("au_null_rate_on_fk", {"o": {"method": "fk", "references": REF, "null_rate": 0.1}}, spark=no_modifier("o", "null_rate")),
    referencing("apply_on_fk", {"id": PK, "o": {"method": "fk", "references": REF, "apply": [str]}}, spark=no_modifier("o", "apply")),
    referencing("fk_born_before_any_mapping",
                {"o": {"method": "fk", "references": REF, "born_before": MappingProxyType(BORN)}}, rows=100),
    ok("spark_pool_np_uint64_beyond_int64", {"c": {"method": "choice", "values": [np.uint64(2**63)]}},
       spark=POOL_REFUSED_BY_SPARK, bug="spark-pool-types-fail-or-corrupt"),
    ok("spark_pool_int_beyond_int64", {"c": {"method": "choice", "values": [2**70]}}, spark=POOL_REFUSED_BY_SPARK),
    ok("spark_pool_without_a_type_to_infer", {"c": {"method": "choice", "values": [Fraction(1, 2)]}}, spark=POOL_REFUSED_BY_SPARK),
] + [
    ok(f"spark_pool_{i}", {"c": {"method": "choice", "values": pool}}, bug="spark-mixed-type-pool-refused")
    for i, pool in enumerate(SPARK_POOLS)
] + [
    ok(f"spark_weights_{i}", {"c": {"method": "weighted_choice", "weights": weights}}, bug="spark-mixed-type-pool-refused")
    for i, weights in enumerate(SPARK_WEIGHTS)
]

INT = {"method": "integer", "min": 0, "max": 9}
MAP = {"x": ["y"]}
DATES = {"start": "2020-01-01", "end": "2021-01-01", "date_format": "%d/%m/%Y"}
# pools and weighted keys of one NumPy type that Spark cannot write into one column (a tuple pool is in test_1_spec_validator.py)
SPARK_REFUSED_POOLS = [
    [{"a": 1}], [1j], [None], [pd.NaT], [2**63, 1],
]
SPARK_REFUSED_WEIGHTS = [
    {True: 1, 2.5: 1}, {1: 1, 2.5: 1, "x": 1}, {date(2020, 1, 1): 1, "x": 1}, {b"a": 1, "x": 2}, {None: 1, "x": 0},
    {True: 1, "x": 0, 2.5: 1}, {np.True_: 1, None: 1},
]

RIGHT += [
    ok("epoch_seconds_other_format",
       {"t": {"method": "epoch_seconds", "start": "01-01-2024", "end": "31-12-2024", "date_format": "%d-%m-%Y"}}),
    ok("epoch_seconds_free_format",
       {"t": {"method": "epoch_seconds", "start": "Jan 01 2020", "end": "Dec 31 2024", "date_format": "%b %d %Y"}}),
    ok("date_text_iso_bounds_under_another_format", {"d": {"method": "date_text", **DATES}}),
    ok("epoch_seconds_iso_bounds_under_another_format", {"d": {"method": "epoch_seconds", **DATES}}),
    *[ok(f"{method}_repeated_directive_{n}", {"d": {"method": method, "start": "2020-01-01", "end": "2021-01-01", "date_format": fmt}},
         bug="date-format-directive-rule-misses-repeat-and-empty")
      for method in ("date_text", "epoch_seconds") for n, fmt in enumerate(("%Y %Y", "%d/%m/%d"))],
    ok("digit_string_length_1", {"z": {"method": "digit_string", "length": 1}}),
    ok("digit_string_length_15", {"z": {"method": "digit_string", "length": 15}}),
    ok("digit_string_length_18", {"z": {"method": "digit_string", "length": 18}}, spark=("out_of_domain", "z", "z.length")),
    ok("float_span_finite", {"v": {"method": "float", "min": -1e307, "max": 1e307, "decimals": 0}}),
    ok("float_grid_wider_than_2_pow_53", {"v": {"method": "float", "min": 0, "max": 10**15, "decimals": 2}}),
    ok("float_point_interval", {"v": {"method": "float", "min": 1e19, "max": 1e19, "decimals": 0}}),
    ok("float_negative_decimals", {"v": {"method": "float", "min": 100, "max": 900, "decimals": -1}}),
    ok("normal_negative_decimals", {"v": {"method": "normal", "mean": 100, "std": 10, "decimals": -1}}),
    ok("poisson_mean_ceiling", {"v": {"method": "poisson", "mean": 10**6}}, spark=no_spark("v")),
    ok("choice_ints", {"c": {"method": "choice", "values": [1, 2]}}),
    ok("weighted_choice_zero_weight", {"c": {"method": "weighted_choice", "weights": {"a": 0, "b": 2}}}),
    ok("weighted_choice_map_zero_weight",
       {"c": {"method": "weighted_choice_map", "map": {"x": [["y", 0], ["z", 2]]}, "cols": ["x", "k"]}}, spark=no_spark("c")),
    ok("pk_permuted_format_and_key",
       {"id": {"method": "pk", "style": "permuted", "domain": 100, "key": 3, "format": "C-{0:,}"},
        "top": {"method": "pk", "style": "permuted", "domain": 2**62, "start": 2**62 - 1}}),
    referencing("pk_sequence_key_columns",
                {"account_id": {"method": "pk", "style": "sequence", "start": 100, "step": 3},
                 "parent_id": {"method": "fk", "references": REF, "skew": 1.2}},
                node={"method": "pk", "style": "permuted", "domain": 9, "key": 4}, rows=9),
    referencing("fk_born_before_signed_and_fractional",
                {"pid": {"method": "fk", "references": REF,
                         "born_before": {"parent_start": -3, "parent_rate": 2.5, "child_start": 0.25, "child_rate": 4}}}),
    ok("compose_date_text_part",
       {"c": {"method": "compose", "pattern": "<x>", "slot": "x",
              "parts": [{"method": "date_text", "start": "2024-01-01", "end": "2024-01-02"}]}}, spark=no_spark("c")),
    ok("compose_weighted_choice_part",
       {"c": {"method": "compose", "pattern": "<x>", "slot": "x",
              "parts": [{"method": "weighted_choice", "weights": {"a": 1}}]}}, spark=no_spark("c")),
    ok("choice_map_int_cols", {"c": {"method": "choice_map", "map": MAP, "cols": [1, 2]}}, spark=no_spark("c")),
    ok("choice_map_text_and_int_cols", {"c": {"method": "choice_map", "map": MAP, "cols": ["a", 2]}}, spark=no_spark("c")),
    ok("choice_map_int_and_its_text", {"c": {"method": "choice_map", "map": MAP, "cols": [1, "1"]}}, spark=no_spark("c")),
    ok("choice_map_none_and_its_text", {"c": {"method": "choice_map", "map": MAP, "cols": [None, "None"]}}, spark=no_spark("c")),
    ok("int_key_beside_a_map_of_its_text", {1: INT, "c": {"method": "choice_map", "map": MAP, "cols": ["1", "b"]}},
       spark=no_spark("c")),
    ok("anomaly_values_fit_after_apply",
       {"a": {**INT, "apply": [lambda v: f"n{v}"], "anomaly_rate": 0.5, "anomaly_values": ["x"]}}, spark=no_modifier("a", "apply")),
    ok("anomaly_values_fit_after_len",
       {"a": {"method": "choice", "values": ["ab", "cde"], "apply": [len], "anomaly_rate": 0.5, "anomaly_values": [-1]}},
       spark=no_modifier("a", "apply")),
    ok("spark_integer_width_at_the_limit", {"x": {"method": "integer", "min": 0, "max": 2**53 - 1, "int_type": "int64"}}),
    ok("spark_integer_width_at_the_limit_negative", {"x": {"method": "integer", "min": -2**53, "max": -1, "int_type": "int64"}}),
] + [
    ok(f"int_range_ok_{i}", {"c": {"method": "integer", "min": low, "max": high, **({"int_type": kind} if kind else {})}}, spark=spark)
    for i, (low, high, kind, spark) in enumerate([
        (-128, 127, "int8", None), (0, 255, "uint8", None), (0, 65535, "uint16", None),
        (-2**63, 2**63 - 1, "int64", ("out_of_domain", "c", "c.max")), (0, 2**64 - 1, "uint64", ("out_of_domain", "c", "c.int_type")),
        (0, 2**31 - 1, None, None), (7, 7, "int8", None), (-2, 2, "int8", None),
    ])
] + [
    ok(f"spark_refused_pool_{i}", {"c": {"method": "choice", "values": pool}}, spark=POOL_REFUSED_BY_SPARK)
    for i, pool in enumerate(SPARK_REFUSED_POOLS)
] + [
    ok(f"spark_refused_weights_{i}", {"c": {"method": "weighted_choice", "weights": weights}}, spark=("out_of_domain", "c", "c.weights"))
    for i, weights in enumerate(SPARK_REFUSED_WEIGHTS)
]

# fractional weights validate on both engines, for `weighted_choice` and the pairs of `weighted_choice_map`; Spark's pool is the keys of positive weight
FRACTIONAL_WEIGHTS = [{"a": 0.25, "b": 0.75}, {"a": 1, "b": 0.5}, {"a": 0, "b": 2.5}]
RIGHT += [
    ok(f"fractional_weights_{i}", {"c": {"method": "weighted_choice", "weights": weights}}) for i, weights in enumerate(FRACTIONAL_WEIGHTS)
] + [
    ok(f"fractional_weights_map_{i}",
       {"c": {"method": "weighted_choice_map", "map": {"x": [["y", weights["a"]], ["z", weights["b"]]]}, "cols": ["x", "k"]}}, spark=no_spark("c"))
    for i, weights in enumerate(FRACTIONAL_WEIGHTS)
] + [
    ok("weights_map_pairs_summing_finitely",
       {"c": {"method": "weighted_choice_map", "map": {"A": [["x", 1e300], ["z", 1]], "B": [["y", 1e300]]}, "cols": ["x", "k"]}},
       spark=no_spark("c")),
    ok("fractional_weights_spark_pool_of_three_types_refused",
       {"c": {"method": "weighted_choice", "weights": {1: 0.5, 2.5: 0.5, "x": 0.5}}}, spark=("out_of_domain", "c", "c.weights")),
    ok("weights_domain_spark_pool_ignores_a_zero_weight_key",
       {"c": {"method": "weighted_choice", "weights": {1: 0.5, 2: 0.5, "x": 0}}}),
]

# the right rows of epoch_seconds again for `date` and `timestamp`, then `decimal` and `null_rate` on the three
RIGHT += [
    ok(f"{r['id']}_{method}", {name: {**body, "method": method} for name, body in r["spec"].items()}, spark=r["spark"])
    for r in RIGHT
    if all(body.get("method") == "epoch_seconds" for body in r["spec"].values())
    for method in ("date", "timestamp")
] + [
    ok("decimal", {"d": {"method": "decimal", "min": 0, "max": 1000, "scale": 2}}),
    ok("decimal_default_scale", {"d": {"method": "decimal", "min": -0.05, "max": 0.09}}),
    ok("decimal_scale_0", {"d": {"method": "decimal", "min": 0, "max": 10**18 - 1, "scale": 0}}, spark=WIDE),
    ok("decimal_scale_18", {"d": {"method": "decimal", "min": 0, "max": 0.5, "scale": 18}}, spark=WIDE),
    ok("decimal_precision_18", {"d": {"method": "decimal", "min": 0, "max": 10**15, "scale": 2}}, spark=WIDE),
    ok("decimal_lattice_at_2_pow_53", {"d": {"method": "decimal", "min": 0, "max": 2**53 - 1, "scale": 0}}),
    ok("decimal_lattice_wider_than_2_pow_53_by_one", {"d": {"method": "decimal", "min": 0, "max": 2**53, "scale": 0}}, spark=WIDE),
    ok("decimal_lattice_wider_than_2_pow_53", {"d": {"method": "decimal", "min": 0, "max": 10**14, "scale": 2}}, spark=WIDE),
    ok("decimal_point_interval", {"d": {"method": "decimal", "min": 1.25, "max": 1.25, "scale": 2}}),
] + [
    ok(f"{method}_null_rate", {"d": {**body, "null_rate": 0.2}}, spark=no_modifier("d", "null_rate"))
    for method, body in [("date", {"method": "date", "start": "2020-01-01", "end": "2021-01-01"}),
                         ("timestamp", {"method": "timestamp", "start": "2020-01-01", "end": "2021-01-01"}),
                         ("decimal", {"method": "decimal", "min": 0, "max": 9})]
]

RIGHT += [
    ok("compose_of_the_three_native_methods",
       {"c": {"method": "compose", "pattern": "x|x|x", "slot": "x", "parts": [
           {"method": "date", "start": "2020-01-01", "end": "2021-01-01"}, {"method": "timestamp", "start": "2020-01-01", "end": "2021-01-01"},
           {"method": "decimal", "min": 0, "max": 9}]}}, spark=no_spark("c")),
]

# a list or tuple is a value of a map pool: these built and saved to Parquet before this candidate
MAP_POOLS_OF_SEQUENCES = [
    ok("choice_map_of_tuples",
       {"c": {"method": "choice_map", "map": {"BR": [("SP", "Santos"), ("RJ", "Niteroi")], "US": [("NY", "NYC")]}, "cols": ["k", "v"]}},
       spark=no_spark("c")),
    ok("weighted_choice_map_of_lists",
       {"c": {"method": "weighted_choice_map", "map": {"a": [[["x"], 1], [["y", "z"], 3]]}, "cols": ["k", "v"]}}, spark=no_spark("c")),
    ok("choice_levels_of_tuples", {"c": {"method": "choice_levels", "map": {"a": [[(1, 2), (3, 4)], ["d"]]}, "cols": ["k", "l", "m"]}},
       spark=no_spark("c")),
]
RIGHT += MAP_POOLS_OF_SEQUENCES

RIGHT += [ok("weighted_choice_tuple_key_of_weight_0", {"c": {"method": "weighted_choice", "weights": {(1, 2): 0, "a": 1}}})]
