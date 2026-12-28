"""
Tests for DataGenerator with INVALID specifications.

These tests validate that the DataGenerator properly raises exceptions
when provided with incorrect spec configurations.
"""

import pytest
from rand_engine.main.data_generator import DataGenerator
from rand_engine.validators.exceptions import SpecValidationError, RandEngineError
from tests.fixtures.f1_data_generator_specs_right import rand_spec_with_kwargs
from tests.fixtures.f1_data_generator_specs_wrong import (
    wrong_spec_not_dict,
    wrong_spec_empty,
    wrong_spec_missing_method,
    wrong_spec_unknown_method,
    wrong_spec_method_not_string,
    wrong_spec_missing_required_param,
    wrong_spec_wrong_param_type,
    wrong_spec_missing_kwargs_and_args,
    wrong_spec_method_requires_cols,
    wrong_spec_cols_not_list,
    wrong_spec_transformers_not_list,
    wrong_spec_transformer_not_callable,
    wrong_spec_kwargs_not_dict,
    wrong_spec_column_not_dict,
)


def records(exc_info):
    return [(r["code"], r["path"]) for r in exc_info.value.errors]


def test_spec_not_dict(wrong_spec_not_dict):
    """Test that DataGenerator raises exception when spec is not a dictionary."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_not_dict)
    
    assert records(exc_info) == [('not_a_dict', '')]


def test_spec_empty(wrong_spec_empty):
    """Test that DataGenerator raises exception when spec is empty."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_empty)
    
    assert records(exc_info) == [('empty_spec', '')]


def test_spec_missing_method(wrong_spec_missing_method):
    """Test that DataGenerator raises exception when 'method' field is missing."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_missing_method)
    
    assert records(exc_info) == [('missing_method', 'age.method')]


def test_spec_unknown_method(wrong_spec_unknown_method):
    """Test that DataGenerator raises exception when method doesn't exist."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_unknown_method)
    
    assert records(exc_info) == [('unknown_method', 'age.method')]


def test_spec_method_not_string(wrong_spec_method_not_string):
    """Test that DataGenerator raises exception when method is not a string."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_method_not_string)
    
    assert records(exc_info) == [('wrong_type', 'age.method')]


def test_spec_missing_required_param(wrong_spec_missing_required_param):
    """Test that DataGenerator raises exception when required parameter is missing."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_missing_required_param)
    
    assert records(exc_info) == [('missing_param', 'age.max')]


def test_spec_wrong_param_type(wrong_spec_wrong_param_type):
    """Test that DataGenerator raises exception when parameter has wrong type."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_wrong_param_type)
    
    assert records(exc_info) == [('wrong_type', 'age.min'), ('wrong_type', 'age.max')]


def test_spec_missing_kwargs_and_args(wrong_spec_missing_kwargs_and_args):
    """Test that DataGenerator raises exception when neither kwargs nor args are present."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_missing_kwargs_and_args)
    
    assert records(exc_info) == [('missing_param', 'age.min'), ('missing_param', 'age.max')]


def test_spec_method_requires_cols(wrong_spec_method_requires_cols):
    """Test that DataGenerator raises exception when 'cols' field is missing for methods that require it."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_method_requires_cols)
    
    assert records(exc_info) == [('cols_required', 'device_os.cols')]


def test_spec_cols_not_list(wrong_spec_cols_not_list):
    """Test that DataGenerator raises exception when 'cols' is not a list."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_cols_not_list)
    
    assert records(exc_info) == [('wrong_type', 'device_os.cols')]


def test_spec_transformers_not_list(wrong_spec_transformers_not_list):
    """Test that DataGenerator raises exception when transformers is not a list."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_transformers_not_list)
    
    assert records(exc_info) == [('apply_invalid', 'name.apply')]


def test_spec_transformer_not_callable(wrong_spec_transformer_not_callable):
    """Test that DataGenerator raises exception when transformer is not callable."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_transformer_not_callable)
    
    assert records(exc_info) == [('apply_invalid', 'name.apply[0]')]


def test_spec_kwargs_not_dict(wrong_spec_kwargs_not_dict):
    """Test that DataGenerator raises exception when kwargs is not a dictionary."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_kwargs_not_dict)
    
    assert records(exc_info) == [('legacy_kwargs', 'age.kwargs')]


def test_spec_column_not_dict(wrong_spec_column_not_dict):
    """Test that DataGenerator raises exception when column configuration is not a dictionary."""
    with pytest.raises(SpecValidationError) as exc_info:
        DataGenerator(wrong_spec_column_not_dict)
    
    assert records(exc_info) == [('wrong_type', 'age')]


def test_multiple_wrong_specs_sequential():
    """Test multiple wrong specs in sequence to ensure validator works consistently."""
    wrong_specs = [
        {"age": {"method": "unknown_method", "min": 0}},
        {"age": {"min": 0, "max": 100}},  # Missing method
        {"age": "not_a_dict"},
    ]
    
    for spec in wrong_specs:
        with pytest.raises(SpecValidationError):
            DataGenerator(spec)


def test_valid_spec_should_not_raise():
    """Test that a valid spec does NOT raise exception when validation passes."""
    valid_spec = {
        "id": {"method": "digit_string", "length": 8},
        "age": {"method": "integer", "min": 0, "max": 100},
        "salary": {"method": "float", "min": 0, "max": 10000, "decimals": 2},
    }
    
    # Should not raise any exception - validation is automatic
    generator = DataGenerator(valid_spec)
    df = generator.size(10).get_df()
    
    assert df.shape[0] == 10
    assert set(df.columns) == set(valid_spec.keys())


def test_no_size_raises_library_error(rand_spec_with_kwargs):
  """No size set raises RandEngineError naming .size(n)."""
  with pytest.raises(RandEngineError) as error:
    DataGenerator(rand_spec_with_kwargs).get_df()
  assert str(error.value) == "No size set: call .size(n) with an int or a callable returning one."
