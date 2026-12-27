"""Wrong flat specs for the engine `check(spec, engine)`.

Each case names the record the engine returns for NumPy: its `code`, `column`
and `path` (`<column>.<name>`, `[i]` for a list item, `""` for the spec itself).
`spark` is "same" (the same record on Spark), None (Spark accepts it) or the
`(code, column, path)` Spark returns instead. `parents` is the dataset context an fk
row is checked in (`check`'s third argument), None for a constructor spec. `bug` names the ledger bug whose
repro the case translates; `ruling` names the operator ruling it pins; `fix` is
a substring of the record's `fix`; `did_you_mean` is the record's suggestion.
"""

from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd


def case(id, spec, code, column, path, spark="same", bug=None, fix="", did_you_mean=None, ruling=None, parents=None):
    return {
        "id": id, "spec": spec, "code": code, "column": column, "path": path,
        "spark": spark, "bug": bug, "ruling": ruling, "fix": fix, "did_you_mean": did_you_mean, "parents": parents,
    }


PARENTS = {"customers.id": ({"method": "pk"}, 10)}
FK = {"method": "fk", "references": "customers.id"}


def in_dataset(*args, **kwargs):
    return case(*args, parents=PARENTS, **kwargs)


def no_spark(column):
    return ("unknown_method", column, f"{column}.method")


def no_modifier(column, key):
    return ("unknown_param", column, f"{column}.{key}")


MAP = {"smartphone": ["android", "ios"], "desktop": ["windows", "linux"]}
PARTS = [{"method": "integer", "min": 0, "max": 9}, {"method": "integer", "min": 0, "max": 9}]

# the 14 wrong specs of tests/fixtures/f1_data_generator_specs_wrong.py, in the flat form
FIXTURE_CASES = [
    case("fx_not_a_dict", ["this", "is", "a", "list"], "not_a_dict", None, ""),
    case("fx_empty", {}, "empty_spec", None, ""),
    case("fx_missing_method", {"age": {"min": 0, "max": 100}}, "missing_method", "age", "age.method", fix="add method: one of integer"),
    case("fx_unknown_method", {"age": {"method": "generate_integers", "min": 0, "max": 100}},
         "unknown_method", "age", "age.method", fix="use one of integer, float"),
    case("fx_method_not_string", {"age": {"method": 12345, "min": 0, "max": 100}},
         "wrong_type", "age", "age.method"),
    case("fx_missing_max", {"age": {"method": "integer", "min": 0}}, "missing_param", "age", "age.max", fix="add max"),
    case("fx_wrong_param_type", {"age": {"method": "integer", "min": "zero", "max": "hundred"}},
         "wrong_type", "age", "age.min", fix="give min an int"),
    case("fx_method_only", {"age": {"method": "integer"}}, "missing_param", "age", "age.min", fix="add min"),
    case("fx_cols_required", {"device_os": {"method": "choice_map", "map": MAP}},
         "cols_required", "device_os", "device_os.cols", spark=no_spark("device_os")),
    case("fx_cols_not_list", {"device_os": {"method": "choice_map", "map": MAP, "cols": "device_type"}},
         "wrong_type", "device_os", "device_os.cols", spark=no_spark("device_os")),
    case("fx_apply_not_list", {"name": {"method": "choice", "values": ["john", "mary"], "apply": lambda x: x.upper()}},
         "apply_invalid", "name", "name.apply", spark=no_modifier("name", "apply")),
    case("fx_apply_not_callable", {"name": {"method": "choice", "values": ["john", "mary"], "apply": ["not_a_function"]}},
         "apply_invalid", "name", "name.apply[0]", spark=no_modifier("name", "apply")),
    case("fx_kwargs_not_dict", {"age": {"method": "integer", "kwargs": [0, 100]}},
         "legacy_kwargs", "age", "age.kwargs", fix="integer"),
    case("fx_column_not_dict", {"age": "this should be a dict"}, "wrong_type", "age", "age"),
]

# the audit's 22 probe specs, translated to the flat grammar
AUDIT_CASES = [
    case("au_old_method_name", {"a": {"method": "integers", "min": 0, "max": 9}},
         "renamed", "a", "a.method", fix="integer"),
    case("au_format_for_date_format", {"d": {"method": "date_text", "start": "2024-01-01", "end": "2024-12-31", "format": "%Y-%m-%d"}},
         "unknown_param", "d", "d.format", did_you_mean="date_format"),
    case("au_max_below_min", {"a": {"method": "integer", "min": 10, "max": 1}}, "out_of_domain", "a", "a.max"),
    case("au_two_columns_first", {"a": {"method": "integer", "min": 0},
                                  "b": {"method": "float", "min": 0, "max": 1, "decimals": "two"}},
         "missing_param", "a", "a.max"),
    case("au_two_columns_second", {"a": {"method": "integer", "min": 0},
                                   "b": {"method": "float", "min": 0, "max": 1, "decimals": "two"}},
         "wrong_type", "b", "b.decimals"),
    case("au_nested_kwargs", {"a": {"method": "integer", "kwargs": {"min": 0, "max": 9}}},
         "legacy_kwargs", "a", "a.kwargs", fix="integer"),
    case("au_low_high", {"a": {"method": "integer", "low": 0, "high": 9}}, "unknown_param", "a", "a.low"),
    case("au_values_for_weights", {"c": {"method": "weighted_choice", "values": ["a", "b"]}},
         "unknown_param", "c", "c.values"),
    case("au_date_object_bound", {"d": {"method": "date_text", "start": date(2024, 1, 1), "end": "2024-12-31"}},
         "wrong_type", "d", "d.start"),
    case("au_int32_overflow", {"a": {"method": "integer", "min": 0, "max": 5_000_000_000}},
         "out_of_domain", "a", "a.max", fix="int_type"),
    case("au_iso_datetime_bound", {"u": {"method": "epoch_seconds", "start": "2024-01-01T00:00:00", "end": "2024-12-31"}},
         "out_of_domain", "u", "u.start"),
    case("au_null_rate_inside_kwargs", {"a": {"method": "integer", "kwargs": {"min": 0, "max": 9, "null_rate": 0.1}}},
         "legacy_kwargs", "a", "a.kwargs", fix="null_rate"),
    case("au_faker_method", {"n": {"method": "faker", "provider": "name"}}, "unknown_method", "n", "n.method"),
    case("au_old_normal_name", {"x": {"method": "floats_normal", "mean": 0, "std": 1}},
         "renamed", "x", "x.method", fix="normal"),
    case("au_values_as_text", {"c": {"method": "choice", "values": "abc"}}, "wrong_type", "c", "c.values"),
    case("au_old_true_prob", {"b": {"method": "boolean", "true_prob": 0.7}},
         "renamed", "b", "b.true_prob", fix="true_rate"),
    case("au_old_transformers_key", {"n": {"method": "choice", "values": ["a"], "transformers": [str.upper]}},
         "renamed", "n", "n.transformers", fix="apply"),
    case("au_old_distincts_param", {"c": {"method": "choice", "distincts": ["a", "b"]}},
         "renamed", "c", "c.distincts", fix="values"),
    case("au_depends_on", {"a": {"method": "integer", "min": 0, "max": 9, "depends_on": "b"}},
         "unknown_param", "a", "a.depends_on"),
]

