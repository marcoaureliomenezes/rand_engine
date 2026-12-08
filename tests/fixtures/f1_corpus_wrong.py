"""Wrong flat specs for the engine `check(spec, engine)`.

Each case names the record the engine returns for NumPy: its `code`, `column`
and `path` (`<column>.<name>`, `[i]` for a list item, `""` for the spec itself).
`spark` is "same" (the same record on Spark), None (Spark accepts it) or the
`(code, column, path)` Spark returns instead. `bug` names the ledger bug whose
repro the case translates; `ruling` names the operator ruling it pins; `fix` is
a substring of the record's `fix`; `did_you_mean` is the record's suggestion.
"""

from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd


def case(id, spec, code, column, path, spark="same", bug=None, fix="", did_you_mean=None, ruling=None):
    return {
        "id": id, "spec": spec, "code": code, "column": column, "path": path,
        "spark": spark, "bug": bug, "ruling": ruling, "fix": fix, "did_you_mean": did_you_mean,
    }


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
    case("fx_missing_method", {"age": {"min": 0, "max": 100}}, "missing_method", "age", "age.method"),
    case("fx_unknown_method", {"age": {"method": "generate_integers", "min": 0, "max": 100}},
         "unknown_method", "age", "age.method"),
    case("fx_method_not_string", {"age": {"method": 12345, "min": 0, "max": 100}},
         "wrong_type", "age", "age.method"),
    case("fx_missing_max", {"age": {"method": "integer", "min": 0}}, "missing_param", "age", "age.max"),
    case("fx_wrong_param_type", {"age": {"method": "integer", "min": "zero", "max": "hundred"}},
         "wrong_type", "age", "age.min"),
    case("fx_method_only", {"age": {"method": "integer"}}, "missing_param", "age", "age.min"),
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
    case("au_fk_parent_text", {"o": {"method": "fk", "parent": "customers", "parent_size": 10}},
         "wrong_type", "o", "o.parent"),
    case("au_null_rate_on_fk", {"o": {"method": "fk", "parent": {"method": "pk"}, "parent_size": 10, "null_rate": 0.1}},
         "key_rule", "o", "o.null_rate", spark=no_modifier("o", "null_rate")),
    case("au_int32_overflow", {"a": {"method": "integer", "min": 0, "max": 5_000_000_000}},
         "out_of_domain", "a", "a.max", spark=None),
    case("au_iso_datetime_bound", {"u": {"method": "epoch_seconds", "start": "2024-01-01T00:00:00", "end": "2024-12-31"}},
         "out_of_domain", "u", "u.start"),
    case("au_float_weights", {"c": {"method": "weighted_choice", "weights": {"a": 0.5, "b": 0.5}}},
         "wrong_type", "c", "c.weights"),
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
         "cols_count", "c", "c.cols", spark=no_spark("c"), bug="distincts-multi-map-drops-levels-silently"),
    case("lg_empty_map_pool", {"x": {"method": "choice_map", "map": {"a": []}, "cols": ["category", "value"]}},
         "out_of_domain", "x", "x.map", spark=no_spark("x"), bug="distincts-map-empty-pool-validates"),
    case("lg_empty_levels_domain", {"x": {"method": "choice_levels", "map": {}, "cols": ["a", "b"]}},
         "out_of_domain", "x", "x.map", spark=no_spark("x"), bug="distincts-multi-map-empty-domain-validates"),
    case("lg_probability_wrong_type", {"x": {"method": "boolean", "true_rate": "abc"}},
         "wrong_type", "x", "x.true_rate", bug="probability-wrong-type-escapes-validation"),
    case("lg_decimals_unbounded", {"x": {"method": "normal", "mean": 0, "std": 1, "decimals": 400}},
         "out_of_domain", "x", "x.decimals", bug="float-decimals-unbounded-validates"),
    case("lg_fk_parent_args", {"c": {"method": "fk", "parent": {"method": "pk", "args": [5]}, "parent_size": 10}},
         "renamed", "c", "c.parent.args", bug="fk-parent-args-validates"),
    case("lg_digit_string_nonpositive", {"z": {"method": "digit_string", "length": -1}},
         "out_of_domain", "z", "z.length", bug="int-zfilled-nonpositive-length-validates-then-raises"),
    case("lg_digit_string_above_18", {"z": {"method": "digit_string", "length": 19}},
         "out_of_domain", "z", "z.length", bug="int-zfilled-length-above-18-validates-then-raises"),
    case("lg_unknown_dtype", {"a": {"method": "integer", "min": 1, "max": 5, "dtype": "int"}},
         "unknown_param", "a", "a.dtype", bug="validator-engine-schema-drift"),
    case("lg_args_key", {"x": {"method": "integer", "args": [1]}},
         "renamed", "x", "x.args", bug="method-registry-has-five-owners"),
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
         "out_of_domain", "c", "c.slot", spark=no_spark("c"), bug="validated-specs-fail-in-generation"),
    case("lg_negative_weight", {"c": {"method": "weighted_choice", "weights": {"a": -1, "b": 2}}},
         "out_of_domain", "c", "c.weights", bug="distincts-prop-negative-weight-drops-value"),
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
         "duplicate_output", "a", "a.cols", spark=no_spark("a")),
    case("rl_output_taken_by_a_column",
         {"a": {"method": "integer", "min": 0, "max": 1},
          "b": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["a", "v"]}},
         "duplicate_output", "b", "b.cols", spark=no_spark("b")),
    case("rl_map_one_name", {"a": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["k"]}},
         "cols_count", "a", "a.cols", spark=no_spark("a")),
    case("rl_two_names_on_ordinary", {"a": {"method": "integer", "min": 0, "max": 1, "cols": ["x", "y"]}},
         "cols_count", "a", "a.cols"),
    case("rl_pk_unknown_style", {"id": {"method": "pk", "style": "random"}}, "out_of_domain", "id", "id.style"),
    case("rl_pk_permuted_without_domain", {"id": {"method": "pk", "style": "permuted"}},
         "key_rule", "id", "id.domain"),
    case("rl_pk_step_zero", {"id": {"method": "pk", "step": 0}}, "key_rule", "id", "id.step"),
    case("rl_pk_format_without_field", {"id": {"method": "pk", "format": "C-"}}, "key_rule", "id", "id.format"),
    case("rl_fk_parent_not_pk",
         {"o": {"method": "fk", "parent": {"method": "integer", "min": 0, "max": 9}, "parent_size": 10}},
         "key_rule", "o", "o.parent"),
    case("rl_fk_parent_size_zero", {"o": {"method": "fk", "parent": {"method": "pk"}, "parent_size": 0}},
         "out_of_domain", "o", "o.parent_size"),
    case("rl_crc32_equal_names",
         {"plumless": {"method": "integer", "min": 0, "max": 9}, "buckeroo": {"method": "integer", "min": 0, "max": 9}},
         "key_rule", "buckeroo", "buckeroo", spark=None),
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

