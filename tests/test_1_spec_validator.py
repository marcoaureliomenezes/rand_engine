"""The engine `check(spec, engine)` over the conformance corpus."""

import ast
import json
import os
import random
import subprocess
import sys
import zlib
from unittest.mock import ANY
from datetime import date, datetime
from decimal import Decimal
import uuid
from fractions import Fraction
from pathlib import Path

import jsonschema
import numpy as np
import pandas as pd
import pytest

from rand_engine import DataGenerator, SparkGenerator
from rand_engine.validators.catalog import COLUMN_PARAMS, METHOD_CATALOG
from rand_engine.validators.dataset import check_dataset
from rand_engine.validators.exceptions import SpecValidationError
from rand_engine.validators.spec_validator import CHECKS, CODES, check
from tests.fixtures.f1_corpus_right import MAP_POOLS_OF_SEQUENCES, RIGHT
from tests.fixtures.f1_corpus_wrong import AUDIT_CASES, FIXTURE_CASES, LEDGER_CASES, NATIVE_CASES, RULE_CASES, WRONG

LEDGER_BUGS = {
    "validator-accepts-aware-date-bounds", "validator-warnings-raised-as-errors",
    "date-format-required-but-docs-omit-it", "distincts-multi-map-drops-levels-silently",
    "distincts-map-empty-pool-validates", "distincts-multi-map-empty-domain-validates",
    "probability-wrong-type-escapes-validation", "float-decimals-unbounded-validates",
    "spark-integers-width-2pow53-validates-then-raises",
    "int-zfilled-nonpositive-length-validates-then-raises", "int-zfilled-length-above-18-validates-then-raises",
    "validator-engine-schema-drift", "method-registry-has-five-owners", "validated-specs-fail-in-generation",
    "distincts-prop-negative-weight-drops-value", "anomaly-values-dtype-validates-then-raises",
    "validator-non-string-kwarg-raises-typeerror", "cols-rule-refuses-non-string-names",
    "spark-mixed-type-pool-refused", "spark-pool-types-fail-or-corrupt",
    "date-format-directive-rule-misses-repeat-and-empty",
}

CODE_SET = {
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param",
    "renamed", "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required",
    "cols_count", "duplicate_output", "key_rule", "apply_invalid", "cannot_generate", "stream_collision",
}

# raised by from_schema and the generation net, never by the engine
NOT_FROM_ENGINE = {"unknown_key", "cannot_generate"}


def triples(records):
    return {(r["code"], r["column"], r["path"]) for r in records}


def identities(records):
    """(column, path, code) with the column's type: the keys `1` and `"1"` are two columns."""
    return {(type(r["column"]), r["column"], r["path"], r["code"]) for r in records}


def spark_verdict(case):
    return (case["code"], case["column"], case["path"]) if case["spark"] == "same" else case["spark"]


def pyspark_or_skip():
    pytest.importorskip("pyspark")


def test_codes_are_the_eighteen_members():
    assert len(CODES) == 18
    assert set(CODES) == CODE_SET


def test_corpus_holds_the_probe_specs_and_the_ledger_repros():
    assert len(FIXTURE_CASES) == 14
    assert len(AUDIT_CASES) == 19
    assert len(NATIVE_CASES) == 29
    ledger = {c["bug"] for c in WRONG if c["bug"]} | {c["bug"] for c in RIGHT if c["bug"]}
    assert ledger == LEDGER_BUGS
    assert all(c["bug"] for c in LEDGER_CASES)


def test_the_operator_rulings_sit_in_their_own_field_not_in_bug():
    assert {c["ruling"] for c in WRONG if c["ruling"]} == {"ruling-13", "ruling-14", "ruling-15"}
    assert not any(str(c["bug"]).startswith("ruling") for c in WRONG)


# the specs that carry more than one defect: how many records each gives, one per defect; every other row gives exactly one
RECORD_COUNTS = {
    "fx_wrong_param_type": 2, "fx_method_only": 2, "au_two_columns_first": 2, "au_two_columns_second": 2, "au_low_high": 4,
    "au_values_for_weights": 2, "au_old_distincts_param": 2, "lg_aware_date_bounds": 2, "lg_empty_levels_domain": 2, "lg_args_key": 3,
    "rl_legacy_kwargs_with_old_method_name": 2, "rl_old_method_name_beside_kwargs": 2, "rl_legacy_kwargs_on_a_0_8_compose": 2,
    "pk_sequence_takes_no_domain": 2, "cols_of_one_int_twice": 2, "two_keys_one_text_both_wrong": 2, "compose_long_slot_beside_a_bad_part": 2,
    "compose_bad_part_beside_a_long_slot": 2, "choice_map_takes_no_anomaly_rate": 2, "weighted_choice_map_takes_no_anomaly_rate": 2,
    "choice_levels_takes_no_anomaly_rate": 2, "compose_takes_no_anomaly_rate": 2, "pk_takes_no_anomaly_rate": 2,
    "fk_takes_no_anomaly_rate": 2, "rl_legacy_kwargs_on_a_0_8_fk": 2, "rl_legacy_kwargs_on_a_0_8_fk_needs_a_dataset": 2, "fk_hand_form_parent_renamed": 4,
    "fk_hand_form_references_missing": 4, "fk_hand_form_parent_size_unknown": 4, "fk_hand_form_needs_a_dataset": 4, "float_min_above_max": 1, "integer_min_text": 2, "float_min_text": 3, "float_max_text": 3,
    "float_decimals_text": 3, "normal_mean_text": 3, "normal_std_text": 3, "normal_decimals_text": 3, "exponential_scale_text": 2,
    "exponential_decimals_text": 2, "lognormal_mean_text": 3, "lognormal_std_text": 3, "lognormal_decimals_text": 3,
    "anomaly_rate_above_one": 2, "dm_param_beside_a_non_string_name": 2, "three_defects_wrong_type": 3,
    "three_defects_missing_param": 3, "three_defects_renamed": 3,
    "lg_aware_date_bounds_date": 2, "lg_aware_date_bounds_timestamp": 2, "date_takes_no_anomaly_rate": 2,
    "timestamp_takes_no_anomaly_rate": 2, "decimal_takes_no_anomaly_rate": 2,
}


@pytest.mark.parametrize("case", WRONG, ids=[c["id"] for c in WRONG])
def test_wrong_spec_gives_its_record_on_numpy(case):
    records = check(case["spec"], "numpy", case["parents"])
    assert (case["code"], case["column"], case["path"]) in triples(records)
    assert len(records) == RECORD_COUNTS.get(case["id"], 1)
    assert len(identities(records)) == len(records)
    assert all(record["fix"] for record in records)
    for record in records:
        if (record["code"], record["column"], record["path"]) == (case["code"], case["column"], case["path"]):
            assert case["fix"] in record["fix"]
            if case["did_you_mean"]:
                assert record["did_you_mean"] == case["did_you_mean"]


@pytest.mark.parametrize("case", WRONG, ids=[c["id"] for c in WRONG])
def test_wrong_spec_on_spark_agrees_except_the_named_overlay(case):
    pyspark_or_skip()
    verdict = spark_verdict(case)
    records = check(case["spec"], "spark", case["parents"])
    assert len(identities(records)) == len(records)
    if verdict is None:
        assert records == []
    else:
        assert verdict in triples(records)