# the wrong half of the validator-family ledger repros; the accepted half is the `bug` entries of f1_corpus_right.RIGHT
LEDGER_CASES = [
    case("lg_aware_date_bounds",
         {"d": {"method": "epoch_seconds", "start": "2020-01-01 +0000", "end": "2021-01-01 +0000", "date_format": "%Y-%m-%d %z"}},
         "out_of_domain", "d", "d.start", bug="validator-accepts-aware-date-bounds"),
    case("lg_multi_map_drops_levels",
         {"c": {"method": "choice_levels", "map": {"t": [["a", "b"], ["x", "y"]]}, "cols": ["k", "l"]}},
         "cols_count", "c", "c.cols", spark=no_spark("c"), bug="distincts-multi-map-drops-levels-silently",
         fix="change cols"),
    case("lg_empty_map_pool", {"x": {"method": "choice_map", "map": {"a": []}, "cols": ["category", "value"]}},
         "out_of_domain", "x", "x.map", spark=no_spark("x"), bug="distincts-map-empty-pool-validates"),
    case("lg_empty_levels_domain", {"x": {"method": "choice_levels", "map": {}, "cols": ["a", "b"]}},
         "out_of_domain", "x", "x.map", spark=no_spark("x"), bug="distincts-multi-map-empty-domain-validates"),
    case("lg_probability_wrong_type", {"x": {"method": "boolean", "true_rate": "abc"}},
         "wrong_type", "x", "x.true_rate", bug="probability-wrong-type-escapes-validation"),
    case("lg_decimals_unbounded", {"x": {"method": "normal", "mean": 0, "std": 1, "decimals": 400}},
         "out_of_domain", "x", "x.decimals", bug="float-decimals-unbounded-validates"),
    case("lg_digit_string_nonpositive", {"z": {"method": "digit_string", "length": -1}},
         "out_of_domain", "z", "z.length", bug="int-zfilled-nonpositive-length-validates-then-raises"),
    case("lg_digit_string_above_18", {"z": {"method": "digit_string", "length": 19}},
         "out_of_domain", "z", "z.length", bug="int-zfilled-length-above-18-validates-then-raises"),
    case("lg_unknown_dtype", {"a": {"method": "integer", "min": 1, "max": 5, "dtype": "int"}},
         "unknown_param", "a", "a.dtype", bug="validator-engine-schema-drift"),
    case("lg_args_key", {"x": {"method": "integer", "args": [1]}},
         "renamed", "x", "x.args", bug="method-registry-has-five-owners", fix="use the parameters by name"),
    case("lg_date_text_bad_format", {"d": {"method": "date_text", "start": "01/01/2020", "end": "2023-01-01"}},
         "out_of_domain", "d", "d.start", bug="validated-specs-fail-in-generation"),
    case("lg_date_text_start_after_end", {"d": {"method": "date_text", "start": "2024-01-01", "end": "2023-01-01"}},
         "out_of_domain", "d", "d.end", bug="validated-specs-fail-in-generation"),
    case("lg_epoch_seconds_bad_date", {"u": {"method": "epoch_seconds", "start": "2020-13-45", "end": "2021-01-01"}},
         "out_of_domain", "u", "u.start", bug="validated-specs-fail-in-generation"),
    case("lg_weights_all_zero", {"c": {"method": "weighted_choice", "weights": {"a": 0, "b": 0}}},
         "out_of_domain", "c", "c.weights", bug="validated-specs-fail-in-generation"),
    case("lg_choice_mixed_types", {"c": {"method": "choice", "values": ["a", 1]}},
         "out_of_domain", "c", "c.values", spark=None, bug="validated-specs-fail-in-generation"),
    case("lg_compose_long_slot",
         {"c": {"method": "compose", "pattern": "ab-ab", "slot": "ab", "parts": [{"method": "choice", "values": ["1", "2"]}] * 2}},
         "out_of_domain", "c", "c.slot", spark=no_spark("c"), bug="validated-specs-fail-in-generation",
         fix="change slot"),
    case("lg_negative_weight", {"c": {"method": "weighted_choice", "weights": {"a": -1, "b": 2}}},
         "out_of_domain", "c", "c.weights", bug="distincts-prop-negative-weight-drops-value",
         fix="change weights"),
    case("lg_non_string_name", {"c": {"method": "integer", "min": 0, "max": 9, 7: 1}},
         "unknown_param", "c", "c.7", bug="validator-non-string-kwarg-raises-typeerror"),
    case("lg_spark_pool_with_none", {"c": {"method": "choice", "values": ["x", "y", None]}},
         "out_of_domain", "c", "c.values", spark=None, bug="spark-mixed-type-pool-refused"),
    case("lg_spark_pool_bool_and_int", {"c": {"method": "choice", "values": [1, True]}},
         "out_of_domain", "c", "c.values", bug="spark-pool-types-fail-or-corrupt"),
]

