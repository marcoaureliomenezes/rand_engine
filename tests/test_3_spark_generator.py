"""
Integration tests for SparkGenerator.

Tests the high-level SparkGenerator class in rand_engine/main/spark_generator.py.
These tests validate end-to-end workflow: metadata → DataFrame generation.

Note: PySpark is a test-only dependency.
"""
import datetime

import pandas as pd
import pytest
from rand_engine import DataGenerator
from rand_engine.main.spark_generator import SparkGenerator
from rand_engine.validators.dataset import check_dataset
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from tests.conftest import ARROW_CONF


class TestSparkGeneratorBasic:
    """Test basic SparkGenerator functionality."""
    
    def test_initialization(self, spark_session, spark_functions, spark_metadata_simple):
        """Test SparkGenerator initialization."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        assert generator.spark == spark_session
        assert generator.F == spark_functions
        assert generator.random_spec == spark_metadata_simple
    
    def test_map_methods(self, spark_session, spark_functions, spark_metadata_simple):
        """Test that map_methods returns correct method mapping."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        methods = generator._map_methods()
        
        # Check all expected methods exist
        assert "integer" in methods
        assert "digit_string" in methods
        assert "float" in methods
        assert "normal" in methods
        assert "choice" in methods
        assert "boolean" in methods
        assert "date_text" in methods
        assert "uuid4" in methods
    
    def test_size_method(self, spark_session, spark_functions, spark_metadata_simple):
        """Test size() method sets _size attribute."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        result = generator.size(100)
        
        assert result == generator  # Should return self for chaining
        assert generator._size == 100
    
    def test_get_df_without_size_names_size(self, spark_session, spark_functions, spark_metadata_simple):
        """get_df() without .size(n) raises RandEngineError naming .size(n)."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)

        with pytest.raises(RandEngineError) as error:
            generator.get_df()

        assert str(error.value) == "No size set: call .size(n) with an int or a callable returning one."

    @pytest.mark.parametrize("make", [lambda v: v, lambda v: (lambda: v)], ids=["value", "callable"])
    @pytest.mark.parametrize("bad, message", [
        (-5, "size must be a non-negative integer, got -5"),
        (2.5, "size must be a non-negative integer, got 2.5"),
        ("3", "size must be a non-negative integer, got '3'"),
        (True, "size must be a non-negative integer, got True"),
    ])
    def test_get_df_bad_size_refused(self, spark_session, spark_functions, spark_metadata_simple, bad, message, make):
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple).size(make(bad))

        with pytest.raises(RandEngineError) as error:
            generator.get_df()

        assert str(error.value) == message

    def test_get_df_numpy_integer_size_is_accepted(self, spark_session, spark_functions, spark_metadata_simple):
        import numpy as np
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)

        assert generator.size(np.int64(3)).get_df().count() == 3

    def test_get_df_simple(self, spark_session, spark_functions, spark_metadata_simple):
        """Test get_df() with simple metadata."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        df = generator.size(50).get_df()
        
        # Check row count
        assert df.count() == 50
        
        # Check columns exist
        columns = df.columns
        assert "id" in columns  # From spark.range()
        assert "name" in columns
        assert "score" in columns
        
        # Check data types
        sample = df.limit(1).collect()[0]
        assert isinstance(sample["id"], int)
        assert isinstance(sample["name"], str)
        assert isinstance(sample["score"], float)


class TestSparkGeneratorComplex:
    """Test SparkGenerator with complex metadata."""
    
    def test_get_df_complex(self, spark_session, spark_functions, spark_metadata_complex):
        """Test get_df() with complex metadata covering all types."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_complex)
        
        df = generator.size(100).get_df()
        
        # Check row count
        assert df.count() == 100
        
        # Check all expected columns (id is technical and removed if not in metadata)
        columns = df.columns
        assert "user_id" in columns
        assert "age" in columns
        assert "height_cm" in columns
        assert "is_active" in columns
        assert "category" in columns
        assert "registration_date" in columns
        assert "code" in columns
    
    def test_data_types_complex(self, spark_session, spark_functions, spark_metadata_complex):
        """Test that generated data has correct types."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_complex)
        
        df = generator.size(10).get_df()
        sample = df.limit(1).collect()[0]
        
        # Validate types
        assert isinstance(sample["user_id"], str)  # UUID
        assert isinstance(sample["age"], int)
        assert isinstance(sample["height_cm"], float)
        assert isinstance(sample["is_active"], bool)
        assert isinstance(sample["category"], str)
        assert isinstance(sample["registration_date"], str)
        assert isinstance(sample["code"], str)
    
    def test_data_ranges_complex(self, spark_session, spark_functions, spark_metadata_complex):
        """Test that generated data respects specified ranges."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_complex)
        
        df = generator.size(100).get_df()
        data = df.collect()
        
        # Check age range
        ages = [row["age"] for row in data]
        assert all(18 <= age <= 80 for age in ages)
        
        # Check category values
        categories = [row["category"] for row in data]
        assert all(cat in ["A", "B", "C", "D", "E"] for cat in categories)
        
        # Check code length (zint)
        codes = [row["code"] for row in data]
        assert all(len(code) == 8 for code in codes)


