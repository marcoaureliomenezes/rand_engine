"""from 
Unit tests for PyCore methods.

Tests the Python-based generation methods in rand_engine/core/_py_core.py.
These methods handle complex distinct value generation patterns.
"""
import tracemalloc
import pytest
import numpy as np
import pyarrow as pa
from rand_engine.core._py_core import PyCore
from rand_engine.core._np_core import NPCore
from rand_engine.main.data_generator import DataGenerator
from tests.fixtures.f2_seed_oracle import alias_oracle

RNG = np.random.default_rng(0)


def _levels(result):
  return [c.to_pylist() if isinstance(c, (pa.Array, pa.ChunkedArray)) else list(c) for c in result]


class TestPyCoreComplexDistincts:
    """Test complex distinct pattern generation."""
    
    def test_gen_complex_distincts_simple_pattern(self):
        """Test complex distincts with simple IP-like pattern."""
        size = 10
        pattern = "x.x.x.x"
        replacement = "x"
        templates = [
            {"method": NPCore.gen_distincts, "kwargs": {"distincts": ["192", "172"]}},
            {"method": NPCore.gen_distincts, "kwargs": {"distincts": ["168", "10"]}},
            {"method": NPCore.gen_ints, "kwargs": {"min": 0, "max": 255, "int_type": "int32"}},
            {"method": NPCore.gen_ints, "kwargs": {"min": 1, "max": 254, "int_type": "int32"}}
        ]
        
        result = PyCore.gen_complex_distincts(rng=RNG, 
            size=size,
            pattern=pattern,
            replacement=replacement,
            templates=templates
        )
        
        assert len(result) == size
        assert isinstance(result, (pa.Array, pa.ChunkedArray))
        
        # Check format (IP-like)
        for item in result.to_pylist():
            parts = str(item).split(".")
            assert len(parts) == 4
            assert parts[0] in ["192", "172"]
            assert parts[1] in ["168", "10"]
    
    def test_gen_complex_distincts_custom_pattern(self):
        """Test complex distincts with custom pattern."""
        size = 20
        pattern = "ID-x-x"
        replacement = "x"
        templates = [
            {"method": NPCore.gen_ints_zfilled, "kwargs": {"length": 4}},
            {"method": NPCore.gen_distincts, "kwargs": {"distincts": ["A", "B", "C"]}}
        ]
        
        result = PyCore.gen_complex_distincts(rng=RNG, 
            size=size,
            pattern=pattern,
            replacement=replacement,
            templates=templates
        )
        
        assert len(result) == size
        
        # Check format
        for item in result:
            item_str = str(item)
            assert item_str.startswith("ID-")
            parts = item_str.split("-")
            assert len(parts) == 3
            assert len(parts[1]) == 4  # Zero-filled 4 digits
            assert parts[2] in ["A", "B", "C"]
    
    def test_gen_complex_distincts_with_string_methods(self):
        """Test complex distincts using string method names."""
        size = 15
        pattern = "x-x-x"
        replacement = "x"
        templates = [
            {"method": "integer", "kwargs": {"min": 1, "max": 100, "int_type": "int32"}},
            {"method": "choice", "kwargs": {"distincts": ["alpha", "beta", "gamma"]}},
            {"method": "digit_string", "kwargs": {"length": 6}}
        ]
        
        result = PyCore.gen_complex_distincts(rng=RNG, 
            size=size,
            pattern=pattern,
            replacement=replacement,
            templates=templates
        )
        
        assert len(result) == size
        
        # Check format
        for item in result:
            parts = str(item).split("-")
            assert len(parts) == 3
            assert parts[1] in ["alpha", "beta", "gamma"]
            assert len(parts[2]) == 6
    
    def test_gen_complex_distincts_mac_address_like(self):
        """Test complex distincts for MAC address-like pattern."""
        size = 10
        pattern = "x:x:x:x:x:x"
        replacement = "x"
        # MAC address uses hex (simulate with distincts)
        hex_values = [f"{i:02X}" for i in range(256)]
        templates = [
            {"method": NPCore.gen_distincts, "kwargs": {"distincts": hex_values}} for _ in range(6)
        ]
        
        result = PyCore.gen_complex_distincts(rng=RNG, 
            size=size,
            pattern=pattern,
            replacement=replacement,
            templates=templates
        )
        
        assert len(result) == size
        
        # Check format
        for item in result:
            parts = str(item).split(":")
            assert len(parts) == 6


