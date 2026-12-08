"""The engine `check(spec, engine)` over the conformance corpus."""

import zlib

import pytest

from rand_engine.validators.catalog import METHOD_CATALOG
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
    ledger = {c["bug"] for c in LEDGER_CASES} | {c["bug"] for c in RIGHT if c["bug"]}
    assert ledger == LEDGER_BUGS
    assert all(c["bug"] for c in LEDGER_CASES)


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