class TestSparkGeneratorAllTypes:
    """Test SparkGenerator with all supported generation types."""
    
    def test_all_generation_methods(self, spark_session, spark_functions, spark_metadata_all_types):
        """Test that all generation methods work together."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_all_types)
        
        df = generator.size(50).get_df()
        
        # Should generate successfully
        assert df.count() == 50
        
        # Check all columns exist
        columns = df.columns
        assert "int_col" in columns
        assert "float_col" in columns
        assert "normal_col" in columns
        assert "uuid_col" in columns
        assert "zint_col" in columns
        assert "distinct_col" in columns
        assert "bool_col" in columns
        assert "date_col" in columns
    
    def test_all_types_data_validity(self, spark_session, spark_functions, spark_metadata_all_types):
        """Test that all generated data is valid."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_all_types)
        
        df = generator.size(20).get_df()
        data = df.collect()
        
        for row in data:
            # Numeric
            assert isinstance(row["int_col"], int)
            assert 0 <= row["int_col"] <= 1000
            assert isinstance(row["float_col"], float)
            assert 0.0 <= row["float_col"] <= 100.0
            
            # Identifiers
            assert isinstance(row["uuid_col"], str)
            assert len(row["uuid_col"]) == 36
            assert isinstance(row["zint_col"], str)
            assert len(row["zint_col"]) == 10
            
            # Selection
            assert row["distinct_col"] in ["Option1", "Option2", "Option3"]
            assert isinstance(row["bool_col"], bool)
            
            # Temporal
            assert isinstance(row["date_col"], str)


def _epoch_seconds(value, date_format):
    return int(value)


def _formatted_seconds(value, date_format):
    return (datetime.datetime.strptime(value, date_format) - datetime.datetime(1970, 1, 1)) // datetime.timedelta(seconds=1)


@pytest.mark.parametrize("method,start,end,date_format,low,high,decode", [
    ("epoch_seconds", "2020-01-01", "2021-01-01", "%d/%m/%Y", 1577836800, 1609459200, _epoch_seconds),
    ("date_text", "2020-01-01", "2021-01-01", "%d/%m/%Y", 1577836800, 1609459200, _formatted_seconds),
    ("epoch_seconds", "0999-12-31", "1000-06-30", "%d/%m/%Y", -30610310400, -30594672000, _epoch_seconds),
    ("date_text", "0999-12-31", "1000-06-30", "%d/%m/%Y", -30610310400, -30594672000, _formatted_seconds),
    ("epoch_seconds", "0999-12-31", "1000-06-30", "%Y-%m-%d", -30610310400, -30594672000, _epoch_seconds),
    ("date_text", "0999-12-31", "1000-06-30", "%Y-%m-%d", -30610310400, -30594672000, _formatted_seconds),
    ("epoch_seconds", "2020-01-01 UTC", "2021-01-01 UTC", "%Y-%m-%d %Z", 1577836800, 1609459200, _epoch_seconds),
    ("epoch_seconds", "2020-01-01", "2021-01-01", "%m/%d", 1577836800, 1609459200, _epoch_seconds),
    ("epoch_seconds", "1950-01-01", "2050-01-01", "%d/%m/%y", -631152000, 2524608000, _epoch_seconds),
    ("date_text", "2020-01-01", "2020-01-02", "%H:%M", -2208988800, -2208902400, _formatted_seconds),
])
def test_spark_date_bounds_generate_within_the_numpy_bounds(spark_session, spark_functions, method, start, end, date_format, low, high, decode):
    """Spark and NumPy generate inside the literal epoch span their date bounds denote, in any date_format."""
    spec = {"d": {"method": method, "start": start, "end": end, "date_format": date_format}}

    expected = [decode(v, date_format) for v in DataGenerator(spec, seed=1).size(200).get_df()["d"]]
    actual = [decode(r["d"], date_format) for r in SparkGenerator(spark_session, spark_functions, spec).size(200).get_df().collect()]

    assert len(actual) == 200 and len(set(actual)) > 1
    assert all(low <= v < high for v in expected) and all(low <= v < high for v in actual)