class TestPyCoreDistinctsMap:
    """Test mapped distinct generation."""
    
    def test_gen_distincts_map_simple(self):
        """Test simple category mapping."""
        size = 100
        distincts = {
            "Fruit": ["apple", "banana", "orange"],
            "Vegetable": ["carrot", "lettuce", "tomato"]
        }
        result = PyCore.gen_distincts_map(rng=RNG, size=size, distincts=distincts)
        
        category, value = _levels(result)
        assert len(result) == 2
        assert len(category) == len(value) == size
        
        # Check all results are valid category-value pairs
        expected_pairs = [
            ("Fruit", "apple"), ("Fruit", "banana"), ("Fruit", "orange"),
            ("Vegetable", "carrot"), ("Vegetable", "lettuce"), ("Vegetable", "tomato")
        ]
        assert all(item in expected_pairs for item in zip(category, value))
    
    def test_gen_distincts_map_single_category(self):
        """Test mapping with single category."""
        size = 50
        distincts = {
            "Color": ["red", "green", "blue"]
        }
        result = PyCore.gen_distincts_map(rng=RNG, size=size, distincts=distincts)
        
        category, value = _levels(result)
        assert len(category) == len(value) == size
        # All should be from Color category
        expected_pairs = [("Color", "red"), ("Color", "green"), ("Color", "blue")]
        assert all(item in expected_pairs for item in zip(category, value))


class TestPyCoreDistinctsMultiMap:
    """Test multi-level mapped distinct generation."""
    
    def test_gen_distincts_multi_map_basic(self):
        """Test multi-map with nested lists."""
        size = 100
        distincts = {
            "PF": [["premium", "standard"], ["gold", "silver"]],
            "PJ": [["premium", "standard"], ["platinum", "basic"]]
        }
        result = PyCore.gen_distincts_multi_map(rng=RNG, size=size, distincts=distincts)
        
        assert len(result) == 3  # category + 2 levels
        assert all(len(col) == size for col in result)
        assert set(_levels(result)[0]) <= {"PF", "PJ"}
    
    def test_gen_distincts_multi_map_simple(self):
        """Test multi-map with simple structure."""
        size = 50
        distincts = {
            "Type1": [["A"], ["X"]],
            "Type2": [["B"], ["Y"]]
        }
        result = PyCore.gen_distincts_multi_map(rng=RNG, size=size, distincts=distincts)
        
        assert len(result) == 3
        assert all(len(col) == size for col in result)
        assert set(_levels(result)[0]) <= {"Type1", "Type2"}


def test_weighted_map_frequencies_are_within_four_sigma_of_their_shares():
    distincts = {"A": [("a", 0.1), ("b", 0.3)], "B": [("c", 0.6), (99, 0)]}
    result = PyCore.gen_distincts_map_prop(10**4, distincts, rng=np.random.default_rng(42))
    assert result[1].type == pa.string()
    category, value = _levels(result)
    assert set(category) == {"A", "B"} and 99 not in set(value)
    for pair, share in {("A", "a"): 0.1, ("A", "b"): 0.3, ("B", "c"): 0.6}.items():
        count = sum(1 for row in zip(category, value) if row == pair)
        assert abs(count - 10**4 * share) <= 4 * (10**4 * share * (1 - share)) ** 0.5


def test_map_prop_values_equal_the_independent_oracle():
    distincts = {"a": [("x", 0.5), ("y", 1.5)], "b": [("x", 2), ("z", 4)]}
    pairs = [(k, v, w) for k, ps in distincts.items() for v, w in ps]
    picked = alias_oracle([w for *_, w in pairs], np.random.default_rng(7).random(200))
    result = PyCore.gen_distincts_map_prop(200, distincts, rng=np.random.default_rng(7))
    assert _levels(result) == [[pairs[i][0] for i in picked], [pairs[i][1] for i in picked]]