# rules the other lists leave unhit: cols, outputs, pk and fk keys, the crc32 stream key, nested parts
RULE_CASES = [
    case("rl_duplicate_cols", {"a": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["k", "k"]}},
         "duplicate_output", "a", "a.cols", spark=no_spark("a"), fix="give each output a name no other column has"),
    case("rl_output_taken_by_a_column",
         {"a": {"method": "integer", "min": 0, "max": 1},
          "b": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["a", "v"]}},
         "duplicate_output", "b", "b.cols", spark=no_spark("b")),
    case("rl_map_one_name", {"a": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["k"]}},
         "cols_count", "a", "a.cols", spark=no_spark("a")),
    case("rl_two_names_on_ordinary", {"a": {"method": "integer", "min": 0, "max": 1, "cols": ["x", "y"]}},
         "cols_count", "a", "a.cols", spark=no_modifier("a", "cols")),
    case("rl_pk_unknown_style", {"id": {"method": "pk", "style": "random"}}, "out_of_domain", "id", "id.style"),
    case("rl_pk_permuted_without_domain", {"id": {"method": "pk", "style": "permuted"}},
         "key_rule", "id", "id.domain"),
    case("rl_pk_step_zero", {"id": {"method": "pk", "step": 0}}, "key_rule", "id", "id.step"),
    case("rl_pk_format_without_field", {"id": {"method": "pk", "format": "C-"}}, "key_rule", "id", "id.format"),
    case("rl_crc32_equal_names",
         {"plumless": {"method": "integer", "min": 0, "max": 9}, "buckeroo": {"method": "integer", "min": 0, "max": 9}},
         "stream_collision", "buckeroo", "buckeroo", spark=None),
    case("rl_part_out_of_domain",
         {"c": {"method": "compose", "pattern": "x-x", "slot": "x",
                "parts": [PARTS[0], {"method": "integer", "min": 5, "max": 1}]}},
         "out_of_domain", "c", "c.parts[1].max", spark=no_spark("c")),
    case("rl_parts_count", {"c": {"method": "compose", "pattern": "x-x", "slot": "x", "parts": PARTS[:1]}},
         "out_of_domain", "c", "c.parts", spark=no_spark("c")),
    case("rl_part_method_not_ordinary",
         {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "pk"}]}},
         "unknown_method", "c", "c.parts[0].method", spark=no_spark("c")),
]

BORN = {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0}


def born(**changes):
    return {"o": {**FK, "born_before": {**BORN, **changes}}}


LEGACY_KWARGS_FK = {"o": {"method": "fk", "kwargs": {
    "parent": {"method": "pk", "kwargs": {"start": 1, "format": "P{}"}}, "parent_size": 100, "skew": 0.5}}}


# the rules the first review's mutations left alive, and the grill's rulings on anomaly values, apply and legacy kwargs
RULING_CASES = [
    case("rl_anomaly_rate_without_values", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5}},
         "missing_param", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_anomaly_values_empty", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5, "anomaly_values": []}},
         "missing_param", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_anomaly_value_not_scalar",
         {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5, "anomaly_values": [[1, 2]]}},
         "out_of_domain", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_apply_on_pk", {"id": {"method": "pk", "apply": [str]}}, "unknown_param", "id", "id.apply"),
    case("rl_non_finite_mean", {"x": {"method": "normal", "mean": float("inf"), "std": 1}}, "out_of_domain", "x", "x.mean",
         ruling="ruling-14"),
    case("rl_non_finite_std", {"x": {"method": "normal", "mean": 0, "std": float("nan")}}, "out_of_domain", "x", "x.std",
         ruling="ruling-14"),
    in_dataset("rl_anomaly_values_on_fk", {"o": {**FK, "anomaly_values": [1]}}, "unknown_param", "o", "o.anomaly_values",
         ruling="ruling-13"),
    case("rl_anomaly_values_on_correlated",
         {"c": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["k", "v"], "anomaly_values": [1]}},
         "unknown_param", "c", "c.anomaly_values", spark=no_spark("c"), ruling="ruling-13"),
    case("rl_null_rate_on_a_compose_part",
         {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "integer", "min": 0, "max": 9, "null_rate": 0.1}]}},
         "unknown_param", "c", "c.parts[0].null_rate", spark=no_spark("c"), ruling="ruling-13"),
    case("rl_two_names_on_pk", {"id": {"method": "pk", "cols": ["x", "y"]}}, "cols_count", "id", "id.cols",
         spark=no_modifier("id", "cols"), ruling="ruling-13"),
    case("rl_levels_unequal_counts",
         {"c": {"method": "choice_levels", "map": {"a": [["b"], ["c"]], "d": [["e"]]}, "cols": ["k", "l", "m"]}},
         "out_of_domain", "c", "c.map", spark=no_spark("c")),
    in_dataset("rl_born_before_missing_field", {"o": {**FK, "born_before": {k: v for k, v in BORN.items() if k != "child_rate"}}},
         "missing_param", "o", "o.born_before.child_rate"),
    in_dataset("rl_born_before_bool", born(parent_start=True), "wrong_type", "o", "o.born_before.parent_start"),
    in_dataset("rl_born_before_non_finite", born(child_start=float("inf")), "out_of_domain", "o", "o.born_before.child_start"),
    in_dataset("rl_born_before_rate_zero", born(parent_rate=0), "out_of_domain", "o", "o.born_before.parent_rate"),
    in_dataset("rl_born_before_extra_name", born(extra=1), "unknown_param", "o", "o.born_before.extra"),
    in_dataset("rl_born_before_not_a_mapping", {"o": {**FK, "born_before": [1]}}, "wrong_type", "o", "o.born_before"),
    case("rl_legacy_kwargs_with_old_method_name", {"a": {"method": "integers", "kwargs": {"min": 0, "max": 9}}},
         "legacy_kwargs", "a", "a.kwargs", fix="{'method': 'integer', 'min': 0, 'max': 9}"),
    case("rl_old_method_name_beside_kwargs", {"a": {"method": "integers", "kwargs": {"min": 0, "max": 9}}},
         "renamed", "a", "a.method", fix="integer"),
    case("rl_legacy_kwargs_with_old_param_name", {"b": {"method": "boolean", "kwargs": {"true_prob": 0.3}}},
         "legacy_kwargs", "b", "b.kwargs", fix="{'method': 'boolean', 'true_rate': 0.3}"),
    in_dataset("rl_born_before_method_key", born(method="fk"), "unknown_param", "o", "o.born_before.method", ruling="ruling-13"),
    case("rl_legacy_kwargs_on_a_0_8_fk", LEGACY_KWARGS_FK, "legacy_kwargs", "o", "o.kwargs"),
    case("rl_legacy_kwargs_on_a_0_8_compose", {"c": {"method": "complex_distincts", "transformers": [], "kwargs": {
             "pattern": "x-x", "replacement": "x", "templates": [
                 {"method": "integers", "kwargs": {"min": 0, "max": 9}}, {"method": "booleans", "kwargs": {"true_prob": 0.3}}]}}},
         "legacy_kwargs", "c", "c.kwargs"),
    case("rl_column_named_args_without_a_method", {"args": {"min": 0, "max": 9}}, "missing_method", "args", "args.method"),
    case("rl_column_named_transformers_without_a_method", {"transformers": {"min": 0}},
         "missing_method", "transformers", "transformers.method"),
    case("rl_spec_level_constraints", {"constraints": {"pk": "id"}, "a": {"method": "integer", "min": 0, "max": 1}},
         "renamed", "constraints", "constraints", fix="pk and fk columns"),
]