FK = {"method": "fk", "parent": {"method": "pk"}, "parent_size": 10}
BORN = {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0}


def born(**changes):
    return {"o": {**FK, "born_before": {**BORN, **changes}}}


# the rules the first review's mutations left alive, and the grill's rulings on anomaly values, apply and legacy kwargs
RULING_CASES = [
    case("rl_anomaly_rate_without_values", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5}},
         "missing_param", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_anomaly_values_empty", {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5, "anomaly_values": []}},
         "missing_param", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_anomaly_value_not_scalar",
         {"a": {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0.5, "anomaly_values": [[1, 2]]}},
         "out_of_domain", "a", "a.anomaly_values", spark=no_modifier("a", "anomaly_rate")),
    case("rl_apply_on_pk", {"id": {"method": "pk", "apply": [str]}}, "key_rule", "id", "id.apply", spark=no_modifier("id", "apply")),
    case("rl_non_finite_mean", {"x": {"method": "normal", "mean": float("inf"), "std": 1}}, "out_of_domain", "x", "x.mean",
         ruling="ruling-14"),
    case("rl_non_finite_std", {"x": {"method": "normal", "mean": 0, "std": float("nan")}}, "out_of_domain", "x", "x.std",
         ruling="ruling-14"),
    case("rl_anomaly_values_on_fk", {"o": {**FK, "anomaly_values": [1]}}, "key_rule", "o", "o.anomaly_values",
         spark=no_modifier("o", "anomaly_values"), ruling="ruling-13"),
    case("rl_anomaly_values_on_correlated",
         {"c": {"method": "choice_map", "map": {"x": ["p"]}, "cols": ["k", "v"], "anomaly_values": [1]}},
         "key_rule", "c", "c.anomaly_values", spark=no_spark("c"), ruling="ruling-13"),
    case("rl_null_rate_on_a_compose_part",
         {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "integer", "min": 0, "max": 9, "null_rate": 0.1}]}},
         "unknown_param", "c", "c.parts[0].null_rate", spark=no_spark("c"), ruling="ruling-13"),
    case("rl_two_names_on_pk", {"id": {"method": "pk", "cols": ["x", "y"]}}, "cols_count", "id", "id.cols", ruling="ruling-13"),
    case("rl_levels_unequal_counts",
         {"c": {"method": "choice_levels", "map": {"a": [["b"], ["c"]], "d": [["e"]]}, "cols": ["k", "l", "m"]}},
         "out_of_domain", "c", "c.map", spark=no_spark("c")),
    case("rl_born_before_missing_field", {"o": {**FK, "born_before": {k: v for k, v in BORN.items() if k != "child_rate"}}},
         "missing_param", "o", "o.born_before.child_rate"),
    case("rl_born_before_bool", born(parent_start=True), "wrong_type", "o", "o.born_before.parent_start"),
    case("rl_born_before_non_finite", born(child_start=float("inf")), "out_of_domain", "o", "o.born_before.child_start"),
    case("rl_born_before_rate_zero", born(parent_rate=0), "out_of_domain", "o", "o.born_before.parent_rate"),
    case("rl_born_before_extra_name", born(extra=1), "unknown_param", "o", "o.born_before.extra"),
    case("rl_born_before_not_a_mapping", {"o": {**FK, "born_before": [1]}}, "wrong_type", "o", "o.born_before"),
    case("rl_legacy_kwargs_with_old_method_name", {"a": {"method": "integers", "kwargs": {"min": 0, "max": 9}}},
         "legacy_kwargs", "a", "a.kwargs", fix="{'method': 'integer', 'min': 0, 'max': 9}"),
    case("rl_old_method_name_beside_kwargs", {"a": {"method": "integers", "kwargs": {"min": 0, "max": 9}}},
         "renamed", "a", "a.method", fix="integer"),
    case("rl_legacy_kwargs_with_old_param_name", {"b": {"method": "boolean", "kwargs": {"true_prob": 0.3}}},
         "legacy_kwargs", "b", "b.kwargs", fix="{'method': 'boolean', 'true_rate': 0.3}"),
    case("rl_born_before_method_key", born(method="fk"), "unknown_param", "o", "o.born_before.method", ruling="ruling-13"),
    case("rl_legacy_kwargs_on_a_0_8_fk", {"o": {"method": "fk", "kwargs": {
             "parent": {"method": "pk", "kwargs": {"start": 1, "format": "P{}"}}, "parent_size": 100, "skew": 0.5}}},
         "legacy_kwargs", "o", "o.kwargs"),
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

WRONG = (FIXTURE_CASES + AUDIT_CASES + LEDGER_CASES + RULE_CASES + RULING_CASES + SPARK_POOL_CASES
         + SPARK_INFERENCE_CASES + NAME_CASES)