class TestPyCoreDistinctsMapProp:
    """Test proportional mapped distinct generation."""
    
    def test_gen_distincts_map_prop_basic(self):
        """Test proportional category-value mapping."""
        size = 1000
        distincts = {
            "Junior": [("basic", 70), ("intermediate", 30)],
            "Senior": [("advanced", 60), ("expert", 40)]
        }
        result = PyCore.gen_distincts_map_prop(rng=RNG, size=size, distincts=distincts)
        
        category, value = _levels(result)
        assert len(result) == 2
        assert len(category) == len(value) == size
        
        # Check all are valid tuples
        expected_values = [
            ("Junior", "basic"),
            ("Junior", "intermediate"),
            ("Senior", "advanced"),
            ("Senior", "expert")
        ]
        assert all(item in expected_values for item in zip(category, value))
    
    def test_gen_distincts_map_prop_distribution(self):
        """Test that proportional distribution is approximately correct."""
        size = 10000
        distincts = {
            "A": [("A1", 80), ("A2", 20)],
            "B": [("B1", 50), ("B2", 50)]
        }
        result = PyCore.gen_distincts_map_prop(rng=RNG, size=size, distincts=distincts)
        
        # Count occurrences
        from collections import Counter
        counts = Counter(zip(*_levels(result)))
        
        # Check proportions exist
        assert ("A", "A1") in counts
        assert ("A", "A2") in counts
        assert ("B", "B1") in counts
        assert ("B", "B2") in counts
    
    def test_gen_distincts_map_prop_single_category(self):
        """Test proportional mapping with single category."""
        size = 500
        distincts = {
            "Status": [("active", 70), ("inactive", 20), ("suspended", 10)]
        }
        result = PyCore.gen_distincts_map_prop(rng=RNG, size=size, distincts=distincts)
        
        category, value = _levels(result)
        assert len(category) == len(value) == size
        
        # All should be from Status category
        for cat, val in zip(category, value):
            assert cat == "Status"
            assert val in ["active", "inactive", "suspended"]


def test_a_map_weight_of_1e9_draws_without_a_list():
    tracemalloc.start()
    try:
        result = PyCore.gen_distincts_map_prop(rng=np.random.default_rng(42), size=1000, distincts={"A": [("x", 10**9), ("y", 1)]})
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 2**20
    category, value = _levels(result)
    assert len(category) == len(value) == 1000
    assert set(zip(category, value)) <= {("A", "x"), ("A", "y")}


class TestPyCoreEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_gen_complex_distincts_template_count_mismatch(self):
        """Test that assertion fails when template count doesn't match replacements."""
        size = 10
        pattern = "x.x.x"
        replacement = "x"
        templates = [
            {"method": NPCore.gen_ints, "kwargs": {"min": 0, "max": 255, "int_type": "int32"}},
            {"method": NPCore.gen_ints, "kwargs": {"min": 0, "max": 255, "int_type": "int32"}}
            # Missing one template!
        ]
        
        with pytest.raises(AssertionError):
            PyCore.gen_complex_distincts(rng=RNG, 
                size=size,
                pattern=pattern,
                replacement=replacement,
                templates=templates
            )
    


class TestPyCoreIntegration:
    """Integration tests combining multiple PyCore methods."""
    
    def test_complex_distincts_with_multiple_types(self):
        """Test complex pattern combining different NPCore methods."""
        size = 50
        pattern = "USER-x-x-x"
        replacement = "x"
        templates = [
            {"method": NPCore.gen_ints_zfilled, "kwargs": {"length": 8}},
            {"method": NPCore.gen_distincts, "kwargs": {"distincts": ["ACTIVE", "INACTIVE", "PENDING"]}},
            {"method": NPCore.gen_ints, "kwargs": {"min": 1, "max": 999, "int_type": "int32"}}
        ]
        
        result = PyCore.gen_complex_distincts(rng=RNG, 
            size=size,
            pattern=pattern,
            replacement=replacement,
            templates=templates
        )
        
        assert len(result) == size
        
        # Verify pattern
        for item in result:
            item_str = str(item)
            assert item_str.startswith("USER-")
            parts = item_str.split("-")
            assert len(parts) == 4
            assert len(parts[1]) == 8  # Zero-filled
            assert parts[2] in ["ACTIVE", "INACTIVE", "PENDING"]


