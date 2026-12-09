"""SpecValidationError: the public class, its records, and one ASCII line per record."""

import difflib
import re

import pyarrow as pa
import pytest

import rand_engine
from rand_engine import DataGenerator
from rand_engine.examples.common_rand_specs import CommonRandSpecs
from rand_engine.main.spark_generator import SparkGenerator
from rand_engine.validators import exceptions
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.spec_validator import CODES, check
from tests.fixtures.f1_corpus_wrong import WRONG

KEYS = {"column", "path", "code", "message", "fix", "did_you_mean"}

CODE_SET = {
    "not_a_dict", "empty_spec", "missing_method", "unknown_method", "unknown_key", "unknown_param",
    "renamed", "legacy_kwargs", "missing_param", "wrong_type", "out_of_domain", "cols_required",
    "cols_count", "duplicate_output", "key_rule", "apply_invalid", "cannot_generate", "stream_collision",
}

WRONG_SPEC = {"a": {"method": "integer", "mim": 1, "max": 3}, "b": {"method": "integr"}}


def raised(call):
    with pytest.raises(SpecValidationError) as caught:
        call()
    return caught.value


def test_export_is_the_exceptions_module_class_and_a_rand_engine_error():
    assert rand_engine.SpecValidationError is exceptions.SpecValidationError
    assert issubclass(SpecValidationError, RandEngineError)
    with pytest.raises(RandEngineError):
        DataGenerator({})


def test_codes_are_the_closed_set_of_18():
    assert len(CODES) == 18
    assert set(CODES) == CODE_SET


def test_constructor_exposes_the_records_as_errors():
    records = check(WRONG_SPEC, "numpy")
    assert records
    assert SpecValidationError(records).errors == records


def test_data_generator_errors_equal_the_engine_records():
    error = raised(lambda: DataGenerator(WRONG_SPEC))
    assert error.errors == check(WRONG_SPEC, "numpy")
    assert isinstance(error.errors, list)
    assert all(isinstance(r, dict) and set(r) == KEYS for r in error.errors)


def test_spark_generator_errors_equal_the_engine_records(spark_session, spark_functions):
    error = raised(lambda: SparkGenerator(spark_session, spark_functions, WRONG_SPEC))
    assert error.errors == check(WRONG_SPEC, "spark")
    assert all(set(r) == KEYS for r in error.errors)


@pytest.mark.parametrize("spec, code", [(None, "not_a_dict"), ({}, "empty_spec")])
def test_column_is_none_for_spec_level_codes(spec, code):
    (record,) = raised(lambda: DataGenerator(spec)).errors
    assert record["code"] == code
    assert record["column"] is None


def test_column_is_set_for_a_column_code():
    error = raised(lambda: DataGenerator({"a": {"method": "integr"}}))
    assert [r["column"] for r in error.errors] == ["a"]


@pytest.mark.parametrize("spec, code", [
    ({"a": {"method": "integers", "min": 1, "max": 3}}, "renamed"),
    ({"a": {"method": "integer", "kwargs": {"min": 1, "max": 3}}}, "legacy_kwargs"),
])
def test_fix_is_non_empty_for_renamed_and_legacy_kwargs(spec, code):
    hits = [r for r in raised(lambda: DataGenerator(spec)).errors if r["code"] == code]
    assert hits
    assert all(isinstance(r["fix"], str) and r["fix"] for r in hits)


@pytest.mark.parametrize("spec, code, name, known, expected", [
    ({"a": {"method": "integr"}}, "unknown_method", "integr", ["integer", "float"], "integer"),
    ({"a": {"method": "integer", "min": 1, "max": 3, "nul_rate": 0.1}}, "unknown_param", "nul_rate", ["null_rate", "min"], "null_rate"),
    ({"a": {"method": "integer", "min": 1, "max": 3, "zzzzzz": 1}}, "unknown_param", "zzzzzz", ["null_rate", "min"], None),
])
def test_did_you_mean_is_the_difflib_match_for_method_and_param(spec, code, name, known, expected):
    (record,) = [r for r in raised(lambda: DataGenerator(spec)).errors if r["code"] == code]
    assert difflib.get_close_matches(name, known, n=1) == ([expected] if expected else [])
    assert record["did_you_mean"] == expected


def test_did_you_mean_is_the_difflib_match_for_unknown_key():
    schema = pa.schema([("id", pa.int64()), ("name", pa.string())])
    error = raised(lambda: CommonRandSpecs.from_schema(schema, {"idd": {"method": "integer", "min": 1, "max": 3}}))
    (record,) = error.errors
    assert record["code"] == "unknown_key"
    assert difflib.get_close_matches("idd", ["id", "name"], n=1) == ["id"]
    assert record["did_you_mean"] == "id"


def test_str_has_one_ascii_line_per_record_without_a_banner():
    error = raised(lambda: DataGenerator(WRONG_SPEC))
    text = str(error)
    assert len(error.errors) == 3
    assert len(text.splitlines()) == len(error.errors)
    assert "=" * 10 not in text
    assert text.isascii()


def corpus_records():
    return [(c["id"], r) for c in WRONG for engine in ("numpy", "spark") for r in check(c["spec"], engine)]


def whole_path_count(path, line):
    return len(re.findall(rf"(?<![\w.]){re.escape(path)}(?![\w.])", line))


def test_every_corpus_line_holds_its_path_exactly_once():
    records = [r for _, r in corpus_records()]
    lines = str(SpecValidationError(records)).splitlines()
    assert len(lines) == len(records)
    assert [(r["path"], whole_path_count(r["path"], line)) for r, line in zip(records, lines) if r["path"] and whole_path_count(r["path"], line) != 1] == []


def test_every_corpus_fix_is_neither_the_reason_nor_contains_it():
    def reason(r):
        return r["message"].removeprefix(r["path"] + ": ")

    assert [(i, r["code"], r["fix"]) for i, r in corpus_records() if r["fix"] == reason(r) or reason(r) in r["fix"]] == []
