import fractions
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from rand_engine import DataGenerator
from tests.conftest import natural_datetime_unit
from rand_engine.file_handlers._writer_batch import FileBatchWriter
from rand_engine.validators.exceptions import RandEngineError


EMPTY_SPEC = {
    "small": {
        "method": "integer",
        "min": 0, "max": 9, "int_type": "int8",
        "null_rate": 1,
    },
    "missing": {"method": "constant", "value": None},
    "label": {"method": "constant", "value": "x"},
}

ARROW_SCHEMA = pa.schema(
    [
        pa.field("small", pa.int8(), nullable=True),
        pa.field("missing", pa.null(), nullable=True),
        pa.field("label", pa.string(), nullable=True),
    ]
)


class _ObservedRng:
    def __init__(self, rng, requests):
        self._rng = rng
        self._requests = requests

    def __getattr__(self, name):
        value = getattr(self._rng, name)
        if not callable(value):
            return value

        def observe(*args, **kwargs):
            self._requests.append(name)
            return value(*args, **kwargs)

        return observe


def _observe_numpy_requests(monkeypatch):
    requests = []
    default_rng = np.random.default_rng

    def observed_default_rng(seed=None):
        return _ObservedRng(default_rng(seed), requests)

    monkeypatch.setattr(np.random, "default_rng", observed_default_rng)
    return requests


def _save_error(writer, path):
    try:
        writer.save(str(path))
    except Exception as error:
        return error
    return None


def _outputs(path, count):
    if count == 1:
        return sorted(path.parent.glob(f"{path.name}.*"))
    return sorted(path.glob("part_*")) if path.exists() else []


def _read_empty_output(format_type, path):
    if format_type == "csv":
        frame = pd.read_csv(path)
        return (
            len(frame),
            tuple(frame.columns),
            path.read_bytes(),
        )
    if format_type == "json":
        records = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        return len(records), tuple(records)

    parquet = pq.ParquetFile(path)
    frame = pd.read_parquet(path)
    schema = parquet.schema_arrow.remove_metadata()
    return (
        parquet.metadata.num_rows,
        len(frame),
        tuple(frame.columns),
        schema,
        tuple(field.nullable for field in schema),
    )


def _parquet_result(writer, path):
    error = _save_error(writer, path)
    output = path.with_suffix(".parquet")
    if error is not None or not output.exists():
        return type(error) if error else None, None, None
    table = pq.read_table(output)
    return None, table.schema.remove_metadata(), table.to_pydict()


def _expected_readback(format_type):
    if format_type == "csv":
        return (0, ("small", "missing", "label"), b'"small","missing","label"\n')
    if format_type == "json":
        return 0, ()
    return (
        0,
        0,
        ("small", "missing", "label"),
        ARROW_SCHEMA,
        (True, True, True),
    )


def _null_constant_spec(value):
    return {
        "value": {
            "method": "constant",
            "value": value,
            "null_rate": 1,
        }
    }


@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
@pytest.mark.parametrize("file_count", [1, 3])
def test_determinate_empty_saves_repeat_with_typed_files_and_no_rng(
    tmp_path, monkeypatch, format_type, file_count
):
    requests = _observe_numpy_requests(monkeypatch)
    writer = DataGenerator(EMPTY_SPEC, seed=7).size(0).write.format(format_type)
    requests.clear()
    if file_count > 1:
        writer.option("numFiles", file_count)

    saves = []
    for repetition in ("first", "second"):
        path = tmp_path / f"{format_type}-{file_count}-{repetition}"
        error = _save_error(writer, path)
        outputs = _outputs(path, file_count)
        saves.append(
            (
                type(error) if error else None,
                len(outputs),
                tuple(_read_empty_output(format_type, output) for output in outputs),
            )
        )

    expected_output = _expected_readback(format_type)
    assert (saves, requests) == (
        [
            (None, file_count, (expected_output,) * file_count),
            (None, file_count, (expected_output,) * file_count),
        ],
        [],
    )


def test_indeterminate_empty_transform_preserves_destination_without_calls(
    tmp_path, monkeypatch
):
    path = tmp_path / "existing.parquet"
    DataGenerator(
        {"value": {"method": "constant", "value": "original"}}
    ).size(1).write.format("parquet").save(str(path))
    before = path.read_bytes()
    transform_calls = []

    def arbitrary_transform(frame):
        transform_calls.append(len(frame))
        return frame.rename(columns={"small": "unknown"})

    indeterminate_spec = {
        "small": {
            "method": "integer",
            "min": 0, "max": 9, "int_type": "int8",
        },
        "label": {"method": "constant", "value": "x"},
    }
    requests = _observe_numpy_requests(monkeypatch)
    writer = (
        DataGenerator(indeterminate_spec, seed=11)
        .size(0)
        .transformers([arbitrary_transform])
        .write.format("parquet")
        .mode("overwrite")
    )
    requests.clear()
    error = _save_error(writer, path)

    assert (
        type(error),
        "schema" in str(error).lower() or "indeterminate" in str(error).lower(),
        transform_calls,
        requests,
        path.read_bytes() == before,
    ) == (RandEngineError, True, [], [], True)