@pytest.mark.parametrize("engine", ["numpy", "spark"])
def test_int32_overflow_names_int_type_and_int64_clears_it(engine):
    if engine == "spark":
        pyspark_or_skip()
    node = {"method": "integer", "min": 0, "max": 5_000_000_000}
    records = check({"a": node}, engine)
    assert [(r["path"], "int_type" in r["fix"]) for r in records] == [("a.max", True)]
    assert check({"a": {**node, "int_type": "int64"}}, engine) == []


TWO_KEYS = {1: {"method": "integer", "min": 0, "max": "x"}, "1": {"method": "integer", "min": 0, "max": "y"}}


def test_two_columns_with_the_same_key_text_each_keep_their_record_on_numpy():
    records = check(TWO_KEYS, "numpy")
    assert [(r["column"], r["path"]) for r in records] == [(1, "1.max"), ("1", "1.max")]
    assert {r["code"] for r in records} == {"wrong_type"}


def test_two_columns_with_the_same_key_text_each_keep_their_record_on_spark():
    pyspark_or_skip()
    records = check(TWO_KEYS, "spark")
    assert len(records) == 3
    assert triples(records) == {("wrong_type", 1, "1.max"), ("wrong_type", "1", "1.max"), ("duplicate_output", "1", "1")}


@pytest.mark.parametrize("case", RIGHT, ids=[c["id"] for c in RIGHT])
def test_valid_spec_is_accepted_on_numpy(case):
    assert check(case["spec"], "numpy", case["parents"]) == []


@pytest.mark.parametrize("case", RIGHT, ids=[c["id"] for c in RIGHT])
def test_valid_spec_on_spark_agrees_except_the_named_overlay(case):
    pyspark_or_skip()
    records = check(case["spec"], "spark", case["parents"])
    if case["spark"] is None:
        assert records == []
    else:
        assert case["spark"] in triples(records)


def test_every_code_the_corpus_raises_belongs_to_codes():
    raised = {r["code"] for c in WRONG for r in check(c["spec"], "numpy", c["parents"])}
    assert raised <= CODE_SET
    assert raised == CODE_SET - NOT_FROM_ENGINE


def test_the_two_crc32_equal_names_of_the_corpus_collide():
    assert zlib.crc32(b"plumless") == zlib.crc32(b"buckeroo")
    spec = {"plumless": {"method": "integer", "min": 0, "max": 9}, "buckeroo": {"method": "integer", "min": 0, "max": 9}}
    assert ("stream_collision", "buckeroo", "buckeroo") in triples(check(spec, "numpy"))


def test_check_leaves_the_spec_unchanged():
    spec = {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "digit_string", "length": 2}]}, "a": {"method": "integers", "min": 0}}
    before = repr(spec)
    check(spec, "numpy")
    assert repr(spec) == before


def test_the_dtype_fit_of_an_anomaly_value_is_left_to_the_generators_net():
    fits = {c["id"]: c["net"] for c in RIGHT if c["net"]}
    assert fits == {"anomaly_values_dtype": "cannot_generate"}
    assert check(next(c["spec"] for c in RIGHT if c["id"] in fits), "numpy") == []


def test_every_check_a_catalog_entry_names_has_a_decider_in_the_engine():
    spark = [m.spark.get("checks", {}) for m in METHOD_CATALOG.values()]
    named = {c for m in METHOD_CATALOG.values() for c in m.checks} | {c for s in spark for c in (*s, *s.values()) if c}
    assert named <= set(CHECKS)


@pytest.mark.parametrize("engine", ["Spark", "NumPy", "", None, "pandas"])
def test_an_engine_outside_numpy_and_spark_raises(engine):
    with pytest.raises(ValueError):
        check({"a": {"method": "integer", "min": 0, "max": 1}}, engine)



# a literal copy of the SPEC's rename table: old method name -> new
OLD_METHODS = {
    "integers": "integer", "int_zfilled": "digit_string", "floats": "float", "floats_normal": "normal",
    "booleans": "boolean", "distincts": "choice", "distincts_prop": "weighted_choice", "unix_timestamps": "epoch_seconds",
    "dates": "date_text", "distincts_map": "choice_map", "distincts_map_prop": "weighted_choice_map",
    "distincts_multi_map": "choice_levels", "complex_distincts": "compose",
}
# old parameter or column key -> (its new name, a column spelled with the old name)
OLD_PARAMS = [
    ("distincts", "values", {"method": "choice", "distincts": ["a", "b"]}),
    ("distincts", "weights", {"method": "weighted_choice", "distincts": {"a": 1}}),
    ("distincts", "map", {"method": "choice_map", "distincts": {"x": ["p"]}, "cols": ["k", "v"]}),
    ("distincts", "map", {"method": "weighted_choice_map", "distincts": {"x": [["p", 1]]}, "cols": ["k", "v"]}),
    ("distincts", "map", {"method": "choice_levels", "distincts": {"x": [["p"]]}, "cols": ["k", "l"]}),
    ("true_prob", "true_rate", {"method": "boolean", "true_prob": 0.7}),
    ("lam", "mean", {"method": "poisson", "lam": 3}),
    ("a", "exponent", {"method": "zipf", "a": 1.5}),
    ("replacement", "slot", {"method": "compose", "pattern": "x", "replacement": "x", "parts": [{"method": "digit_string", "length": 2}]}),
    ("templates", "parts", {"method": "compose", "pattern": "x", "slot": "x", "templates": [{"method": "digit_string", "length": 2}]}),
    ("transformers", "apply", {"method": "choice", "values": ["a"], "transformers": [str.upper]}),
]
# every old name of the table as (spec, the record's path, the new spelling)
RENAMES = (
    [({"c": {"method": old}}, "c.method", new) for old, new in OLD_METHODS.items()]
    + [({"c": col}, f"c.{old}", new) for old, new, col in OLD_PARAMS]
)
RENAME_IDS = [f"{path}->{new}" for _, path, new in RENAMES]


def renamed_in(records, path, new):
    return [r for r in records if (r["code"], r["column"], r["path"]) == ("renamed", "c", path) and r["fix"].split()[-1] == new]


@pytest.mark.parametrize("spec, path, new", RENAMES, ids=RENAME_IDS)
@pytest.mark.parametrize("engine", ["numpy", "spark"])
def test_every_old_name_of_the_rename_table_is_refused_with_its_new_spelling(spec, path, new, engine):
    if engine == "spark":
        pyspark_or_skip()
        if "spark" not in getattr(METHOD_CATALOG.get(spec["c"]["method"]), "engines", ("spark",)):
            pytest.skip("a NumPy-only method is refused on Spark before its names are read")
    assert len(renamed_in(check(spec, engine), path, new)) == 1


@pytest.mark.parametrize("spec, path, new", RENAMES, ids=RENAME_IDS)
def test_data_generator_refuses_every_old_name_of_the_rename_table(spec, path, new):
    with pytest.raises(SpecValidationError) as error:
        DataGenerator(spec)
    assert len(renamed_in(error.value.errors, path, new)) == 1