def test_gen_distincts_map_puts_category_first():
    """Operator ruling G9: (category, value), like distincts_map_prop."""
    result = PyCore.gen_distincts_map(rng=RNG, size=50, distincts={"smartphone": ["android", "ios"]})
    category, value = _levels(result)
    assert category == ["smartphone"] * 50
    assert set(value) == {"android", "ios"}


def _int(**kw):
    return {"method": "integer", "kwargs": kw}


@pytest.mark.parametrize("pattern, templates, expected", [
    ("x.x.x.x",
     [{"method": "choice", "kwargs": {"distincts": ["192", "172", "10"]}}, _int(min=0, max=255), _int(min=0, max=255), _int(min=1, max=254)],
     [".".join(p) for p in (("10", "229", "213", "77"), ("172", "148", "57", "73"), ("10", "198", "14", "222"))]),
    ("n-x", [_int(min=0, max=100)], ["n-95", "n-63", "n-69"]),
    ("x|x", [{"method": "float", "kwargs": {"min": 0, "max": 10, "decimals": 2}}, _int(min=1, max=9)],
     ["9.45|9", "6.25|6", "6.84|7"]),
    ("x/x/x", [{"method": "boolean", "kwargs": {}}] * 3, ["False/True/True", "False/True/False", "False/False/False"]),
    ("#x", [_int(min=0, max=10**12, int_type="int64")], ["#625095466605", "#897213800970", "#775685690245"]),
    ("ID-x", [{"method": "digit_string", "kwargs": {"length": 5}}], ["ID-94490", "ID-62509", "ID-68417"]),
    ("u:x", [{"method": "uuid4", "kwargs": {}}],
     ["u:8b4ae5f1-a941-46a0-956a-26afbccdafe5", "u:62f90a94-5f56-43c6-8227-6ad5ab2da739", "u:4551370e-99b2-474c-b427-fa48d732a1df"]),
], ids=["ci_ip", "int", "float", "bool", "bigint", "zfilled", "uuid4"])
def test_gen_complex_distincts_arrow_text_matches_080(pattern, templates, expected):
    result = PyCore.gen_complex_distincts(size=3, pattern=pattern, replacement="x", templates=templates,
                                          rng=np.random.default_rng(7))
    assert isinstance(result, (pa.Array, pa.ChunkedArray))
    assert result.type == pa.string()
    assert result.to_pylist() == expected


@pytest.mark.parametrize("kwargs, head, tail", [
    (dict(min=-100, max=100, int_type="int8"), ["n:-5", "n:2", "n:51"], ["n:5", "n:83", "n:-71"]),
    (dict(min=-20000, max=20000, int_type="int16"), ["n:-1072", "n:473", "n:10207"], ["n:1025", "n:16427", "n:-14038"]),
], ids=["int8", "int16"])
def test_gen_complex_distincts_narrow_int_part_spanning_past_the_signed_max_renders_signed_text(kwargs, head, tail):
    result = PyCore.gen_complex_distincts(300, pattern="n:x", replacement="x", templates=[_int(**kwargs)],
                                          rng=np.random.default_rng(1)).to_pylist()
    assert (len(result), result[:3], result[-3:]) == (300, head, tail)


def test_gen_complex_distincts_templateless_pattern_repeats_literal():
    result = PyCore.gen_complex_distincts(3, pattern="ABC", replacement="x", templates=[], rng=np.random.default_rng(7))
    assert result.type == pa.string()
    assert result.to_pylist() == ["ABC"] * 3


_MAP_FAMILY_DRAWS = {
    "map": ({"mobile": ["android", "ios"], "desktop": ["windows", "macos", "linux"]}, [
        ["desktop", "mobile", "mobile", "mobile", "mobile", "desktop", "desktop", "desktop"],
        ["linux", "android", "android", "ios", "android", "linux", "linux", "windows"]]),
    "multi_map": ({"tech": [["software", "hardware"], ["small", "medium", "large"]]}, [
        ["tech"] * 8,
        ["hardware", "software", "software", "software", "software", "hardware", "hardware", "hardware"],
        ["medium", "small", "medium", "medium", "medium", "medium", "large", "small"]]),
    "map_prop": ({"EQUITY": [("BUY", 6), ("SELL", 4)], "FX": [("BUY", 5), ("SELL", 5)]}, [
        ["EQUITY", "EQUITY", "FX", "FX", "EQUITY", "EQUITY", "FX", "EQUITY"],
        ["BUY", "BUY", "SELL", "BUY", "BUY", "SELL", "SELL", "BUY"]]),
}