# a column name is text or an integer only; a bool is not an integer here
NAME_CASES = [
    case(f"rl_name_{label}", {key: {"method": "integer", "min": 0, "max": 9}}, "wrong_type", str(key), str(key), ruling="ruling-15")
    for label, key in [("float", 1.5), ("none", None), ("tuple", ("a", 1)), ("frozenset", frozenset({"a"})), ("bool", True)]
]

# pools the 0.8.1 Spark intake writes faithfully that NumPy refuses for holding two types
SPARK_POOL_CASES = [
    case(f"sp_pool_{i}", {"c": {"method": "choice", "values": pool}}, "out_of_domain", "c", "c.values",
         spark=None, bug="spark-mixed-type-pool-refused")
    for i, pool in enumerate([
        [1, 2.5], ["x", None], [1, "x"], [True, "x"], ["x", 1, 2.5], [True, "x", 2.5], [True, None],
        [date(2020, 1, 1), None], [1, 2.5, None], [Decimal("1.5"), "x"], [np.int64(1), 1], [np.float64(2.5), 2.5],
        [True, np.True_], [pd.Timestamp("2020-01-01"), None], [2**70, "x"],
    ])
]

# pools Spark's own inference refuses, one of them past the one-type rule NumPy and Spark share
SPARK_INFERENCE_CASES = [
    case("sp_merge_bool_and_float", {"c": {"method": "choice", "values": [True, 2.5]}}, "out_of_domain", "c", "c.values"),
    case("sp_date_beside_text", {"c": {"method": "choice", "values": [date(2020, 1, 1), "x"]}}, "out_of_domain", "c", "c.values"),
]

INT = {"method": "integer", "min": 0, "max": 9}
CM = {"x": ["y"]}
WCM = {"method": "weighted_choice_map", "cols": ["x", "k"]}
CHOICE_MAP = {"method": "choice_map", "cols": ["x", "k"]}


def key(**changes):
    return {"id": {"method": "pk", **changes}}


def child(**changes):
    return {"pid": {**FK, **changes}}


class T1:
    pass


T2 = type("T1", (), {})

# pk rules: one row per refusal
PK_CASES = [
    case("pk_permuted_domain_zero", key(style="permuted", domain=0), "key_rule", "id", "id.domain"),
    case("pk_start_float", key(start=1.5), "wrong_type", "id", "id.start"),
    case("pk_step_text", key(step="2"), "wrong_type", "id", "id.step"),
    case("pk_key_float", key(style="permuted", domain=10, key=0.5), "wrong_type", "id", "id.key"),
    case("pk_sequence_takes_no_domain", key(domain=5, key=3), "key_rule", "id", "id.domain"),
    case("pk_permuted_takes_no_step", key(style="permuted", domain=5, step=2), "key_rule", "id", "id.step"),
    case("pk_permuted_start_plus_domain_beyond_int64", key(style="permuted", domain=2**62, start=2**62 + 1),
         "key_rule", "id", "id.domain"),
    case("pk_permuted_domain_beyond_2_pow_62", key(style="permuted", domain=2**62 + 1), "key_rule", "id", "id.domain"),
] + [
    case(f"pk_format_{i}", key(**changes), "key_rule", "id", "id.format")
    for i, changes in enumerate([
        {"format": "C-{}-{}"}, {"format": "C-{x}"}, {"format": "C-{1}"}, {"format": "{:s}"}, {"format": "{:.0e}"},
        {"start": 2**60, "format": "{:.0%}"}, {"format": "{:.2d}"}, {"format": "{!s:.1}"}, {"format": "C-{:{}}"},
        {"format": "{:{x}}"}, {"format": "{0:{0}}"},
    ])
]

# fk rules and the born_before values
FK_CASES = [
    in_dataset("fk_skew_negative", child(skew=-0.1), "out_of_domain", "pid", "pid.skew"),
    in_dataset("fk_skew_text", child(skew="1"), "wrong_type", "pid", "pid.skew"),
    in_dataset("fk_skew_bool", child(skew=True), "wrong_type", "pid", "pid.skew"),
    in_dataset("fk_skew_nan", child(skew=float("nan")), "out_of_domain", "pid", "pid.skew"),
    in_dataset("fk_skew_inf", child(skew=float("inf")), "out_of_domain", "pid", "pid.skew"),
    in_dataset("fk_seed", child(seed=1), "unknown_param", "pid", "pid.seed"),
    in_dataset("fk_born_before_none", {"o": {**FK, "born_before": None}}, "wrong_type", "o", "o.born_before"),
    in_dataset("fk_born_before_decimal", born(parent_start=Decimal("1")), "wrong_type", "o", "o.born_before.parent_start"),
    in_dataset("fk_born_before_fraction", born(parent_start=Fraction(1, 2)), "wrong_type", "o", "o.born_before.parent_start"),
    in_dataset("fk_born_before_numpy_int", born(parent_start=np.int64(1)), "wrong_type", "o", "o.born_before.parent_start"),
    in_dataset("fk_born_before_rate_negative", born(child_rate=-1.0), "out_of_domain", "o", "o.born_before.child_rate"),
    in_dataset("fk_born_before_non_string_name", {"o": {**FK, "born_before": {**BORN, 7: 1}}},
         "unknown_param", "o", "o.born_before.7"),
]

# the hand form and a reference given to a constructor: one spec, one record per defect
HAND_FORM = {"c": {"method": "fk", "parent": {"method": "pk"}, "parent_size": 9}}
HAND_FORM_CASES = [
    case("fk_hand_form_parent_renamed", HAND_FORM, "renamed", "c", "c.parent", fix="references"),
    case("fk_hand_form_references_missing", HAND_FORM, "missing_param", "c", "c.references"),
    case("fk_hand_form_parent_size_unknown", HAND_FORM, "unknown_param", "c", "c.parent_size"),
    case("fk_hand_form_needs_a_dataset", HAND_FORM, "key_rule", "c", "c", fix="from_dataset"),
    case("fk_references_in_a_constructor", {"c": FK}, "key_rule", "c", "c", fix="from_dataset"),
    case("rl_legacy_kwargs_on_a_0_8_fk_needs_a_dataset", LEGACY_KWARGS_FK, "key_rule", "o", "o", fix="from_dataset"),
]