def test_kwargs_is_answered_by_legacy_kwargs():
    records = check({"c": {"method": "integer", "kwargs": {"min": 0, "max": 9}}}, "numpy")
    assert ("legacy_kwargs", "c", "c.kwargs") in triples(records)


@pytest.mark.parametrize("case_id, flat, codes", [
    ("rl_legacy_kwargs_on_a_0_8_fk",
     {"method": "fk", "references": ANY, "skew": 0.5},
     {"legacy_kwargs", "renamed", "key_rule"}),
    ("rl_legacy_kwargs_on_a_0_8_compose",
     {"method": "compose", "pattern": "x-x", "slot": "x", "apply": [], "parts": [
         {"method": "integer", "min": 0, "max": 9}, {"method": "boolean", "true_rate": 0.3}]},
     {"legacy_kwargs", "renamed"}),
])
def test_legacy_kwargs_fix_of_a_nested_column_is_the_whole_column_flat_and_renamed(case_id, flat, codes):
    case = next(c for c in WRONG if c["id"] == case_id)
    records = check(case["spec"], "numpy")
    (legacy,) = [r for r in records if r["code"] == "legacy_kwargs"]
    assert ast.literal_eval(legacy["fix"][legacy["fix"].index("{"):]) == flat
    assert {r["code"] for r in records} <= codes


FK_PARENTS = {"customers.id": ({"method": "pk"}, 10)}
FK_COLUMN = {"method": "fk", "references": "customers.id"}


@pytest.mark.parametrize("key, value", [("null_rate", 0.1), ("anomaly_rate", 0.1), ("anomaly_values", [1]), ("apply", [str])])
def test_spark_fix_for_a_key_a_pk_refuses_on_both_engines_names_the_key_and_not_data_generator(key, value):
    (record,) = check({"id": {"method": "pk", key: value}}, "spark")
    assert (record["code"], record["path"]) == ("unknown_param", f"id.{key}")
    assert key in record["fix"] and "DataGenerator" not in record["fix"]
    assert check({"id": {"method": "pk"}}, "spark") == []


@pytest.mark.parametrize("key, value", [("anomaly_rate", 0.1), ("anomaly_values", [1])])
def test_spark_fix_for_an_anomaly_key_on_an_fk_names_the_key_and_not_data_generator(key, value):
    (record,) = check({"o": {**FK_COLUMN, key: value}}, "spark", FK_PARENTS)
    assert (record["code"], record["path"]) == ("unknown_param", f"o.{key}")
    assert key in record["fix"] and "DataGenerator" not in record["fix"]
    assert check({"o": FK_COLUMN}, "spark", FK_PARENTS) == []


def test_spark_fix_for_apply_on_an_fk_names_data_generator_and_the_dataset_builds_there():
    doc = {"tables": {"customers": {"rows": 10, "columns": {"id": {"method": "pk"}}},
                      "orders": {"rows": 5, "columns": {"o": {**FK_COLUMN, "apply": [str]}}}}}
    (record,) = check_dataset(doc, "spark")
    assert (record["code"], record["path"]) == ("unknown_param", "tables.orders.columns.o.apply")
    assert "DataGenerator" in record["fix"]
    assert len(DataGenerator.from_dataset(doc, "orders", seed=1).get_df()) == 5


def test_legacy_kwargs_fix_of_the_0_8_fk_names_references_as_text_and_the_described_dataset_is_clean():
    case = next(c for c in WRONG if c["id"] == "rl_legacy_kwargs_on_a_0_8_fk")
    (legacy,) = [r for r in check(case["spec"], "numpy") if r["code"] == "legacy_kwargs"]
    column = ast.literal_eval(legacy["fix"][legacy["fix"].index("{"):])
    assert set(column) == {"method", "references", "skew"} and isinstance(column["references"], str)
    doc = {"tables": {"parents": {"rows": 100, "columns": {"id": {"method": "pk", "start": 1, "format": "P{}"}}},
                      "o": {"rows": 5, "columns": {"o": {"method": "fk", "references": "parents.id", "skew": 0.5}}}}}
    assert check_dataset(doc, "numpy") == [] and check_dataset(doc, "spark") == []


def test_apply_is_accepted_on_an_fk_column_and_refused_on_a_pk_column():
    assert "apply_on_fk" in {c["id"] for c in RIGHT}
    assert ("unknown_param", "id", "id.apply") in {(c["code"], c["column"], c["path"]) for c in WRONG if c["id"] == "rl_apply_on_pk"}


def test_a_nullable_fk_is_accepted_on_numpy_and_refused_on_spark_while_the_anomaly_keys_stay_refused_on_both():
    (case,) = [c for c in RIGHT if c["id"] == "au_null_rate_on_fk"]
    assert case["spark"] == ("unknown_param", "o", "o.null_rate")
    assert check(case["spec"], "numpy", case["parents"]) == []
    assert case["id"] not in {c["id"] for c in WRONG}
    twins = {c["id"]: c for c in WRONG if c["id"] in ("rl_anomaly_values_on_fk", "fk_takes_no_anomaly_rate")}
    assert set(twins) == {"rl_anomaly_values_on_fk", "fk_takes_no_anomaly_rate"}
    for twin in twins.values():
        assert twin["code"] == "unknown_param" and twin["spark"] == "same"


REFUSED = {
    "date": ("anomaly_rate", "anomaly_values"), "timestamp": ("anomaly_rate", "anomaly_values"), "decimal": ("anomaly_rate", "anomaly_values"),
    "choice_map": ("null_rate", "anomaly_rate", "anomaly_values"), "weighted_choice_map": ("null_rate", "anomaly_rate", "anomaly_values"),
    "choice_levels": ("null_rate", "anomaly_rate", "anomaly_values"), "compose": ("null_rate", "anomaly_rate", "anomaly_values"),
    "pk": ("null_rate", "anomaly_rate", "anomaly_values", "apply"), "fk": ("anomaly_rate", "anomaly_values"),
}


@pytest.mark.parametrize("method, key", [(m, k) for m, keys in REFUSED.items() for k in keys])
def test_the_refusal_rule_names_no_method(method, key):
    base = next(c for c in RIGHT if len(c["spec"]) == 1 and next(iter(c["spec"].values()))["method"] == method)
    node = next(iter(base["spec"].values()))
    spec = {"c": {**node, key: [str] if key == "apply" else [1] if key == "anomaly_values" else 0.1}}
    for engine in METHOD_CATALOG[method].engines:
        if engine == "spark":
            pyspark_or_skip()
        assert ("unknown_param", "c", f"c.{key}") in triples(check(spec, engine, base["parents"]))


def test_the_refused_pairs_table_is_the_catalogs():
    assert REFUSED == {m: x.refuses for m, x in METHOD_CATALOG.items() if x.refuses}


@pytest.mark.parametrize("weights", [{"a": "2", "b": 1}, {"a": None, "b": 1}, {"a": [1], "b": 1}])
def test_a_wrong_type_weight_gets_one_message_that_names_no_type_the_value_lacks(weights):
    (record,) = check({"c": {"method": "weighted_choice", "weights": weights}}, "numpy")
    assert record["code"] == "wrong_type" and "bool" not in record["message"]