@pytest.mark.parametrize(
    "value, expected_type",
    [
        (datetime(2024, 1, 1, 12, 30), pa.timestamp(natural_datetime_unit())),
        (
            datetime(2024, 1, 1, 12, 30, tzinfo=timezone.utc),
            pa.timestamp(natural_datetime_unit(), tz="UTC"),
        ),
        (datetime(3000, 1, 1), pa.timestamp("us")),
    ],
    ids=["naive", "utc-aware", "outside-nanosecond-range"],
)
def test_constant_datetime_empty_parquet_keeps_nonempty_timestamp_carrier(
    tmp_path, monkeypatch, value, expected_type
):
    spec = {"event_at": {"method": "constant", "value": value}}
    populated = _parquet_result(
        DataGenerator(spec, seed=41).size(1).write.format("parquet"),
        tmp_path / "populated",
    )
    requests = _observe_numpy_requests(monkeypatch)
    empty = _parquet_result(
        DataGenerator(spec, seed=41).size(0).write.format("parquet"),
        tmp_path / "empty",
    )
    expected_schema = pa.schema([pa.field("event_at", expected_type)])

    assert (populated, empty, requests) == (
        (None, expected_schema, {"event_at": [value]}),
        (None, expected_schema, {"event_at": []}),
        [],
    )


@pytest.mark.parametrize(
    "value",
    [datetime(2024, 1, 1, 12, 30), datetime(2024, 1, 1, 12, 30, tzinfo=timezone.utc)],
    ids=["naive", "utc-aware"],
)
def test_constant_datetime_empty_type_equals_populated_type(tmp_path, value):
    spec = {"event_at": {"method": "constant", "value": value}}
    types = [
        _parquet_result(
            DataGenerator(spec, seed=41).size(size).write.format("parquet"),
            tmp_path / f"size{size}",
        )[1].field("event_at").type
        for size in (4, 0)
    ]

    assert types[1] == types[0]


def test_constant_string_all_null_parquet_retains_declared_logical_type(tmp_path):
    spec = {
        "label": {
            "method": "constant",
            "value": "declared",
            "null_rate": 1,
        }
    }

    result = _parquet_result(
        DataGenerator(spec, seed=1).size(3).write.format("parquet"),
        tmp_path / "all-null",
    )

    assert result == (
        None,
        pa.schema([pa.field("label", pa.string())]),
        {"label": [None, None, None]},
    )


def test_callable_all_null_parquet_uses_the_generated_batch_string_carrier(tmp_path):
    calls = []

    def changing_spec():
        calls.append(len(calls) + 1)
        value = "current-batch" if len(calls) <= 2 else 7
        return _null_constant_spec(value)

    result = _parquet_result(
        DataGenerator(changing_spec, seed=5).size(2).write.format("parquet"),
        tmp_path / "callable-string",
    )

    assert (result, calls) == (
        (
            None,
            pa.schema([pa.field("value", pa.string())]),
            {"value": [None, None]},
        ),
        [1, 2],
    )


def test_later_transformed_all_null_batch_reuses_concrete_carrier(tmp_path):
    transform_calls = []

    def null_second_batch(frame):
        transform_calls.append(len(frame))
        if len(transform_calls) == 2:
            return frame.assign(value=None)
        return frame

    result = _parquet_result(
        DataGenerator(
            {"value": {"method": "constant", "value": "declared"}},
            seed=23,
        )
        .size(4)
        .transformers([null_second_batch])
        .write.format("parquet")
        .option("maxRowsPerBatch", 2),
        tmp_path / "transformed-later-null",
    )

    assert (result, transform_calls) == (
        (
            None,
            pa.schema([pa.field("value", pa.string())]),
            {"value": ["declared", "declared", None, None]},
        ),
        [2, 2],
    )


def test_declared_none_remains_an_authoritative_null_carrier(tmp_path):
    result = _parquet_result(
        DataGenerator(_null_constant_spec(None), seed=29)
        .size(2)
        .write.format("parquet"),
        tmp_path / "declared-none",
    )

    assert result == (
        None,
        pa.schema([pa.field("value", pa.null())]),
        {"value": [None, None]},
    )


def test_legacy_generic_writer_accepts_initial_null_without_resolver(tmp_path):
    writer = FileBatchWriter(
        lambda: 2,
        lambda size, _offset: lambda: pd.DataFrame({"value": [None] * size}),
    ).format("parquet")

    result = _parquet_result(writer, tmp_path / "generic-null")

    assert result == (
        None,
        pa.schema([pa.field("value", pa.null())]),
        {"value": [None, None]},
    )


