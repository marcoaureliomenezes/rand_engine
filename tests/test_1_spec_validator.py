"""The engine `check(spec, engine)` over the conformance corpus."""

import ast
import zlib

import pytest

from rand_engine import DataGenerator, SparkGenerator
from rand_engine.validators.catalog import METHOD_CATALOG
from rand_engine.validators.exceptions import SpecValidationError
from rand_engine.validators.spec_validator import CHECKS, CODES, check
from tests.fixtures.f1_corpus_right import RIGHT
from tests.fixtures.f1_corpus_wrong import AUDIT_CASES, FIXTURE_CASES, LEDGER_CASES, RULE_CASES, WRONG

LEDGER_BUGS = {
    "validator-accepts-aware-date-bounds", "validator-warnings-raised-as-errors",
    "date-format-required-but-docs-omit-it", "distincts-multi-map-drops-levels-silently",
    "distincts-map-empty-pool-validates", "distincts-multi-map-empty-domain-validates",
    "probability-wrong-type-escapes-validation", "float-decimals-unbounded-validates",
    "spark-integers-width-2pow53-validates-then-raises", "fk-parent-args-validates",
    "int-zfilled-nonpositive-length-validates-then-raises", "int-zfilled-length-above-18-validates-then-raises",
    "validator-engine-schema-drift", "method-registry-has-five-owners", "validated-specs-fail-in-generation",
    "distincts-prop-negative-weight-drops-value", "anomaly-values-dtype-validates-then-raises",
    "validator-non-string-kwarg-raises-typeerror", "cols-rule-refuses-non-string-names",
    "spark-mixed-type-pool-refused", "spark-pool-types-fail-or-corrupt",
}

CODE_SET = {
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param",
    "renamed", "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required",
    "cols_count", "duplicate_output", "key_rule", "apply_invalid", "cannot_generate",
}

# raised by from_schema and the generation net, never by the engine
NOT_FROM_ENGINE = {"unknown_key", "cannot_generate"}


def triples(records):
    return {(r["code"], r["column"], r["path"]) for r in records}


def spark_verdict(case):
    return (case["code"], case["column"], case["path"]) if case["spark"] == "same" else case["spark"]


def pyspark_or_skip():
    pytest.importorskip("pyspark")


def test_codes_are_the_seventeen_members():
    assert len(CODES) == 17
    assert set(CODES) == CODE_SET


def test_corpus_holds_36_probe_specs_and_the_21_ledger_repros():
    assert len(FIXTURE_CASES) == 14
    assert len(AUDIT_CASES) == 22
    ledger = {c["bug"] for c in WRONG if c["bug"]} | {c["bug"] for c in RIGHT if c["bug"]}
    assert ledger == LEDGER_BUGS
    assert all(c["bug"] for c in LEDGER_CASES)


def test_the_operator_rulings_sit_in_their_own_field_not_in_bug():
    assert {c["ruling"] for c in WRONG if c["ruling"]} == {"ruling-13", "ruling-14", "ruling-15"}
    assert not any(str(c["bug"]).startswith("ruling") for c in WRONG)


@pytest.mark.parametrize("case", WRONG, ids=[c["id"] for c in WRONG])
def test_wrong_spec_gives_its_record_on_numpy(case):
    records = check(case["spec"], "numpy")
    assert (case["code"], case["column"], case["path"]) in triples(records)
    for record in records:
        if (record["code"], record["column"], record["path"]) == (case["code"], case["column"], case["path"]):
            assert case["fix"] in record["fix"]
            if case["did_you_mean"]:
                assert record["did_you_mean"] == case["did_you_mean"]


@pytest.mark.parametrize("case", WRONG, ids=[c["id"] for c in WRONG])
def test_wrong_spec_on_spark_agrees_except_the_named_overlay(case):
    pyspark_or_skip()
    verdict = spark_verdict(case)
    records = check(case["spec"], "spark")
    if verdict is None:
        assert records == []
    else:
        assert verdict in triples(records)