# pools, weights, correlated maps and cols
MAP_CASES = [
    case("wcm_negative_weight", {"c": {**WCM, "map": {"x": [["y", -1], ["z", 2]]}}}, "out_of_domain", "c", "c.map",
         spark=no_spark("c")),
    case("wcm_all_zero", {"c": {**WCM, "map": {"x": [["y", 0], ["z", 0]]}}}, "out_of_domain", "c", "c.map", spark=no_spark("c")),
    case("wcm_negative_weight_on_an_unhashable_value", {"c": {**WCM, "map": {"x": [[["u"], -1], ["v", 2]]}}},
         "out_of_domain", "c", "c.map", spark=no_spark("c")),
    case("wcm_negative_weight_on_a_repeated_value", {"c": {**WCM, "map": {"x": [["y", -1], ["y", 2]]}}},
         "out_of_domain", "c", "c.map", spark=no_spark("c")),
    case("cm_categories_of_two_types", {"c": {**CHOICE_MAP, "map": {1: ["x"], "a": ["y"]}}}, "out_of_domain", "c", "c.map",
         spark=no_spark("c")),
    case("cm_without_map", {"c": {"method": "choice_map", "cols": ["a", "b"]}}, "missing_param", "c", "c.map",
         spark=no_spark("c")),
    case("levels_with_an_empty_level",
         {"c": {"method": "choice_levels", "cols": ["a", "b", "c"], "map": {"only": [["x"], []]}}},
         "out_of_domain", "c", "c.map", spark=no_spark("c")),
    case("levels_with_four_names",
         {"c": {"method": "choice_levels", "map": {"t": [["a", "b"], ["x", "y"]]}, "cols": ["k", "l", "m", "n"]}},
         "cols_count", "c", "c.cols", spark=no_spark("c")),
    case("choice_two_classes_with_one_name", {"c": {"method": "choice", "values": [T1(), T2()]}}, "out_of_domain", "c", "c.values",
         spark=None),
    case("cols_empty", {"c": {**INT, "cols": []}}, "cols_count", "c", "c.cols",
         spark=no_modifier("c", "cols")),
    case("cols_tuple", {"c": {**INT, "cols": ("a",)}}, "wrong_type", "c", "c.cols", spark=no_modifier("c", "cols")),
    case("cols_text_on_an_ordinary_column", {"a": INT, "x": {**INT, "cols": "a"}}, "wrong_type", "x", "x.cols",
         spark=no_modifier("x", "cols")),
    case("two_keys_one_text_both_wrong", {1: {**INT, "max": "x"}, "1": {**INT, "max": "y"}}, "wrong_type", 1, "1.max"),
    case("cols_of_one_int_twice", {"c": {**INT, "cols": [1, 1]}}, "duplicate_output", "c", "c.cols",
         spark=no_modifier("c", "cols")),
    case("cols_of_a_map_one_int_twice", {"c": {**CHOICE_MAP, "map": CM, "cols": [1, 1]}}, "duplicate_output", "c", "c.cols",
         spark=no_spark("c")),
    case("cols_true_and_one", {"c": {**CHOICE_MAP, "map": CM, "cols": [True, 1]}}, "duplicate_output", "c", "c.cols",
         spark=no_spark("c")),
    case("cols_taken_by_a_pk", {"id": {"method": "pk"}, "m": {**CHOICE_MAP, "map": CM, "cols": ["k", "id"]}},
         "duplicate_output", "m", "m.cols", spark=no_spark("m")),
    in_dataset("cols_taken_by_an_fk", {"pid": FK,
                                       "m": {**CHOICE_MAP, "map": CM, "cols": ["pid", "b"]}},
         "duplicate_output", "m", "m.cols", spark=no_spark("m")),
    case("cols_shared_by_a_text_key_and_an_int_key",
         {"1": {**CHOICE_MAP, "map": CM, "cols": ["a", "b"]}, 1: {**CHOICE_MAP, "map": CM, "cols": ["a", "c"]}},
         "duplicate_output", 1, "1.cols", spark=no_spark(1)),
    case("compose_part_with_an_unknown_name",
         {"c": {"method": "compose", "pattern": "<x>", "slot": "x", "parts": [{**INT, "dtype": "int8"}]}},
         "unknown_param", "c", "c.parts[0].dtype", spark=no_spark("c")),
    case("compose_part_without_min",
         {"c": {"method": "compose", "pattern": "<x>", "slot": "x", "parts": [{"method": "integer", "max": 9}]}},
         "missing_param", "c", "c.parts[0].min", spark=no_spark("c")),
    case("compose_part_a_correlated_method",
         {"c": {"method": "compose", "pattern": "<x>", "slot": "x", "parts": [{**CHOICE_MAP, "map": CM}]}},
         "unknown_method", "c", "c.parts[0].method", spark=no_spark("c")),
    case("compose_long_slot_beside_a_bad_part",
         {"c": {"method": "compose", "pattern": "ab-ab", "slot": "ab", "parts": [INT, {"method": "integer", "max": 9}]}},
         "out_of_domain", "c", "c.slot", spark=no_spark("c")),
    case("compose_bad_part_beside_a_long_slot",
         {"c": {"method": "compose", "pattern": "ab-ab", "slot": "ab", "parts": [INT, {"method": "integer", "max": 9}]}},
         "missing_param", "c", "c.parts[1].min", spark=no_spark("c")),
] + [
    case(f"{method}_takes_no_{modifier}",
         {"c": {"method": method, **body, modifier: 0.5, **({"anomaly_values": [99]} if modifier == "anomaly_rate" else {})}},
         "unknown_param", "c", f"c.{modifier}", spark="same" if method in ("pk", "fk") else no_spark("c"),
         parents=PARENTS if method == "fk" else None)
    for method, body in [
        ("choice_map", {"map": {"a": ["b"]}, "cols": ["category", "value"]}),
        ("weighted_choice_map", {"map": {"a": [["b", 1]]}, "cols": ["category", "value"]}),
        ("choice_levels", {"map": {"a": [["b"]]}, "cols": ["category", "value"]}),
        ("compose", {"pattern": "x", "slot": "x", "parts": [{"method": "choice", "values": ["a"]}]}),
        ("pk", {}),
        ("fk", {"references": "customers.id"}),
    ]
    for modifier in ("null_rate", "anomaly_rate")
    if (method, modifier) != ("fk", "null_rate")
]