@pytest.mark.parametrize("engine", ["numpy", "spark"])
def test_a_reversed_range_gets_one_message_for_integer_float_and_decimal(engine):
    if engine == "spark":
        pyspark_or_skip()
    messages = {m: check({"c": {"method": m, "min": 10, "max": 0}}, engine)[0]["message"] for m in ("integer", "float", "decimal")}
    assert messages == dict.fromkeys(("integer", "float", "decimal"), "must satisfy min <= max")


def test_a_bool_weight_is_named_a_bool():
    (record,) = check({"c": {"method": "weighted_choice", "weights": {"a": True, "b": 1}}}, "numpy")
    assert "bool" in record["message"]


def test_a_malformed_pair_does_not_hide_the_sum_over_the_other_pools():
    spec = {"x": {"method": "weighted_choice_map", "map": {"a": [["p", 1e308]], "b": [["q", 1e308]], "c": [["bad"]]}, "cols": ["k", "v"]}}
    assert [(r["path"], r["code"], r["message"]) for r in check(spec, "numpy")] == [
        ("x.map", "wrong_type", "every pool item must be a [value, weight] pair"),
        ("x.map", "out_of_domain", "weights must sum to a finite float"),
    ]

def test_a_malformed_pair_beside_zero_weight_pairs_gets_only_its_own_record():
    spec = {"x": {"method": "weighted_choice_map", "map": {"a": [["p", 0], ["bad"]]}, "cols": ["k", "v"]}}
    assert [(r["path"], r["code"], r["message"]) for r in check(spec, "numpy")] == [
        ("x.map", "wrong_type", "every pool item must be a [value, weight] pair"),
    ]


GENERATES = [c for c in RIGHT if c["net"] != "cannot_generate" and not c["parents"]]
SPARK_GENERATES = [c for c in RIGHT if c["spark"] is None and not c["parents"]]
REFERENCING = [c for c in RIGHT if c["parents"]]
REFERENCING_SPARK = [c for c in REFERENCING if c["spark"] is None]


def dataset_of(case):
    """The dataset a referencing row lives in: its parent tables from `parents`, and table `orders` holding the spec."""
    tables = {"orders": {"rows": 5, "columns": case["spec"]}}
    for reference, (node, rows) in case["parents"].items():
        table, column = reference.split(".")
        tables[table] = {"rows": rows, "columns": {column: node}}
    return {"tables": tables}


def declared_names(spec):
    """The output names a spec declares, in order: a column's `cols`, else its key."""
    return [name for key, column in spec.items() for name in (column["cols"] if "cols" in column else [key])]


@pytest.mark.parametrize("case", GENERATES, ids=[c["id"] for c in GENERATES])
def test_valid_spec_generates_on_data_generator(case):
    df = DataGenerator(case["spec"], seed=1).size(5).get_df()
    assert len(df) == 5
    assert list(df.columns) == list(pd.DataFrame({name: [] for name in declared_names(case["spec"])}).columns)


@pytest.mark.parametrize("case", SPARK_GENERATES, ids=[c["id"] for c in SPARK_GENERATES])
def test_valid_spark_enabled_spec_generates_on_spark_generator(case, spark_session, spark_functions):
    df = SparkGenerator(spark_session, spark_functions, case["spec"], seed=1).size(5).get_df()
    assert df.count() == 5
    assert df.columns == [str(key) for key in case["spec"]]


@pytest.mark.parametrize("case", REFERENCING, ids=[c["id"] for c in REFERENCING])
def test_valid_referencing_spec_generates_through_from_dataset(case):
    df = DataGenerator.from_dataset(dataset_of(case), "orders", seed=1).get_df()
    assert len(df) == 5
    assert list(df.columns) == list(case["spec"])


@pytest.mark.parametrize("case", REFERENCING_SPARK, ids=[c["id"] for c in REFERENCING_SPARK])
def test_valid_spark_enabled_referencing_spec_generates_through_spark_from_dataset(case, spark_session, spark_functions):
    df = SparkGenerator.from_dataset(spark_session, spark_functions, dataset_of(case), "orders", seed=1).get_df()
    assert df.count() == 5
    assert df.columns == [str(key) for key in case["spec"]]


def test_a_spec_the_engine_accepts_but_cannot_generate_is_refused_at_construction():
    (case,) = [c for c in RIGHT if c["net"] == "cannot_generate"]
    assert check(case["spec"], "numpy") == []
    with pytest.raises(SpecValidationError) as error:
        DataGenerator(case["spec"])
    (record,) = error.value.errors
    assert (record["code"], record["column"]) == ("cannot_generate", "a")
    with pytest.raises(SpecValidationError) as engine:
        DataGenerator({1: {"method": "zzz"}})
    assert [r["column"] for r in engine.value.errors] == [1]
    with pytest.raises(SpecValidationError) as net:
        DataGenerator({1: case["spec"]["a"]})
    assert [(r["code"], r["column"]) for r in net.value.errors] == [("cannot_generate", 1)]


# the behaviours the two 0.8 validator test files pinned beyond a verdict on one spec

INT = {"method": "integer", "min": 0, "max": 9}
TEXT_POOLS = [["x", "y"], ["x", None], [1, "x"], [True, "x"], [Decimal("1.5"), "x"], ["x", 2**70], [np.str_("y"), "x"],
              [np.str_("y"), None], [np.str_("y")]]


def codes(error):
    return [(r["code"], r["column"]) for r in error.value.errors]


def test_a_tuple_pool_is_refused_by_the_engine_on_spark_and_on_numpy():
    pyspark_or_skip()
    spec = {"c": {"method": "choice", "values": [(1, 2)]}}
    assert ("out_of_domain", "c", "c.values") in triples(check(spec, "spark"))
    assert ("out_of_domain", "c", "c.values") in triples(check(spec, "numpy"))
    with pytest.raises(SpecValidationError) as error:
        DataGenerator(spec)
    assert codes(error) == [("out_of_domain", "c")]


@pytest.mark.parametrize("pool", TEXT_POOLS)
def test_spark_keeps_text_pools_when_pandas_infers_its_string_dtype(pool):
    pyspark_or_skip()
    with pd.option_context("future.infer_string", True):
        assert check({"c": {"method": "choice", "values": pool}}, "spark") == []


@pytest.mark.parametrize("pool", [[date(2020, 1, 1), "x"], [b"a", "x"], ["x", Fraction(1, 2)]])
def test_spark_refuses_pools_beside_text_when_pandas_infers_its_string_dtype(pool):
    pyspark_or_skip()
    with pd.option_context("future.infer_string", True):
        assert ("out_of_domain", "c", "c.values") in triples(check({"c": {"method": "choice", "values": pool}}, "spark"))


@pytest.mark.parametrize("value", [None, True, 7, 1.5, "outlier", b"outlier", date(2026, 10, 8), datetime(2026, 10, 8, 12, 30), Decimal("1.25")])
def test_anomaly_values_of_the_declared_scalar_family_are_accepted_by_the_engine(value):
    assert check({"c": {**INT, "anomaly_rate": 1, "anomaly_values": [value]}}, "numpy") == []