@pytest.fixture
def session_time_zone(spark_session):
    """The shared Spark session, its time zone restored to the value found on entry."""
    before = spark_session.conf.get("spark.sql.session.timeZone")
    yield spark_session
    spark_session.conf.set("spark.sql.session.timeZone", before)


@pytest.mark.parametrize("zone", ["UTC", "America/Sao_Paulo"])
@pytest.mark.parametrize("start,end,low_sec,high_sec", [
    ("2020-01-01", "2020-03-01", 1577836800, 1583020800),
    ("1969-12-01", "1970-01-10", -2678400, 777600),
])
def test_spark_date_and_timestamp_types_and_ranges_hold_under_two_session_time_zones(session_time_zone, spark_functions, zone, start, end, low_sec, high_sec):
    """`date` is DateType and `timestamp` TimestampType; read as epoch seconds and day numbers, every value lies in [start, end) whatever the session zone."""
    from pyspark.sql.types import DateType, TimestampType
    session_time_zone.conf.set("spark.sql.session.timeZone", zone)
    spec = {"d": {"method": "date", "start": start, "end": end}, "t": {"method": "timestamp", "start": start, "end": end}}

    df = SparkGenerator(session_time_zone, spark_functions, spec).size(2000).get_df()
    rows = df.selectExpr("unix_date(d) as day", "cast(t as long) as sec").collect()

    assert [type(f.dataType) for f in df.schema.fields] == [DateType, TimestampType]
    assert all(low_sec // 86400 <= r["day"] < high_sec // 86400 for r in rows)
    assert all(low_sec <= r["sec"] < high_sec for r in rows)
    assert len({r["day"] for r in rows}) > 1 and len({r["sec"] for r in rows}) > 1


@pytest.mark.parametrize("min_,max_,scale,precision,low,high", [
    (-5, 5, 0, 1, -5, 5),
    (-0.02, 0.03, 2, 2, -2, 3),
    (-1.25, 3.5, 2, 3, -125, 350),
    (10**18 - 1000, 10**18 - 1, 0, 18, 10**18 - 1000, 10**18 - 1),
    (-(10**18 - 1), -(10**18 - 1000), 0, 18, -(10**18 - 1), -(10**18 - 1000)),
])
def test_spark_decimal_type_and_values_lie_on_the_lattice(spark_session, spark_functions, min_, max_, scale, precision, low, high):
    """`decimal` is DecimalType(precision, scale); every value times 10**scale is an integer within the lattice bounds, and a small lattice reaches both ends."""
    from pyspark.sql.types import DecimalType
    spec = {"d": {"method": "decimal", "min": min_, "max": max_, "scale": scale}}

    df = SparkGenerator(spark_session, spark_functions, spec).size(3000).get_df()
    ks = [r["d"] * 10 ** scale for r in df.collect()]

    assert df.schema["d"].dataType == DecimalType(precision, scale)
    assert all(k == k.to_integral_value() and low <= k <= high for k in ks)
    assert len(set(ks)) >= min(high - low + 1, 200)
    if high - low <= 10:
        assert {int(k) for k in ks} == set(range(low, high + 1))


class TestSparkGeneratorDifferentSizes:
    """Test SparkGenerator with different dataset sizes."""
    
    @pytest.mark.parametrize("size", [1, 10, 100, 1000])
    def test_different_sizes(self, spark_session, spark_functions, spark_metadata_simple, size):
        """Test generation with various sizes."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        df = generator.size(size).get_df()
        
        assert df.count() == size
    
    def test_large_dataset(self, spark_session, spark_functions, spark_metadata_simple):
        """Test generation with large dataset."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        df = generator.size(1000).get_df()
        
        assert df.count() == 1000
        
        # Verify data distribution
        name_counts = df.groupBy("name").count().collect()
        assert len(name_counts) > 1  # Should have variety


class TestSparkGeneratorChaining:
    """Test method chaining in SparkGenerator."""
    
    def test_fluent_api(self, spark_session, spark_functions, spark_metadata_simple):
        """Test fluent API with method chaining."""
        df = (
            SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
            .size(25)
            .get_df()
        )
        
        assert df.count() == 25
    
    def test_multiple_generations(self, spark_session, spark_functions, spark_metadata_simple):
        """Test that generator can be reused for multiple generations."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        df1 = generator.size(50).get_df()
        df2 = generator.size(100).get_df()
        
        assert df1.count() == 50
        assert df2.count() == 100


class TestSparkGeneratorStatistics:
    """Test statistical properties of generated data."""
    
    def test_normal_distribution_statistics(self, spark_session, spark_functions):
        """Test that normal generates proper normal distribution."""
        metadata = {
            "value": {
                "method": "normal",
                "mean": 100.0, "std": 15.0, "decimals": 2
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(10000).get_df()
        
        # Calculate statistics
        from pyspark.sql import functions as F
        stats = df.agg(
            F.mean("value").alias("mean"),
            F.std("value").alias("std")
        ).collect()[0]
        
        # Check within tolerance (10% for mean, 20% for std)
        assert abs(stats["mean"] - 100.0) < 10.0
        assert abs(stats["std"] - 15.0) < 5.0
    
    def test_boolean_probability(self, spark_session, spark_functions):
        """Test that boolean generation respects probability."""
        metadata = {
            "flag": {
                "method": "boolean",
                "true_rate": 0.7
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(10000).get_df()
        
        # Calculate true ratio
        from pyspark.sql import functions as F
        true_count = df.filter(F.col("flag") == True).count()
        true_ratio = true_count / 10000
        
        # Should be approximately 70% (within 5% tolerance)
        assert 0.65 < true_ratio < 0.75
    
    def test_distinct_distribution(self, spark_session, spark_functions):
        """Test that choice columns are evenly distributed."""
        metadata = {
            "category": {
                "method": "choice",
                "values": ["A", "B", "C", "D", "E"]
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(10000).get_df()
        
        # Count each category
        counts = df.groupBy("category").count().collect()
        
        # Should have all 5 categories
        assert len(counts) == 5
        
        # Each category should have roughly 20% (within 5% tolerance)
        for row in counts:
            ratio = row["count"] / 10000
            assert 0.15 < ratio < 0.25


class TestSparkGeneratorEdgeCases:
    """Test edge cases and error handling."""
    
    def test_empty_metadata(self, spark_session, spark_functions):
        """Test with empty metadata should raise SpecValidationError."""
        from rand_engine.validators.exceptions import SpecValidationError
        
        # Empty metadata should fail validation
        with pytest.raises(SpecValidationError) as exc_info:
            SparkGenerator(spark_session, spark_functions, {})
        
        assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [("empty_spec", "")]
    
    def test_single_column_metadata(self, spark_session, spark_functions):
        """Test with single column metadata."""
        metadata = {
            "value": {
                "method": "integer",
                "min": 1, "max": 100
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(20).get_df()
        
        # Technical 'id' column is removed when not in metadata
        assert "value" in df.columns
        assert df.count() == 20
        assert len(df.columns) == 1  # Only 'value' column
    
    def test_zero_size(self, spark_session, spark_functions, spark_metadata_simple):
        """Test generation with size 0."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_simple)
        
        df = generator.size(0).get_df()
        
        assert df.count() == 0
    
    def test_invalid_method_name(self, spark_session, spark_functions):
        """Test with invalid method name should raise SpecValidationError during init."""
        from rand_engine.validators.exceptions import SpecValidationError
        
        metadata = {
            "value": {
                "method": "invalid_method"
            }
        }
        
        # Validation catches invalid method during initialization
        with pytest.raises(SpecValidationError) as exc_info:
            generator = SparkGenerator(spark_session, spark_functions, metadata)
        
        assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [("unknown_method", "value.method")]


class TestSparkGeneratorDataQuality:
    """Test data quality aspects."""
    
    def test_no_nulls_generated(self, spark_session, spark_functions, spark_metadata_all_types):
        """Test that no null values are generated."""
        generator = SparkGenerator(spark_session, spark_functions, spark_metadata_all_types)
        
        df = generator.size(50).get_df()
        
        # Check for nulls in each column
        from pyspark.sql import functions as F
        for col in df.columns:
            null_count = df.filter(F.col(col).isNull()).count()
            assert null_count == 0, f"Column {col} has {null_count} nulls"
    
    def test_uuid_uniqueness(self, spark_session, spark_functions):
        """Test that UUIDs are unique."""
        metadata = {
            "uuid": {
                "method": "uuid4"
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(1000).get_df()
        
        # Count distinct UUIDs
        distinct_count = df.select("uuid").distinct().count()
        
        # All should be unique
        assert distinct_count == 1000
    
    def test_int_zfilled_format_consistency(self, spark_session, spark_functions):
        """Test that digit_string maintains consistent format."""
        metadata = {
            "code": {
                "method": "digit_string",
                "length": 6
            }
        }
        
        generator = SparkGenerator(spark_session, spark_functions, metadata)
        df = generator.size(100).get_df()
        
        codes = df.select("code").collect()
        
        # All should be 6 characters
        for row in codes:
            assert len(row["code"]) == 6
            # All should be numeric strings
            assert row["code"].isdigit()


class TestSparkIntegerWidthRefusedAtConstruction:
    def test_max_2_53_raises_collected_spec_error(self, spark_session, spark_functions):
        from rand_engine.validators.exceptions import SpecValidationError

        metadata = {"value": {"method": "integer", "min": 0, "max": 2**53, "int_type": "int64"}}
        with pytest.raises(SpecValidationError) as exc_info:
            SparkGenerator(spark_session, spark_functions, metadata)
        assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [("out_of_domain", "value.max")]


class TestIntegerDefaultsToInt32:
    def test_spark_type_follows_int_type(self, spark_session, spark_functions):
        from pyspark.sql.types import IntegerType, LongType

        metadata = {"a": {"method": "integer", "min": 0, "max": 9}, "b": {"method": "integer", "min": 0, "max": 9, "int_type": "int64"}}
        schema = SparkGenerator(spark_session, spark_functions, metadata).size(5).get_df().schema
        assert (schema["a"].dataType, schema["b"].dataType) == (IntegerType(), LongType())

    def test_numpy_stays_int32(self):
        df = DataGenerator({"a": {"method": "integer", "min": 0, "max": 9}}).size(5).get_df()
        assert str(df["a"].dtype) == "int32"


class TestSparkIntegerWidthExactly2Pow53:
    def test_values_stay_within_bounds(self, spark_session, spark_functions):
        metadata = {"value": {"method": "integer", "min": 0, "max": 2**53 - 1, "int_type": "int64"}}
        df = SparkGenerator(spark_session, spark_functions, metadata).size(200).get_df()
        values = [row["value"] for row in df.collect()]
        assert (len(values), min(values) >= 0, max(values) <= 2**53 - 1) == (200, True, True)


def _key_parity_dataset():
    return {
        "tables": {
            "parents": {
                "rows": 9,
                "columns": {
                    "uniform": {"method": "pk", "style": "sequence", "start": 700, "step": 5},
                    "skewed": {"method": "pk", "style": "permuted", "domain": 9, "start": 900, "key": 2, "format": "P-{:04d}"},
                    "eligible": {"method": "pk", "style": "sequence", "start": 4, "step": 2},
                },
            },
            "children": {
                "rows": 12,
                "columns": {
                    "id": {"method": "pk", "style": "sequence", "start": 41, "step": 3},
                    "kind": {"method": "choice", "values": ["account"]},
                    "__rand_engine_source_index": {"method": "pk", "style": "sequence", "start": -20, "step": 2},
                    "permuted_id": {"method": "pk", "style": "permuted", "domain": 64, "start": 1000, "key": 9},
                    "formatted_id": {"method": "pk", "style": "sequence", "start": 12, "step": 2, "format": "ORD-{:04d}"},
                    "uniform_parent": {"method": "fk", "references": "parents.uniform"},
                    "skewed_parent": {"method": "fk", "references": "parents.skewed", "skew": 1.2},
                    "eligible_parent": {
                        "method": "fk",
                        "references": "parents.eligible",
                        "born_before": {"parent_start": 0, "parent_rate": 1, "child_start": 0, "child_rate": 2},
                    },
                },
            },
        },
    }


@pytest.mark.parametrize("partitions", [2, 3])
def test_spark_key_vectors_match_pandas_across_noncontiguous_partition_batches(
    spark_session, spark_functions, monkeypatch, partitions
):
    """Keys use source indexes rather than a partition-local Arrow batch offset."""
    doc = _key_parity_dataset()
    spec = doc["tables"]["children"]["columns"]
    expected = DataGenerator.from_dataset(doc, "children", seed=123).get_df().to_dict("records")
    range_ = spark_session.range

    def repartitioned_range(size):
        return range_(size).repartition(
            partitions,
            spark_functions.pmod(spark_functions.col("id"), spark_functions.lit(partitions)),
        )

    monkeypatch.setattr(spark_session, "range", repartitioned_range)
    dataframe = SparkGenerator.from_dataset(spark_session, spark_functions, doc, "children", seed=123).get_df()

    assert dataframe.columns == list(spec)
    assert "__rand_engine_source_index" in dataframe.columns
    assert dataframe.orderBy("id").toPandas().to_dict("records") == expected


FK_RECORDS = [
    ("out_of_domain", "tables.parents.rows"),
    ("out_of_domain", "tables.parents.columns.parent.style"),
    ("wrong_type", "tables.children.columns.parent_id.born_before.child_rate"),
]


@pytest.mark.parametrize(
    ("ordinary_column", "expected"),
    [
        (None, FK_RECORDS),
        ({"method": "integer", "min": 1}, FK_RECORDS + [("missing_param", "tables.children.columns.age.max")]),
    ],
)
def test_spark_key_validation_reuses_the_pandas_key_semantics(
    spark_session, spark_functions, ordinary_column, expected
):
    """Malformed key and ordinary columns report every issue before Spark runs, as the NumPy engine does."""
    doc = {
        "tables": {
            "parents": {"rows": 0, "columns": {"parent": {"method": "pk", "style": "not-a-style"}}},
            "children": {
                "rows": 1,
                "columns": {
                    "parent_id": {
                        "method": "fk",
                        "references": "parents.parent",
                        "born_before": {"parent_start": 0, "parent_rate": 1, "child_start": 0, "child_rate": False},
                    },
                },
            },
        },
    }
    if ordinary_column is not None:
        doc["tables"]["children"]["columns"]["age"] = ordinary_column

    with pytest.raises(SpecValidationError) as exc_info:
        SparkGenerator.from_dataset(spark_session, spark_functions, doc, "children", seed=123)

    assert [(e["code"], e["path"]) for e in check_dataset(doc, "numpy")] == expected
    assert [(e["code"], e["path"]) for e in exc_info.value.errors] == expected


def test_spark_key_validation_keeps_the_existing_top_level_shape_error(spark_session, spark_functions):
    """Selecting key columns never bypasses full Spark RandSpec intake validation."""
    with pytest.raises(SpecValidationError) as exc_info:
        SparkGenerator(spark_session, spark_functions, ["not", "a", "RandSpec"], seed=123)
    assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [("not_a_dict", "")]


@pytest.mark.parametrize(
    ("column", "expected"),
    [
        ({"method": "pk", "args": [1]}, ("renamed", "account_id.args")),
        ({"method": "pk", "null_rate": 0.25}, ("unknown_param", "account_id.null_rate")),
    ],
)
def test_spark_key_validation_reports_each_generic_key_problem_once(
    spark_session, spark_functions, column, expected
):
    """A generic key error has one record from Spark validation."""
    with pytest.raises(SpecValidationError) as exc_info:
        SparkGenerator(spark_session, spark_functions, {"account_id": column}, seed=123)

    assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [expected]


def test_spark_key_zero_size_keeps_the_requested_schema(spark_session, spark_functions):
    """A zero-row key frame is valid and does not expose an implementation index."""
    spec = {"account_id": {"method": "pk", "start": 9, "step": 4}}

    dataframe = SparkGenerator(spark_session, spark_functions, spec, seed=123).size(0).get_df()

    assert dataframe.columns == ["account_id"]
    assert dataframe.count() == 0


def _late_parent_dataset(rows):
    return {
        "tables": {
            "parents": {"rows": 3, "columns": {"parent": {"method": "pk", "start": 1}}},
            "children": {
                "rows": rows,
                "columns": {
                    "parent_id": {
                        "method": "fk",
                        "references": "parents.parent",
                        "born_before": {"parent_start": 10, "parent_rate": 1, "child_start": 0, "child_rate": 1},
                    },
                },
            },
        },
    }


def test_spark_zero_eligible_foreign_key_raises_the_declared_driver_error(spark_session, spark_functions):
    """A known empty eligibility range fails with its FK column before executor wrapping."""
    generator = SparkGenerator.from_dataset(spark_session, spark_functions, _late_parent_dataset(1), "children", seed=123)

    with pytest.raises(RandEngineError) as error:
        generator.get_df()

    assert str(error.value) == "fk column 'parent_id' has a child with no eligible parent"


def test_spark_seed_only_extends_key_generation(spark_session, spark_functions):
    """An explicit key seed leaves the existing native ordinary path usable."""
    spec = {"age": {"method": "integer", "min": 18, "max": 80}}

    values = SparkGenerator(spark_session, spark_functions, spec, seed=123).size(20).get_df().toPandas()["age"]

    assert values.between(18, 80).all()


NULLED_TEXT_SPEC = {
    "name": {"method": "choice", "values": ["a", "b"], "null_rate": 0.5},
}


@pytest.fixture
def arrow_conf(arrow_conf_restored):
    """Toggle Spark's Arrow option for one test; the restore is conftest's."""
    return lambda on: arrow_conf_restored.conf.set(ARROW_CONF, "true" if on else "false")


def test_spark_arrow_on_converts_pd_na_text_to_sql_nulls(spark_session, arrow_conf):
    """Arrow path: pd.NA in a generated text column becomes SQL NULL in a string column."""
    arrow_conf(True)
    pdf = DataGenerator(NULLED_TEXT_SPEC, seed=1).size(200).get_df()
    assert pdf["name"].isna().any()

    sdf = spark_session.createDataFrame(pdf)

    assert sdf.dtypes == [("name", "string")]
    assert sdf.filter("name IS NULL").count() == int(pdf["name"].isna().sum())
    assert {r["name"] for r in sdf.collect()} == {"a", "b", None}


def test_spark_arrow_off_converts_text_without_nulls(spark_session, arrow_conf):
    """Arrow off: a frame with no text nulls converts as before Arrow text."""
    arrow_conf(False)
    spec = {"name": {"method": "choice", "values": ["a", "b"]}}
    pdf = DataGenerator(spec, seed=1).size(50).get_df()

    sdf = spark_session.createDataFrame(pdf)

    assert sdf.dtypes == [("name", "string")]
    assert {r["name"] for r in sdf.collect()} == {"a", "b"}


def test_spark_arrow_off_pd_na_text_raises_cannot_merge_type(spark_session, arrow_conf):
    """Arrow off: pd.NA text nulls fail schema inference; the docs name this error."""
    from pyspark.errors import PySparkTypeError

    arrow_conf(False)
    pdf = DataGenerator(NULLED_TEXT_SPEC, seed=1).size(200).get_df()

    with pytest.raises(PySparkTypeError, match=r"CANNOT_MERGE_TYPE.*StringType.*StructType"):
        spark_session.createDataFrame(pdf)


def _pool_column(spark_session, spark_functions, pool, name="c"):
    spec = {name: {"method": "choice", "values": pool}}
    df = SparkGenerator(spark_session, spark_functions, spec).size(400).get_df()
    return df.dtypes, {repr(row[name]) for row in df.collect()}


@pytest.mark.parametrize("pool, dtype, expected", [
    ([1, 2.5], "double", {"1.0", "2.5"}),
    ([1, "x"], "string", {"'1'", "'x'"}),
    ([True, "x"], "string", {"'true'", "'x'"}),
    (["x", 1, 2.5], "string", {"'x'", "'1'", "'2.5'"}),
], ids=["int-and-float", "int-and-text", "bool-and-text", "text-then-numbers"])
def test_spark_generates_mixed_type_pools_as_on_0_8_1(spark_session, spark_functions, pool, dtype, expected):
    """The pools the docs name; repr tells 1 from 1.0 and '1' from 1, dtypes is Spark's own type."""
    dtypes, values = _pool_column(spark_session, spark_functions, pool)
    assert dtypes == [("c", dtype)]
    assert values == expected


@pytest.mark.parametrize("arrow, expected", [
    (True, {"1.0", "2.0", "None"}),
    (False, {"1.0", "2.0", "nan"}),
], ids=["arrow-on-null", "arrow-off-nan"])
def test_spark_int_pool_with_none_is_double_with_each_arrow_setting_result(spark_session, spark_functions, arrow_conf, arrow, expected):
    """pandas turns [1, 2, None] into float64 NaN; Arrow on reads NaN as null, Arrow off keeps NaN."""
    arrow_conf(arrow)
    dtypes, values = _pool_column(spark_session, spark_functions, [1, 2, None])
    assert dtypes == [("c", "double")]
    assert values == expected


@pytest.mark.parametrize("pool", [
    [[1, 2], 3],
    [None],
    [1, True],
    [1, 2.5, "x"],
    ["x", datetime.date(2020, 1, 1)],
    ["x", datetime.datetime(2020, 1, 1)],
    ["x", b"y"],
    [2**70, 1],
], ids=["container", "no-inferable-value", "bool-after-int", "two-kinds-before-text", "date-beside-text", "timestamp-beside-text", "binary-beside-text", "beyond-int64"])
def test_spark_refuses_unwritable_pool_at_construction_naming_the_column(spark_session, spark_functions, pool):
    spec = {"pool_col": {"method": "choice", "values": pool}}
    with pytest.raises(SpecValidationError) as exc_info:
        SparkGenerator(spark_session, spark_functions, spec)
    assert [(e["code"], e["path"]) for e in exc_info.value.errors] == [("out_of_domain", "pool_col.values")]


@pytest.mark.parametrize("infer_string", [False, True], ids=["infer-string-off", "infer-string-on"])
def test_spark_text_pool_keeps_none_as_null_with_and_without_string_inference(spark_session, spark_functions, infer_string):
    with pd.option_context("future.infer_string", infer_string):
        dtypes, values = _pool_column(spark_session, spark_functions, ["x", "y", None])
    assert dtypes == [("c", "string")]
    assert values == {"'x'", "'y'", "None"}


def _dataset(customers=1000, orders=5000):
    return {
        "tables": {
            "customers": {"rows": customers, "columns": {"customer_id": {"method": "pk", "start": 1}}},
            "orders": {
                "rows": orders,
                "columns": {
                    "order_id": {"method": "pk"},
                    "customer_id": {"method": "fk", "references": "customers.customer_id"},
                },
            },
        },
    }


def _spark_dataset(spark_session, spark_functions, table, seed):
    return SparkGenerator.from_dataset(spark_session, spark_functions, _dataset(), table, seed=seed)


@pytest.mark.parametrize("seed", [1, None])
def test_spark_dataset_fks_have_no_orphan(spark_session, spark_functions, seed):
    """Every order fk is a customer key and each table yields exactly its declared rows."""
    customers = _spark_dataset(spark_session, spark_functions, "customers", seed).get_df().toPandas()
    orders = _spark_dataset(spark_session, spark_functions, "orders", seed).get_df().toPandas()

    assert len(customers) == 1000
    assert len(orders) == 5000
    assert set(orders["customer_id"]) <= set(customers["customer_id"])


@pytest.mark.parametrize("partitions", [1, 4])
def test_spark_dataset_keys_match_numpy_for_each_partition_count(
    spark_session, spark_functions, monkeypatch, partitions
):
    """Spark and NumPy `from_dataset` give the same key columns for one document, table and seed."""
    doc = _dataset(customers=40, orders=100)
    expected = DataGenerator.from_dataset(doc, "orders", seed=7).get_df()
    range_ = spark_session.range
    monkeypatch.setattr(spark_session, "range", lambda size: range_(size).repartition(partitions))

    actual = SparkGenerator.from_dataset(spark_session, spark_functions, doc, "orders", seed=7).get_df().toPandas()

    columns = ["order_id", "customer_id"]
    assert actual[columns].sort_values("order_id").reset_index(drop=True).equals(
        expected[columns].sort_values("order_id").reset_index(drop=True)
    )


@pytest.mark.parametrize("table", ["customers", "orders"])
def test_spark_dataset_size_is_refused_for_parent_and_child(spark_session, spark_functions, table):
    """A `from_dataset` table has its declared rows; `size(n)` raises on a referenced parent and on a child."""
    generator = _spark_dataset(spark_session, spark_functions, table, 1)

    with pytest.raises(RandEngineError, match="from_dataset"):
        generator.size(10)


def test_spark_dataset_refusals_raise_before_any_row(spark_session, spark_functions):
    """A refused document raises SpecValidationError; a table the document lacks raises RandEngineError."""
    bad = _dataset()
    bad["tables"]["orders"]["columns"]["customer_id"]["references"] = "customers.missing"

    with pytest.raises(SpecValidationError):
        SparkGenerator.from_dataset(spark_session, spark_functions, bad, "orders", seed=1)
    with pytest.raises(RandEngineError):
        SparkGenerator.from_dataset(spark_session, spark_functions, _dataset(), "nope", seed=1)


def test_spark_from_dataset_refuses_null_rate_on_an_fk_and_the_fix_builds_on_the_numpy_generator(spark_session, spark_functions):
    doc = _dataset()
    doc["tables"]["orders"]["columns"]["customer_id"]["null_rate"] = 0.2

    with pytest.raises(SpecValidationError) as exc_info:
        SparkGenerator.from_dataset(spark_session, spark_functions, doc, "orders", seed=1)

    [record] = exc_info.value.errors
    assert (record["code"], record["path"]) == ("unknown_param", "tables.orders.columns.customer_id.null_rate")
    assert "DataGenerator.from_dataset" in record["fix"]
    assert len(DataGenerator.from_dataset(doc, "orders", seed=1).get_df()) == 5000