# one column with three defects: each is its own record
THREE_DEFECTS = {"dados": {"method": "integer", "min": "zero", "transformers": "nao_eh_lista"}}
DEFECT_CASES = [
    case("three_defects_wrong_type", THREE_DEFECTS, "wrong_type", "dados", "dados.min"),
    case("three_defects_missing_param", THREE_DEFECTS, "missing_param", "dados", "dados.max"),
    case("three_defects_renamed", THREE_DEFECTS, "renamed", "dados", "dados.transformers", fix="apply"),
]

# integer bounds against the width of the type
INT_RANGE_CASES = [
    case(f"int_range_{i}", {"c": {"method": "integer", "min": low, "max": high, **({"int_type": kind} if kind else {})}},
         "out_of_domain", "c", f"c.{name}", spark=spark)
    for i, (low, high, kind, name, spark) in enumerate([
        (0, 128, "int8", "max", "same"), (-129, 0, "int8", "min", "same"), (0, 256, "uint8", "max", "same"),
        (-1, 5, "uint8", "min", "same"), (0, 65536, "uint16", "max", "same"), (0, 2**63, "int64", "max", "same"),
        (-2**63 - 1, 0, "int64", "min", "same"), (0, 2**64, "uint64", "max", "same"),
        (0, 2**31, None, "max", "same"), (-2**31 - 1, 0, None, "min", "same"), (0, 2**63, None, "max", "same"),
    ])
]

# date bounds and directives
DATE_CASES = [
    case("date_text_directive_outside_the_supported_set",
         {"d": {"method": "date_text", "start": "Jan 01 2020", "end": "Dec 31 2024", "date_format": "%b %d %Y"}},
         "out_of_domain", "d", "d.date_format", fix="use %Y %m %d %H %M %S %f"),
    case("date_text_percent_directive",
         {"d": {"method": "date_text", "start": "2020-01-01", "end": "2021-01-01", "date_format": "%Y-%m-%d %%"}},
         "out_of_domain", "d", "d.date_format"),
    case("epoch_seconds_aware_end", {"d": {"method": "epoch_seconds", "start": "2020-01-01", "end": "2021-01-01 +0000",
                                           "date_format": "%Y-%m-%d %z"}}, "out_of_domain", "d", "d.end"),
] + [
    case(f"{method}_{label}", {"d": {"method": method, "start": start, "end": end, "date_format": "%d/%m/%Y"}},
         "out_of_domain", "d", f"d.{name}")
    for method in ("date_text", "epoch_seconds")
    for label, start, end, name in [
        ("start_unparseable", "not-a-date", "2021-01-01", "start"), ("end_unparseable", "2020-01-01", "not-a-date", "end"),
        ("start_equals_end", "2021-01-01", "2021-01-01", "end"), ("start_after_end", "2022-01-01", "2021-01-01", "end"),
    ]
] + [
    case("date_text_bound_in_a_repeated_directive_format",
         {"d": {"method": "date_text", "start": "2020 2020", "end": "2021-01-01", "date_format": "%Y %Y"}},
         "out_of_domain", "d", "d.start", bug="date-format-directive-rule-misses-repeat-and-empty")
]

# float and distribution domains
FLOAT_CASES = [
    case("float_decimals_309", {"c": {"method": "float", "min": 0, "max": 1, "decimals": 309}}, "out_of_domain", "c", "c.decimals"),
    case("float_span_overflows_float64", {"v": {"method": "float", "min": -1e308, "max": 1e308, "decimals": 0}},
         "out_of_domain", "v", "v.max"),
    case("float_lattice_empty", {"x": {"method": "float", "min": 9.991, "max": 9.991, "decimals": 2}}, "out_of_domain", "x", "x.max"),
    case("float_min_above_max", {"x": {"method": "float", "min": 10, "max": 0, "decimals": 2}}, "out_of_domain", "x", "x.max"),
    case("float_min_minus_inf", {"x": {"method": "float", "min": float("-inf"), "max": 1, "decimals": 2}},
         "out_of_domain", "x", "x.min"),
    case("float_max_inf", {"x": {"method": "float", "min": 0, "max": float("inf"), "decimals": 2}}, "out_of_domain", "x", "x.max"),
    case("float_min_nan", {"x": {"method": "float", "min": float("nan"), "max": 1, "decimals": 2}}, "out_of_domain", "x", "x.min"),
    case("normal_negative_std", {"x": {"method": "normal", "mean": 0, "std": -1, "decimals": 2}}, "out_of_domain", "x", "x.std"),
    case("normal_decimals_2_pow_31", {"x": {"method": "normal", "mean": 0, "std": 1, "decimals": 2**31}},
         "out_of_domain", "x", "x.decimals"),
    case("normal_missing_std", {"height": {"method": "normal", "mean": 170.0}}, "missing_param", "height", "height.std", fix="add std"),
    case("poisson_mean_beyond_int64", {"x": {"method": "poisson", "mean": float(2**63)}}, "out_of_domain", "x", "x.mean",
         spark=no_spark("x")),
    case("poisson_mean_above_one_million", {"v": {"method": "poisson", "mean": 10**6 + 1}}, "out_of_domain", "v", "v.mean",
         spark=no_spark("v")),
    case("poisson_mean_negative", {"x": {"method": "poisson", "mean": -1}}, "out_of_domain", "x", "x.mean", spark=no_spark("x")),
    case("poisson_mean_10_pow_400", {"x": {"method": "poisson", "mean": 10**400}}, "out_of_domain", "x", "x.mean",
         spark=no_spark("x")),
    case("zipf_exponent_one", {"x": {"method": "zipf", "exponent": 1}}, "out_of_domain", "x", "x.exponent", spark=no_spark("x")),
    case("exponential_scale_zero", {"x": {"method": "exponential", "scale": 0}}, "out_of_domain", "x", "x.scale",
         spark=no_spark("x")),
    case("lognormal_std_negative", {"x": {"method": "lognormal", "std": -1}}, "out_of_domain", "x", "x.std", spark=no_spark("x")),
] + [
    case(f"{method}_decimals_{label}", {"x": {"method": method, "decimals": value}}, code, "x", "x.decimals", spark=no_spark("x"))
    for method in ("exponential", "lognormal")
    for label, value, code in [("negative", -1, "out_of_domain"), ("309", 309, "out_of_domain"),
                               ("2_pow_31", 2**31, "out_of_domain")]
] + [
    case("exponential_decimals_fraction", {"x": {"method": "exponential", "decimals": 1.5}}, "wrong_type", "x", "x.decimals",
         spark=no_spark("x")),
]