@pytest.mark.parametrize("engine", ["numpy", "spark"])
@pytest.mark.parametrize("spec, path", [
    ({"c": {"method": "zzzqqq"}}, "c.method"),
    ({"c": {"method": "integer", "min": 0, "max": 9, "qqqqzz": 1}}, "c.qqqqzz"),
    ({"c": {**INT, "qqqqzz": 1}}, "c.qqqqzz"),
    ({"c": {**INT, 1: 2}}, "c.1"),
])
def test_an_unknown_name_without_a_close_match_carries_no_suggestion(spec, path, engine):
    if engine == "spark":
        pyspark_or_skip()
    (record,) = [r for r in check(spec, engine) if r["path"] == path]
    assert record["did_you_mean"] is None


@pytest.mark.parametrize("cols", [[[1], "b"], [(1, [2]), "b"]])
def test_an_unhashable_cols_name_is_refused_at_construction_naming_the_column(cols):
    with pytest.raises(SpecValidationError) as error:
        DataGenerator({"c": {"method": "choice_map", "map": {"x": ["y"]}, "cols": cols}})
    assert {r["column"] for r in error.value.errors} == {"c"}


def test_a_callable_spec_is_called_once_and_its_defects_are_collected_without_generation():
    calls = []

    def invalid_spec():
        calls.append(1)
        return {
            "bad_probability": {"method": "boolean", "true_rate": "often", "apply": [lambda v: pytest.fail("generation reached")]},
            "bad_pool": {"method": "choice_map", "cols": ["category", "value"], "map": {"only": []}},
        }

    with pytest.raises(SpecValidationError) as error:
        DataGenerator(invalid_spec)
    assert len(calls) == 1
    assert codes(error) == [("wrong_type", "bad_probability"), ("out_of_domain", "bad_pool")]


def test_a_method_failure_in_the_one_row_net_is_cannot_generate_naming_the_column():
    born = {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1}
    doc = {"tables": {
        "parents": {"rows": 10, "columns": {"id": {"method": "pk", "start": 1}}},
        "children": {"rows": 1, "columns": {"parent_id": {"method": "fk", "references": "parents.id", "born_before": born}}},
    }}
    assert check_dataset(doc, "numpy") == []
    with pytest.raises(SpecValidationError) as error:
        DataGenerator.from_dataset(doc, "children")
    assert codes(error) == [("cannot_generate", "parent_id")]


def test_construction_runs_no_apply_function_and_no_global_transformer():
    calls = []
    spec = {"a": {**INT, "apply": [lambda v: calls.append(v) or v]}}
    DataGenerator(spec).transformers([lambda df: calls.append(len(df)) or df])
    assert calls == []


def test_construction_draws_nothing_from_the_seed():
    pk = {"method": "pk", "style": "sequence", "start": 1, "step": 1}
    doc = {"tables": {
        "parents": {"rows": 4, "columns": {"id": pk}},
        "t": {"rows": 5, "columns": {"id": pk, "p": {"method": "fk", "references": "parents.id"}, "x": {"method": "integer", "min": 0, "max": 1000}}},
    }}
    assert DataGenerator.from_dataset(doc, "t", seed=7).get_df().to_dict("list") == {
        "id": [1, 2, 3, 4, 5], "p": [2, 2, 3, 1, 4], "x": [285, 852, 492, 428, 913]}


@pytest.mark.parametrize("column, expected", [
    ({**INT, "apply": [lambda v: f"n{v}"], "anomaly_values": ["x"]}, ["n8", "x", "x", "n9", "n0", "n9", "n4", "x", "n4", "x"]),
    ({"method": "choice", "values": ["ab", "cde"], "apply": [len], "anomaly_values": [-1]}, [3, -1, -1, 3, 2, 3, 2, -1, 2, -1]),
])
def test_anomaly_values_that_fit_only_after_apply_construct_and_generate(column, expected):
    spec = {"a": {**column, "anomaly_rate": 0.5}}
    assert DataGenerator(spec, seed=1).size(10).get_df()["a"].tolist() == expected


def test_anomaly_values_that_fit_only_after_a_global_transformer_are_refused_at_construction():
    spec = {"a": {**INT, "anomaly_rate": 0.5, "anomaly_values": ["x"]}}
    with pytest.raises(SpecValidationError) as error:
        DataGenerator(spec).transformers([lambda df: pytest.fail("global transformer reached")])
    assert codes(error) == [("cannot_generate", "a")]


@pytest.mark.parametrize("kwargs, expected, dtype", [
    ({"min": 7, "max": 7, "int_type": "int8"}, [7, 7, 7, 7, 7, 7], "int8"),
    ({"min": -2, "max": 2, "int_type": "int8"}, [-2, -1, 0, -2, -2, 1], "int8"),
    ({"min": 0, "max": 255, "int_type": "uint8"}, [18, 61, 112, 42, 6, 173], "uint8"),
])
def test_integer_range_of_equal_and_ordered_bounds_generates_its_dtype(kwargs, expected, dtype):
    values = DataGenerator({"value": {"method": "integer", **kwargs}}, seed=11).size(6).get_df()["value"]
    assert values.tolist() == expected
    assert str(values.dtype) == dtype


def right(case_id):
    return next(c["spec"] for c in RIGHT if c["id"] == case_id)


@pytest.mark.parametrize("case_id, columns", [
    ("cols_with_a_number", [1]), ("choice_map_int_cols", [1, 2]), ("choice_map_text_and_int_cols", ["a", 2]),
])
def test_non_string_cols_names_are_the_frame_columns_as_they_are(case_id, columns):
    assert list(DataGenerator(right(case_id), seed=1).size(2).get_df().columns) == columns


@pytest.mark.parametrize("case_id, expected", [
    ("choice_map_int_and_its_text", {1: ["x", "x"], "1": ["y", "y"]}),
    ("choice_map_none_and_its_text", {None: ["x", "x"], "None": ["y", "y"]}),
    ("int_key_beside_a_map_of_its_text", {1: [1, 3], "1": ["x", "x"], "b": ["y", "y"]}),
    ("int_key_beside_the_text_key", {1: [1, 3], "1": [8, 4]}),
])
def test_output_names_equal_as_text_but_distinct_as_keys_stay_two_columns_with_their_values(case_id, expected):
    frame = DataGenerator(right(case_id), seed=1).size(2).get_df()
    assert frame.to_dict("list") == pd.DataFrame(expected).to_dict("list")


@pytest.mark.parametrize("case_id, expected", [("compose_date_text_part", {"<2024-01-01>"}), ("compose_weighted_choice_part", {"<a>"})])
def test_a_compose_part_fills_the_slot_with_its_own_values(case_id, expected):
    assert set(DataGenerator(right(case_id), seed=1).size(20).get_df()["c"]) == expected


def test_poisson_at_the_mean_ceiling_draws_positive_counts():
    assert DataGenerator(right("poisson_mean_ceiling"), seed=1).size(10).get_df()["v"].min() > 0