def test_repeated_callable_saves_use_each_generated_batch_carrier(tmp_path):
    calls = []
    values = ["validated", "first-save", 7, 8, 9]

    def changing_spec():
        calls.append(len(calls) + 1)
        return _null_constant_spec(values[len(calls) - 1])

    writer = DataGenerator(changing_spec, seed=11).size(1).write.format("parquet")
    first = _parquet_result(writer, tmp_path / "first-save")
    second = _parquet_result(writer, tmp_path / "second-save")

    assert (first, second, calls) == (
        (
            None,
            pa.schema([pa.field("value", pa.string())]),
            {"value": [None]},
        ),
        (
            None,
            pa.schema([pa.field("value", pa.int64())]),
            {"value": [None]},
        ),
        [1, 2, 3],
    )


def test_empty_callable_parquet_evaluates_one_lazy_schema_without_rng(
    tmp_path, monkeypatch
):
    calls = []

    def changing_spec():
        calls.append(len(calls) + 1)
        value = "validated" if len(calls) == 1 else 7
        return _null_constant_spec(value)

    requests = _observe_numpy_requests(monkeypatch)
    writer = DataGenerator(changing_spec, seed=13).size(0).write.format("parquet")
    requests.clear()
    result = _parquet_result(writer, tmp_path / "empty-callable")

    assert (result, calls, requests) == (
        (
            None,
            pa.schema([pa.field("value", pa.int64())]),
            {"value": []},
        ),
        [1, 2],
        [],
    )


def test_constant_string_null_first_batch_keeps_schema_for_later_values(tmp_path):
    spec = {
        "label": {
            "method": "constant",
            "value": "declared",
            "null_rate": 0.5,
        }
    }
    writer = (
        DataGenerator(spec, seed=18)
        .size(4)
        .write.format("parquet")
        .option("maxRowsPerBatch", 2)
    )

    result = _parquet_result(writer, tmp_path / "mixed-null")

    assert result == (
        None,
        pa.schema([pa.field("label", pa.string())]),
        {"label": [None, None, "declared", "declared"]},
    )


def test_catalog_type_survives_first_all_null_batch_and_later_values(tmp_path):
    seen = []

    def null_first_batch(frame):
        seen.append(len(frame))
        return frame.assign(label=None) if len(seen) == 1 else frame

    spec = {"label": {"method": "constant", "value": "declared"}}
    result = _parquet_result(
        DataGenerator(spec, seed=23)
        .size(4)
        .transformers([null_first_batch])
        .write.format("parquet")
        .option("maxRowsPerBatch", 2),
        tmp_path / "catalog-null-first",
    )

    assert result == (
        None,
        pa.schema([pa.field("label", pa.string())]),
        {"label": [None, None, "declared", "declared"]},
    )


def test_transformer_added_column_null_then_values_preserves_destination(tmp_path):
    path = tmp_path / "existing.parquet"
    DataGenerator(_null_constant_spec("original")).size(1).write.format(
        "parquet"
    ).save(str(path))
    before = path.read_bytes()
    seen = []

    def add_note(frame):
        seen.append(len(frame))
        return frame.assign(note=None if len(seen) == 1 else "late")

    error = _save_error(
        DataGenerator(
            {"label": {"method": "constant", "value": "x"}}, seed=19
        )
        .size(4)
        .transformers([add_note])
        .write.format("parquet")
        .mode("overwrite")
        .option("maxRowsPerBatch", 2),
        path,
    )

    assert (type(error), path.read_bytes() == before) == (RandEngineError, True)


@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
def test_an_empty_save_after_apply_is_refused_with_a_fix_that_works(tmp_path, format_type):
    column = {"method": "integer", "min": 0, "max": 9}
    spec = {"c": {**column, "apply": [str]}}
    with pytest.raises(RandEngineError) as error:
        DataGenerator(spec, seed=1).size(0).write.format(format_type).save(str(tmp_path / "out"))
    assert error.value.fix == "set size to 1 or more, or remove apply and transformers()"
    DataGenerator(spec, seed=1).size(1).write.format(format_type).save(str(tmp_path / "one"))
    DataGenerator({"c": column}, seed=1).size(0).write.format(format_type).save(str(tmp_path / "none"))


@pytest.mark.parametrize("value", [2**70, fractions.Fraction(1, 2), 1j], ids=["beyond-int64", "fraction", "complex"])
@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
def test_an_empty_save_of_untypable_values_is_refused_with_a_fix_that_works(tmp_path, format_type, value):
    with pytest.raises(RandEngineError) as error:
        DataGenerator({"c": {"method": "choice", "values": [value]}}).size(0).write.format(format_type).save(str(tmp_path / "out"))
    assert error.value.fix == "give column 'c' values that are numbers or UTF-8 text"
    DataGenerator({"c": {"method": "choice", "values": [str(value)]}}).size(0).write.format(format_type).save(str(tmp_path / "out"))


@pytest.mark.parametrize("format_type", ["csv", "json", "parquet"])
def test_an_empty_save_names_an_integer_column_as_its_rows_would(tmp_path, format_type):
    spec = {1: {"method": "integer", "min": 0, "max": 9}}
    DataGenerator(spec).size(0).write.format(format_type).save(str(tmp_path / "out"))
    DataGenerator(spec).size(0).write.format("parquet").save(str(tmp_path / "typed"))
    assert pq.read_schema(tmp_path / "typed.parquet").names == ["1"]