@pytest.mark.parametrize("case", RIGHT, ids=[c["id"] for c in RIGHT])
def test_valid_spec_is_accepted_on_numpy(case):
    assert check(case["spec"], "numpy") == []


@pytest.mark.parametrize("case", RIGHT, ids=[c["id"] for c in RIGHT])
def test_valid_spec_on_spark_agrees_except_the_named_overlay(case):
    pyspark_or_skip()
    records = check(case["spec"], "spark")
    if case["spark"] is None:
        assert records == []
    else:
        assert case["spark"] in triples(records)


def test_every_code_the_corpus_raises_belongs_to_codes():
    raised = {r["code"] for c in WRONG for r in check(c["spec"], "numpy")}
    assert raised <= CODE_SET
    assert raised == CODE_SET - NOT_FROM_ENGINE


def test_the_two_crc32_equal_names_of_the_corpus_collide():
    assert zlib.crc32(b"plumless") == zlib.crc32(b"buckeroo")
    spec = {"plumless": {"method": "integer", "min": 0, "max": 9}, "buckeroo": {"method": "integer", "min": 0, "max": 9}}
    assert ("key_rule", "buckeroo", "buckeroo") in triples(check(spec, "numpy"))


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


@pytest.mark.parametrize("case_id, flat", [
    ("rl_legacy_kwargs_on_a_0_8_fk",
     {"method": "fk", "parent": {"method": "pk", "start": 1, "format": "P{}"}, "parent_size": 100, "skew": 0.5}),
    ("rl_legacy_kwargs_on_a_0_8_compose",
     {"method": "compose", "pattern": "x-x", "slot": "x", "apply": [], "parts": [
         {"method": "integer", "min": 0, "max": 9}, {"method": "boolean", "true_rate": 0.3}]}),
])
def test_legacy_kwargs_fix_of_a_nested_column_is_the_whole_column_flat_and_renamed(case_id, flat):
    case = next(c for c in WRONG if c["id"] == case_id)
    records = check(case["spec"], "numpy")
    (legacy,) = [r for r in records if r["code"] == "legacy_kwargs"]
    assert ast.literal_eval(legacy["fix"][legacy["fix"].index("{"):]) == flat
    assert {r["code"] for r in records} <= {"legacy_kwargs", "renamed"}


def test_apply_is_accepted_on_an_fk_column_and_refused_on_a_pk_column():
    assert "apply_on_fk" in {c["id"] for c in RIGHT}
    assert ("key_rule", "id", "id.apply") in {(c["code"], c["column"], c["path"]) for c in WRONG if c["id"] == "rl_apply_on_pk"}


GENERATES = [c for c in RIGHT if c["net"] != "cannot_generate"]
SPARK_GENERATES = [c for c in RIGHT if c["spark"] is None]


@pytest.mark.parametrize("case", GENERATES, ids=[c["id"] for c in GENERATES])
def test_valid_spec_generates_on_data_generator(case):
    assert len(DataGenerator(case["spec"], seed=1).size(5).get_df()) == 5


@pytest.mark.parametrize("case", SPARK_GENERATES, ids=[c["id"] for c in SPARK_GENERATES])
def test_valid_spark_enabled_spec_generates_on_spark_generator(case, spark_session, spark_functions):
    assert SparkGenerator(spark_session, spark_functions, case["spec"], seed=1).size(5).get_df().count() == 5


def test_a_spec_the_engine_accepts_but_cannot_generate_is_refused_at_construction():
    (case,) = [c for c in RIGHT if c["net"] == "cannot_generate"]
    assert check(case["spec"], "numpy") == []
    with pytest.raises(SpecValidationError) as error:
        DataGenerator(case["spec"])
    (record,) = error.value.errors
    assert (record["code"], record["column"]) == ("cannot_generate", "a")