def test_two_extra_born_before_names_of_different_types_are_two_records():
    born = {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0, 7: 1, "extra": 1}
    records = check({"o": {"method": "fk", "references": "customers.id", "born_before": born}}, "numpy", {"customers.id": ({"method": "pk"}, 10)})
    assert [(r["code"], r["path"]) for r in records] == [("unknown_param", "o.born_before.7"), ("unknown_param", "o.born_before.extra")]


def test_a_bad_slot_and_a_bad_part_are_reported_together_in_that_order():
    spec = {"c": {"method": "compose", "pattern": "ab-ab", "slot": "ab", "parts": [INT, {"method": "integer", "max": 9}]}}
    assert [(r["code"], r["path"]) for r in check(spec, "numpy")] == [("out_of_domain", "c.slot"), ("missing_param", "c.parts[1].min")]


def test_defects_in_three_columns_give_a_record_for_each_column():
    spec = {"a": {"method": "integer", "min": 0}, "b": {"method": "zzz"}, "c": {"min": 0, "max": 9}}
    assert [(r["code"], r["column"]) for r in check(spec, "numpy")] == [("missing_param", "a"), ("unknown_method", "b"), ("missing_method", "c")]


@pytest.mark.parametrize("length", [19, 16])
def test_spark_digit_string_length_past_15_gives_one_record_with_the_spark_limit(length):
    pyspark_or_skip()
    records = check({"z": {"method": "digit_string", "length": length}}, "spark")
    assert [(r["code"], r["path"], r["message"]) for r in records] == [("out_of_domain", "z.length", "must be at most 15 on Spark")]


def test_digit_string_length_15_is_valid_on_spark_and_16_on_numpy():
    pyspark_or_skip()
    assert check({"z": {"method": "digit_string", "length": 15}}, "spark") == []
    assert check({"z": {"method": "digit_string", "length": 16}}, "numpy") == []


def test_spark_columns_whose_cols_name_one_output_get_unknown_param_and_no_duplicate_output():
    pyspark_or_skip()
    spec = {"a": {**INT, "cols": ["k"]}, "b": {**INT, "cols": ["k"]}}
    assert triples(check(spec, "spark")) == {("unknown_param", "a", "a.cols"), ("unknown_param", "b", "b.cols")}


@pytest.mark.parametrize("engine", ["numpy", "spark"])
@pytest.mark.parametrize("pool", [[(1, 2)], [("a", 1), "b"]])
def test_a_pool_holding_a_tuple_gets_one_record_that_names_the_repair(pool, engine):
    if engine == "spark":
        pyspark_or_skip()
    (record,) = check({"c": {"method": "choice", "values": pool}}, engine)
    assert record["fix"] == "use single values, not lists or tuples, in values"


def test_anomaly_values_without_a_rate_names_both_ways_out():
    (record,) = check({"a": {"method": "integer", "min": 0, "max": 9, "anomaly_values": [99]}}, "numpy")
    assert (record["message"], record["fix"]) == ("anomaly_values needs anomaly_rate", "add anomaly_rate, from 0 to 1, or remove anomaly_values")


@pytest.mark.parametrize("spec, message, fix", [
    ({"d": {"method": "date_text", "start": "01/02/2024", "end": "2024-12-31"}},
     "'01/02/2024' does not parse under date_format '%Y-%m-%d'", "write start in that format or set date_format"),
    ({"d": {"method": "date", "start": "2024-01-01", "end": "soon", "date_format": "%d/%m/%Y"}},
     "'soon' does not parse under date_format '%d/%m/%Y'", "write end in that format or set date_format"),
    ({"a": {"method": "integer", "min": "0", "max": 9}}, "expected int", "give min an int"),
    ({"a": {"method": "float", "min": "0", "max": 9}}, "expected int/float", "give min an int/float"),
    ({}, "no columns", "add at least one column"),
])
def test_a_refusal_states_its_message_and_fix(spec, message, fix):
    (record,) = check(spec, "numpy")
    assert (record["message"], record["fix"]) == (message, fix)