# a number a float cannot hold is out_of_domain, never an OverflowError
HUGE_CASES = [
    case("float_max_beyond_float64", {"v": {"method": "float", "min": 0, "max": 10**400, "decimals": 0}},
         "out_of_domain", "v", "v.max"),
    case("normal_mean_beyond_float64", {"x": {"method": "normal", "mean": 10**400, "std": 1}}, "out_of_domain", "x", "x.mean"),
    case("lognormal_std_beyond_float64", {"x": {"method": "lognormal", "std": 10**400}}, "out_of_domain", "x", "x.std",
         spark=no_spark("x")),
    case("lognormal_mean_beyond_float64", {"x": {"method": "lognormal", "mean": 10**400}}, "out_of_domain", "x", "x.mean",
         spark=no_spark("x")),
    case("exponential_scale_beyond_float64", {"x": {"method": "exponential", "scale": 10**400}}, "out_of_domain", "x", "x.scale",
         spark=no_spark("x")),
    case("zipf_exponent_beyond_float64", {"x": {"method": "zipf", "exponent": 10**400}}, "out_of_domain", "x", "x.exponent",
         spark=no_spark("x")),
]

# a wrong type on every numeric parameter of a column: each its own record; modifier rates; anomaly values
TYPE_CASES = [
    case(f"{method}_{name}_text", {"c": {"method": method, **{n: "x" for n in names}}}, "wrong_type", "c", f"c.{name}",
         spark="same" if method in ("integer", "float", "normal") else no_spark("c"))
    for method, names in [("integer", ("min",)), ("float", ("min", "max", "decimals")), ("normal", ("mean", "std", "decimals")),
                          ("exponential", ("scale", "decimals")), ("lognormal", ("mean", "std", "decimals")),
                          ("poisson", ("mean",)), ("zipf", ("exponent",))]
    for name in names
] + [
    case(f"{modifier}_{label}", {"c": {**INT, modifier: value}}, code, "c", f"c.{modifier}", spark=no_modifier("c", modifier))
    for modifier in ("null_rate", "anomaly_rate")
    for label, value, code in [("text", "often", "wrong_type"), ("below_zero", -0.1, "out_of_domain"),
                               ("above_one", 1.1, "out_of_domain")]
] + [
    case("anomaly_value_an_object", {"c": {**INT, "anomaly_rate": 1, "anomaly_values": [object()]}}, "out_of_domain", "c",
         "c.anomaly_values", spark=no_modifier("c", "anomaly_rate")),
]

# digit_string lengths outside 1..18
LENGTH_CASES = [
    case(f"digit_string_length_{length}", {"z": {"method": "digit_string", "length": length}}, "out_of_domain", "z", "z.length")
    for length in (0, 5000, 10**7)
]

# the record carries the nearest known name
SUGGESTION_CASES = [
    case("dm_method", {"c": {"method": "integerz", "min": 0, "max": 9}}, "unknown_method", "c", "c.method", did_you_mean="integer"),
    case("dm_param", {"c": {"method": "integer", "min": 0, "max": 9, "mni": 5}}, "unknown_param", "c", "c.mni",
         did_you_mean="min"),
    case("dm_param_beside_a_non_string_name", {"c": {"method": "integer", "min": 0, "max": 9, "mni": 5, 7: 1}},
         "unknown_param", "c", "c.mni", did_you_mean="min"),
    case("dm_column_key", {"c": {**INT, "null_rat": 0.1}}, "unknown_param", "c", "c.null_rat", did_you_mean="null_rate"),
    case("dm_pk_param", {"c": {"method": "pk", "strat": 1}}, "unknown_param", "c", "c.strat", did_you_mean="start"),
]

# a weight is a finite int or float, not a bool, not negative, one positive, a finite float64 sum; one rule for `weights` and the map pairs
NAN, INF = float("nan"), float("inf")
BAD_WEIGHTS = [
    ("bool", {"a": True, "b": 1}, "wrong_type"), ("text", {"a": "1", "b": 1}, "wrong_type"),
    ("negative_fraction", {"a": -0.5, "b": 1}, "out_of_domain"), ("nan", {"a": NAN, "b": 1}, "out_of_domain"),
    ("infinite", {"a": INF, "b": 1}, "out_of_domain"), ("all_zero_floats", {"a": 0.0, "b": 0.0}, "out_of_domain"),
    ("sum_beyond_float64", {"a": 1e308, "b": 1e308}, "out_of_domain"), ("int_beyond_float64", {"a": 10**400, "b": 1}, "out_of_domain"),
    ("ints_summing_beyond_float64", {"a": 10**308, "b": 10**308, "c": 1}, "out_of_domain"),
]
WEIGHT_CASES = [
    case(f"weights_domain_{name}", {"c": {"method": "weighted_choice", "weights": weights}}, code, "c", "c.weights")
    for name, weights, code in BAD_WEIGHTS
] + [
    case(f"weights_domain_map_{name}", {"c": {**WCM, "map": {"x": [[k, w] for k, w in weights.items()]}}}, code, "c", "c.map", spark=no_spark("c"))
    for name, weights, code in BAD_WEIGHTS
] + [
    case("weights_domain_map_sum_beyond_float64_over_every_pair",
         {"c": {**WCM, "map": {"A": [["x", 1e308], ["z", 1]], "B": [["y", 1e308]]}}}, "out_of_domain", "c", "c.map", spark=no_spark("c")),
]