@pytest.mark.parametrize("name", list(_MAP_FAMILY_DRAWS))
def test_map_family_returns_one_arrow_text_column_per_level(name):
    distincts, expected = _MAP_FAMILY_DRAWS[name]
    result = getattr(PyCore, f"gen_distincts_{name}")(size=8, distincts=distincts, rng=np.random.default_rng(3))
    assert len(result) == len(expected)
    assert all(isinstance(c, (pa.Array, pa.ChunkedArray)) and c.type == pa.string() for c in result)
    assert _levels(result) == expected


@pytest.mark.parametrize("level, expected", [
    ([1, "a"], ["a", 1, 1, 1, "a", "a", 1, "a"]),
    (["a", None], [None, "a", "a", "a", None, None, "a", None]),
], ids=["mixed_int_str", "str_and_none"])
def test_distincts_map_non_text_level_keeps_object_dtype_and_values(level, expected):
    spec = {"x": {"method": "choice_map", "cols": ["k", "v"], "map": {"x": level}}}
    df = DataGenerator(spec, seed=3).size(8).get_df()
    assert df["v"].dtype == object
    assert df["v"].tolist() == expected
    assert df["k"].tolist() == ["x"] * 8


_INT_999 = {"method": "integer", "kwargs": {"min": 0, "max": 999}}


@pytest.mark.parametrize("method, distincts, expected", [
    ("gen_distincts_map", {"a": ["x", "y"], "b": ["z", "w", "v"]}, [
        ["a", "a", "b", "b", "b", "b", "b", "a", "b", "a", "b", "b"],
        ["x", "x", "w", "z", "z", "w", "w", "x", "z", "x", "z", "v"]]),
    ("gen_distincts_multi_map", {"a": [["p", "q"], ["r", "s", "t"]], "b": [["u"], ["v", "w"]]}, [
        ["a", "a", "b", "a", "a", "a", "a", "a", "a", "a", "a", "b"],
        ["p", "p", "u", "q", "q", "q", "q", "p", "q", "p", "q", "u"],
        ["s", "s", "v", "r", "s", "s", "t", "r", "r", "s", "r", "w"]]),
    ("gen_distincts_map_prop", {"a": [("x", 3), ("y", 1)], "b": [("x", 2), ("z", 2)]}, [
        ["a", "b", "b", "a", "a", "b", "a", "a", "b", "b", "a", "b"],
        ["x", "z", "x", "x", "x", "x", "x", "x", "x", "x", "y", "x"]]),
], ids=["map", "multi_map", "map_prop"])
def test_map_family_injected_rng_golden(method, distincts, expected):
    result = getattr(PyCore, method)(size=12, distincts=distincts, rng=np.random.default_rng(11))
    assert _levels(result) == expected


def test_gen_complex_distincts_injected_rng_golden():
    templates = [{"method": "choice", "kwargs": {"distincts": ["A", "B", "C"]}}, _INT_999]
    result = PyCore.gen_complex_distincts(12, pattern="x-x#", replacement="x", templates=templates,
                                          rng=np.random.default_rng(11))
    assert result.to_pylist() == ["A-547#", "A-70#", "C-542#", "B-129#", "B-754#", "B-948#",
                                  "C-979#", "A-621#", "B-868#", "A-368#", "B-145#", "C-511#"]


def test_as_text_renders_native_arrow_arrays_in_the_text_form():
  from datetime import date
  from decimal import Decimal
  from rand_engine.core._py_core import _as_text
  us = pa.timestamp("us", tz="UTC")
  assert _as_text(pa.array([date(2024, 1, 2), None], pa.date32())).to_pylist() == ["2024-01-02", None]
  assert _as_text(pa.array([1704164645 * 10 ** 6, None], us)).to_pylist() == ["2024-01-02T03:04:05Z", None]
  assert _as_text(pa.array([Decimal("12.30"), None], pa.decimal128(10, 2))).to_pylist() == ["12.30", None]