SCHEMA = jsonschema.Draft202012Validator(json.loads(
    (Path(__file__).resolve().parents[1] / "rand_engine" / "randspec.schema.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("column", [
    {"method": "choice", "values": []},
    {"method": "weighted_choice", "weights": {}},
    {"method": "choice_map", "map": {}, "cols": ["k", "v"]},
    {"method": "weighted_choice_map", "map": {}, "cols": ["k", "v"]},
    {"method": "choice_levels", "map": {}, "cols": ["k", "v"]},
    {"method": "pk", "step": 0},
    {"method": "constant", "value": [1]},
    {"method": "constant", "value": {"a": 1}},
    {"method": "integer", "min": 0, "max": 9, "anomaly_values": [99]},
])
def test_the_schema_refuses_what_one_value_shows(column):
    assert check({"c": column}, "numpy") != []
    assert not SCHEMA.is_valid({"c": column})


@pytest.mark.parametrize("column", [
    {"method": "integer", "min": 0, "max": 9, "anomaly_rate": 0, "anomaly_values": []},
    {"method": "pk", "step": -1},
    *[{"method": "constant", "value": value} for value in (None, True, 7, 1.5, "x")],
])
def test_the_schema_accepts_what_the_library_accepts_beside_those_refusals(column):
    assert check({"c": column}, "numpy") == []
    assert SCHEMA.is_valid({"c": column})


def method_sections():
    text = (Path(__file__).resolve().parents[1] / "docs" / "methods.md").read_text(encoding="utf-8")
    return dict(section.split("`\n", 1) for section in text.split("\n## `")[1:])


def test_the_method_pages_say_the_end_of_a_range_is_not_drawn():
    said = {name for name, body in method_sections().items() if "`end` is not included" in body}
    assert said == {"date", "date_text", "timestamp", "epoch_seconds"}


def test_the_method_pages_show_python_values():
    sections = method_sections()
    assert "Its three values: `None`, `None`, `None`" in sections["constant"]
    assert "Its three values: `True`, `True`, `True`" in sections["boolean"]


def test_the_end_of_a_date_range_is_not_drawn():
    spec = {"d": {"method": "date", "start": "2024-01-01", "end": "2024-01-02"}}
    assert DataGenerator(spec, seed=1).size(1000).get_df()["d"].astype(str).unique().tolist() == ["2024-01-01"]


@pytest.mark.parametrize("values, fix", [
    (["a", 1], "write every value as one type"),
    (["a", "b", None], "write every value as one type, and get missing values from null_rate, not None"),
    ([1, 2.5, None], "write every value as one type, and get missing values from null_rate, not None"),
])
def test_a_mixed_pool_names_the_change_that_repairs_it(values, fix):
    (record,) = check({"c": {"method": "choice", "values": values}}, "numpy")
    assert (record["code"], record["path"], record["fix"]) == ("out_of_domain", "c.values", fix)


def test_a_compose_without_slots_or_parts_is_accepted_by_the_library_and_the_schema():
    spec = {"c": {"method": "compose", "pattern": "abc", "slot": "x", "parts": []}}
    assert check(spec, "numpy") == [] and SCHEMA.is_valid(spec)


def as_document(case):
    """The case as the JSON document the schema reads, a dataset when it needs parent tables; None when JSON cannot hold it."""
    try:
        return json.loads(json.dumps(dataset_of(case) if case["parents"] else case["spec"]))
    except TypeError:
        return None


def accepted(document):
    return (check_dataset(document, "numpy") if "tables" in document else check(document, "numpy")) == []


def test_the_schema_accepts_every_right_corpus_row_the_library_accepts():
    documents = [d for d in map(as_document, RIGHT) if d is not None and accepted(d)]
    assert len(documents) >= 100
    assert [d for d in documents if not SCHEMA.is_valid(d)] == []


DATES = ["1969-12-31", "1970-01-01", "2024-01-01", "2024-01-02", "01/02/2024", ""]
POOLS = [[], ["a"], ["a", "b"], [1, 2], [1.5], [True, False], [None], [None, None], [""], [0]]
WEIGHTS = [{}, {"a": 1}, {"a": 0, "b": 2.5}, {"": 1}]
MAPS = [{}, {"a": ["b"]}, {"a": ["b"], "c": ["d", "e"]}, {"a": [["b", 1], ["c", 0]]}, {"a": [["b"], ["c", "d"]]}]
PARTS = [[], [{"method": "digit_string", "length": 1}], [{"method": "choice", "values": ["a"]}, {"method": "integer", "min": 0, "max": 0}]]
BY_NAME = {
    "values": POOLS, "weights": WEIGHTS, "map": MAPS, "parts": PARTS, "value": [None, True, 0, -1.5, "", "x", [], {}],
    "start": DATES, "end": DATES, "date_format": ["%Y-%m-%d", "%d/%m/%Y", "%Y", "abc", ""], "pattern": ["", "abc", "x", "x-x"],
    "slot": ["x", "#"], "format": ["C-{}", "{:08d}"], "references": ["customers.id"],
    "born_before": [{"parent_start": 0, "parent_rate": 1, "child_start": 0, "child_rate": 2}],
    "cols": [["k"], ["k", "v"], ["k", "v", "w"]], "anomaly_values": [[], [99], ["x"], [None]],
}


def draw(rng, param):
    """One value for a catalog parameter: its enum, its bounds and their neighbours, or the named samples."""
    if param.enum:
        return rng.choice(param.enum)
    if param.name in BY_NAME and not (param.name == "start" and param.type is int):
        return rng.choice(BY_NAME[param.name])
    edges = [b + d for b in (param.min, param.max, param.gt) if b is not None for d in (-1, 0, 1)]
    return rng.choice([*edges, -1, 0, 1, 2, 7, 100, *([] if param.type is int else [0.5, 2.5])])


def drawn_documents(count, seed=0):
    """`count` JSON documents the library accepts for each drawn column, the methods taken in turn."""
    rng, found, methods = random.Random(seed), [], list(METHOD_CATALOG.items())
    for attempt in range(count * 200):
        name, method = methods[attempt % len(methods)]
        column = {"method": name}
        for param in (*method.params, *COLUMN_PARAMS):
            required = param.required or param.name == "cols" and method.cols_required
            if required or rng.random() < (0.3 if param in COLUMN_PARAMS else 0.6):
                column[param.name] = draw(rng, param)
        document = {"tables": {"customers": {"rows": 10, "columns": {"id": {"method": "pk"}}},
                               "orders": {"rows": 5, "columns": {"c": column}}}} if name == "fk" else {"c": column}
        if accepted(document) and document not in found:
            found.append(document)
            if len(found) == count:
                break
    return found


def test_the_schema_accepts_every_drawn_spec_the_library_accepts():
    documents = drawn_documents(200)
    columns = [d["tables"]["orders"]["columns"]["c"] if "tables" in d else d["c"] for d in documents]
    assert len(documents) == 200 and {c["method"] for c in columns} == set(METHOD_CATALOG)
    assert [d for d in documents if not SCHEMA.is_valid(d)] == []


@pytest.mark.parametrize("case", MAP_POOLS_OF_SEQUENCES, ids=[c["id"] for c in MAP_POOLS_OF_SEQUENCES])
def test_a_map_pool_of_lists_or_tuples_is_written_to_parquet(case, tmp_path):
    generator = DataGenerator(case["spec"], seed=1).size(4)
    generator.write.format("parquet").save(str(tmp_path / "out.parquet"))
    assert len(pd.read_parquet(tmp_path / "out.parquet")) == 4


@pytest.mark.parametrize("values", [["a", None], [1, 2.5, None]])
def test_a_mixed_pool_of_a_compose_part_advises_no_null_rate(values):
    spec = {"c": {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "choice", "values": values}]}}
    (record,) = check(spec, "numpy")
    assert (record["path"], record["fix"]) == ("c.parts[0].values", "write every value as one type, without None")


@pytest.mark.parametrize("date_format", ["DD/MM/YYYY", "dd-mm-yyyy"])
def test_a_date_format_without_a_directive_is_the_thing_to_change(date_format):
    spec = {"d": {"method": "date", "start": "01/02/2024", "end": "2024-12-31", "date_format": date_format}}
    (record,) = check(spec, "numpy")
    assert (record["path"], record["fix"]) == ("d.start", "set date_format to the format of your dates, such as '%d/%m/%Y'")


ARRAY, SERIES = np.array([1, 2]), pd.Series([1, 2])


@pytest.mark.parametrize("engine, column, records", [
    ("numpy", {"method": "pk", "style": ARRAY}, [("c.style", "wrong_type")]),
    ("numpy", {"method": "pk", "style": pd.NA}, [("c.style", "wrong_type")]),
    ("numpy", {"method": "pk", "format": "{0.x}"}, [("c.format", "key_rule")]),
    ("numpy", {"method": "uuid4", pd.NA: 1}, [("c.<NA>", "unknown_param")]),
    ("numpy", {"method": "uuid4", "kwargs": {pd.NA: 1}}, [("c.kwargs", "legacy_kwargs")]),
    ("numpy", {"method": "uuid4", "anomaly_rate": 1, "anomaly_values": SERIES}, [("c.anomaly_values", "wrong_type")]),
    ("numpy", {"method": "decimal", "min": {"a": 1}, "max": 9, "cols": ["x"]}, [("c.min", "wrong_type")]),
    ("numpy", {"method": "constant", "value": -10**30, "cols": ["a"]}, []),
    ("numpy", {"method": "choice_map", "map": {"a": [10**30]}, "cols": ["k", "v"]}, []),
    ("numpy", {"method": "choice_map", "map": (2**63,), "cols": ["k", "v"]}, [("c.map", "wrong_type")]),
    ("numpy", {"method": "choice_levels", "map": {-1: range(10**30)}, "cols": ["k", "l"]}, [("c.map", "wrong_type")]),
    ("numpy", {"method": "weighted_choice", "weights": range(10**30), "cols": ["a"]}, [("c.weights", "wrong_type")]),
    ("spark", {"method": "choice", "values": [range(3)]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "choice", "values": [range(10**30)]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "choice", "values": [ARRAY]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "choice", "values": [bytearray(b"a")]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "choice", "values": [SERIES, "x"]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "choice", "values": [Decimal("sNaN")]}, [("c.values", "out_of_domain")]),
    ("spark", {"method": "integer", "min": 0, "max": 9, "int_type": ARRAY}, [("c.int_type", "wrong_type")]),
    ("spark", {"method": "uuid4", pd.NA: 1}, [("c.<NA>", "unknown_param")]),
])
def test_check_answers_a_value_it_cannot_judge_with_a_record(engine, column, records):
    if engine == "spark":
        pyspark_or_skip()
    assert [(r["path"], r["code"]) for r in check({"c": column}, engine)] == records