# pools of two types that NumPy refuses and Spark cannot write into one column either
SPARK_MIXED_CASES = [
    case(f"sp_mixed_{i}", {"c": {"method": "choice", "values": pool}}, "out_of_domain", "c", "c.values")
    for i, pool in enumerate([
        [True, date(2020, 1, 1)], [True, datetime(2020, 1, 1, 3)], [1, date(2020, 1, 1)], [2.5, datetime(2020, 1, 1, 3)],
        [date(2020, 1, 1), datetime(2020, 1, 1, 3)], [Decimal("1.5"), 1], [b"a", 1], [1, 2.5, "x"],
        [datetime(2020, 1, 1, 3), "x", None], ["x", date(2020, 1, 1)], [b"a", "x"], [pd.Timestamp("2020-01-01"), "x"],
        ["x", [1]], [Fraction(1, 2), 1], [np.int64(1), "x"], [np.True_, None], [None, np.True_], [np.True_, "x"],
    ])
]

# a list or tuple is never one value of a pool; the fix of each row leads to a spec that works
SINGLE = "use single values, not lists or tuples,"
FIX_CASES = [
    case("anomaly_values_alone", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_values": [99]}},
         "missing_param", "a", "a.anomaly_rate", spark=no_modifier("a", "anomaly_values"), fix="add anomaly_rate"),
    case("choice_of_tuples", {"c": {"method": "choice", "values": [(1, 2)]}}, "out_of_domain", "c", "c.values",
         fix=f"{SINGLE} in values"),
    case("choice_of_lists", {"c": {"method": "choice", "values": [[1], [2]]}}, "out_of_domain", "c", "c.values",
         fix=f"{SINGLE} in values"),
    case("weighted_choice_of_tuples", {"c": {"method": "weighted_choice", "weights": {(1, 2): 1}}}, "out_of_domain", "c", "c.weights",
         fix=f"{SINGLE} as the keys of weights"),
    case("compose_part_of_tuples",
         {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "choice", "values": [(1, 2)]}]}},
         "out_of_domain", "c", "c.parts[0].values", spark=no_spark("c"), fix=f"{SINGLE} in values"),
    case("choice_ints_and_floats", {"c": {"method": "choice", "values": [1, 2.5]}}, "out_of_domain", "c", "c.values",
         spark=None, fix="write every value as a float"),
    case("date_text_start_in_another_format", {"d": {"method": "date_text", "start": "01/02/2024", "end": "2024-12-31"}},
         "out_of_domain", "d", "d.start", fix="write start in that format or set date_format"),
    case("constant_of_a_list", {"c": {"method": "constant", "value": [1]}}, "wrong_type", "c", "c.value",
         spark=no_spark("c"), fix="give value a scalar"),
    case("choice_text_beside_an_array", {"c": {"method": "choice", "values": ["a", np.array([1, 2])]}}, "out_of_domain", "c", "c.values",
         fix="write every value as one type"),
    case("choice_text_beside_a_series", {"c": {"method": "choice", "values": ["a", pd.Series([1, 2])]}}, "out_of_domain", "c",
         "c.values", fix="write every value as one type"),
] + [
    case(label, {"c": {"method": method, "map": pools, "cols": names}}, "cols_count", "c", "c.cols", spark=no_spark("c"), fix="change cols")
    for label, method, pools, names in [
        ("levels_of_mixed_types_and_fewer_names", "choice_levels", {"a": [[1, "x"], ["d"], ["e"]]}, ["k", "l"]),
        ("levels_arrow_cannot_type_and_fewer_names", "choice_levels", {"a": [[10**30], ["d"], ["e"]]}, ["k", "l"]),
        ("levels_of_mixed_types_and_more_names", "choice_levels", {"a": [[1, "x"], ["d"]]}, ["k", "l", "m", "n"]),
        ("choice_map_of_mixed_types_and_three_names", "choice_map", {"a": [1, "x"]}, ["k", "v", "w"]),
        ("weighted_choice_map_of_mixed_types_and_one_name", "weighted_choice_map", {"a": [[1, 1], ["x", 1]]}, ["k"]),
    ]
]

WRONG = (FIXTURE_CASES + AUDIT_CASES + LEDGER_CASES + RULE_CASES + RULING_CASES + SPARK_POOL_CASES
         + SPARK_INFERENCE_CASES + NAME_CASES + PK_CASES + FK_CASES + HAND_FORM_CASES + MAP_CASES + INT_RANGE_CASES + DATE_CASES
         + WEIGHT_CASES + FLOAT_CASES + HUGE_CASES + TYPE_CASES + LENGTH_CASES + SUGGESTION_CASES + SPARK_MIXED_CASES + DEFECT_CASES + FIX_CASES)

# every row of epoch_seconds' date bounds again for `date` and `timestamp`: the same code and path, then `decimal` and the refused modifiers
DEC = {"method": "decimal", "min": 0, "max": 1}
BODIES = {"date": {"method": "date", "start": "2020-01-01", "end": "2021-01-01"},
          "timestamp": {"method": "timestamp", "start": "2020-01-01", "end": "2021-01-01"}, "decimal": DEC}
NATIVE_CASES = [
    case(f"{c['id']}_{method}", {name: {**body, "method": method} for name, body in c["spec"].items()}, c["code"], c["column"], c["path"],
         spark=c["spark"])
    for c in WRONG
    if isinstance(c["spec"], dict) and c["spec"] and all(isinstance(b, dict) and b.get("method") == "epoch_seconds" for b in c["spec"].values())
    for method in ("date", "timestamp")
] + [
    case(f"decimal_scale_{label}", {"c": {**DEC, "scale": scale}}, code, "c", "c.scale")
    for label, scale, code in [("19", 19, "out_of_domain"), ("minus_1", -1, "out_of_domain"),
                               ("fraction", 1.5, "wrong_type"), ("bool", True, "wrong_type")]
] + [
    case("decimal_precision_20", {"c": {"method": "decimal", "min": 0, "max": 10**17, "scale": 2}}, "out_of_domain", "c", "c.max"),
    case("decimal_lattice_empty", {"c": {"method": "decimal", "min": 0.001, "max": 0.009, "scale": 2}}, "out_of_domain", "c", "c.max"),
    case("decimal_min_above_max", {"c": {"method": "decimal", "min": 10, "max": 0}}, "out_of_domain", "c", "c.max"),
] + [
    case(f"{method}_takes_no_anomaly_rate", {"c": {**body, "anomaly_rate": 0.5, "anomaly_values": [99]}}, "unknown_param", "c",
         "c.anomaly_rate")
    for method, body in BODIES.items()
] + [
    case(f"{method}_takes_no_anomaly_values", {"c": {**body, "anomaly_values": [99]}}, "unknown_param", "c", "c.anomaly_values")
    for method, body in BODIES.items()
]
WRONG += NATIVE_CASES