def test_a_spark_pool_value_that_is_a_collection_is_refused_unopened():
    pyspark_or_skip()
    opened = []

    class Collection:
        def __iter__(self):
            opened.append(1)
            return iter(())

    records = check({"c": {"method": "choice", "values": [Collection()]}}, "spark")
    assert ([(r["path"], r["code"]) for r in records], opened) == ([("c.values", "out_of_domain")], [])


CHILD = """
import numpy as np
from rand_engine import DataGenerator, SpecValidationError
D, T = np.datetime64("2024-01-01"), np.True_
try:
    print("rows", len(DataGenerator({"c": %s}, seed=1).size(3).get_df()))
except SpecValidationError as error:
    print([(r["code"], r["path"]) for r in error.errors])
"""


@pytest.mark.parametrize("column, printed", [
    ('{"method": "choice_map", "map": {"a": [D, T]}, "cols": ["k", "v"]}', "rows 3"),
    ('{"method": "weighted_choice_map", "map": {"a": [[D, 1], [T, 1]]}, "cols": ["k", "v"]}', "rows 3"),
    ('{"method": "choice_levels", "map": {"a": [[D, np.int64(1)]]}, "cols": ["k", "v"]}', "rows 3"),
    ('{"method": "choice", "values": [D, T], "cols": ["v"]}', "[('out_of_domain', 'c.values')]"),
    ('{"method": "weighted_choice", "weights": {D: 1, T: 1}, "cols": ["v"]}', "rows 3"),
], ids=["choice_map", "weighted_choice_map", "choice_levels", "choice", "weighted_choice"])
def test_a_spec_with_cols_leaves_the_process_alive(column, printed):
    root = Path(__file__).resolve().parents[1]
    child = subprocess.run([sys.executable, "-c", CHILD % column], cwd=root, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"})
    assert (child.returncode, child.stdout.strip()) == (0, printed)


@pytest.mark.parametrize("engine", ["numpy", "spark"])
def test_a_column_name_utf8_cannot_encode_is_a_record(engine):
    if engine == "spark":
        pyspark_or_skip()
    (record,) = check({"a\ud800": {"method": "uuid4"}}, engine)
    assert (record["code"], record["column"], record["path"], record["fix"]) == (
        "wrong_type", "a\ud800", "'a\\ud800'", "remove the unpaired surrogate from the column name")


UUID_KEYS = {"method": "pk", "style": "permuted", "domain": 2**48, "format": "9f1c2b7e-5d3a-4c11-8e42-{:012x}"}


def orders_of(parent):
    return {"tables": {"customers": {"rows": 3, "columns": {"id": parent}},
                       "orders": {"rows": 5, "columns": {"c": {"method": "fk", "references": "customers.id"}}}}}


def test_a_permuted_pk_without_domain_says_to_add_it():
    (record,) = check({"id": {"method": "pk", "style": "permuted"}}, "numpy")
    assert (record["path"], record["fix"]) == ("id.domain", "add domain, an int from 1 to 2**62, at least the number of rows")
    assert check({"id": {"method": "pk", "style": "permuted", "domain": 100}}, "numpy") == []


def test_too_few_parts_for_the_default_pattern_names_it_and_says_to_give_one():
    part = {"method": "digit_string", "length": 1}
    (record,) = check({"c": {"method": "compose", "parts": [part] * 3}}, "numpy")
    assert (record["message"], record["fix"]) == (
        "the default pattern 'x.x.x-x' holds 4 slots for 3 parts", "add pattern, with one 'x' for each part")
    assert len(DataGenerator({"c": {"method": "compose", "pattern": "x.x.x", "parts": [part] * 3}}, seed=1).size(2).get_df()) == 2


def test_an_fk_to_a_uuid4_column_says_how_to_make_uuid_keys_and_they_work():
    (record,) = check_dataset(orders_of({"method": "uuid4"}), "numpy")
    assert (record["message"], record["fix"]) == (
        "'customers.id' is a uuid4 column, and an fk refers to a pk column",
        "make the parent {'method': 'pk', 'style': 'permuted', 'domain': 2**48, "
        "'format': '9f1c2b7e-5d3a-4c11-8e42-{:012x}'}, whose keys are UUIDs")
    tables = {name: DataGenerator.from_dataset(orders_of(UUID_KEYS), name, seed=1).get_df() for name in ("customers", "orders")}
    keys = tables["customers"]["id"].tolist()
    assert len(set(keys)) == 3 and {uuid.UUID(key).version for key in keys} == {4}
    assert set(tables["orders"]["c"]) <= set(keys)


@pytest.mark.parametrize("engine, column, offered", [
    ("numpy", {"method": "fk", "references": "customers.id"}, "apply, born_before, cols, method, null_rate, references, skew"),
    ("numpy", {"method": "pk"}, "cols, domain, format, key, method, start, step, style"),
    ("spark", {"method": "integer", "min": 0, "max": 9}, "int_type, max, method, min"),
])
def test_an_unknown_name_is_answered_with_the_names_the_method_takes(engine, column, offered):
    if engine == "spark":
        pyspark_or_skip()
    records = check({"c": {**column, "zz": 1}}, engine, FK_PARENTS)
    assert [r["fix"] for r in records if r["path"] == "c.zz"] == [f"use one of {offered}"]


@pytest.mark.parametrize("column", [
    {"method": "choice", "values": ["a", 1]},
    {"method": "choice", "values": ["a", None]},
    {"method": "choice", "values": [True, 1]},
    {"method": "choice", "values": [1.5, "a"]},
    {"method": "choice", "values": [{"a": 1}, "a"]},
    {"method": "compose", "pattern": "x", "slot": "x", "parts": [{"method": "choice", "values": ["a", 1]}]},
    {"method": "pk", "style": "permuted"},
])
def test_the_schema_refuses_a_mixed_pool_and_a_permuted_pk_without_domain(column):
    assert check({"c": column}, "numpy") != []
    assert not SCHEMA.is_valid({"c": column})


@pytest.mark.parametrize("column", [
    *[{"method": "choice", "values": values} for values in (["a", "b"], [1, 2], [1.5, 2.5], [True, False], [None, None], [{"a": 1}, {"b": 2}])],
    {"method": "pk", "style": "permuted", "domain": 9},
    {"method": "pk", "style": "sequence"},
    {"method": "pk"},
])
def test_the_schema_accepts_a_pool_of_one_type_and_every_other_pk(column):
    assert check({"c": column}, "numpy") == []
    assert SCHEMA.is_valid({"c": column})
