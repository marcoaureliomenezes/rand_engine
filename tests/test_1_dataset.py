"""Contract of the dataset compiler: `check_dataset`, `compile_table`, `table_seed`, `is_dataset`, `legal_name`."""
import copy
import zlib

import pytest

from rand_engine.validators import dataset
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from tests.fixtures.f2_seed_oracle import table_seed

ENGINES = ("numpy", "spark")
PK = {"method": "pk"}
CUSTOMERS = {"rows": 5, "columns": {"id": PK, "name": {"method": "choice", "values": ["a", "b"]}}}
TABLE = {"rows": 1, "columns": {"id": PK}}
ORDERS = {"rows": 8, "columns": {"id": PK, "c": {"method": "fk", "references": "customers.id"}}}


def two_tables():
    return {"tables": {"customers": copy.deepcopy(CUSTOMERS), "orders": copy.deepcopy(ORDERS)}}


def one_table(**table):
    return {"tables": {"t": {"rows": 3, "columns": {"id": PK}, **table}}}


def refusals(doc, engine="numpy"):
    return [(r["code"], r["path"], r["column"]) for r in dataset.check_dataset(doc, engine)]


@pytest.mark.parametrize("engine", ENGINES)
def test_a_two_table_document_is_accepted_and_left_unchanged(engine):
    doc = two_tables()
    before = copy.deepcopy(doc)
    assert dataset.check_dataset(doc, engine) == []
    dataset.compile_table(doc, "orders", engine)
    assert doc == before


def set_at(doc, value, *path):
    node = doc
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return doc


SHAPE_CASES = [
    ("not_a_dict", [1], "not_a_dict", ""),
    ("no_tables", {}, "missing_param", "tables"),
    ("tables_not_dict", {"tables": [1]}, "wrong_type", "tables"),
    ("tables_empty", {"tables": {}}, "empty_spec", "tables"),
    ("top_key", {**one_table(), "k": 1}, "unknown_param", "k"),
    ("table_not_dict", {"tables": {"t": 3}}, "wrong_type", "tables.t"),
    ("table_key", one_table(x=1), "unknown_param", "tables.t.x"),
    ("no_rows", {"tables": {"t": {"columns": {"id": PK}}}}, "missing_param", "tables.t.rows"),
    ("no_columns", {"tables": {"t": {"rows": 3}}}, "missing_param", "tables.t.columns"),
    ("rows_text", one_table(rows="3"), "wrong_type", "tables.t.rows"),
    ("rows_bool", one_table(rows=True), "wrong_type", "tables.t.rows"),
    ("rows_float", one_table(rows=3.0), "wrong_type", "tables.t.rows"),
    ("rows_zero", one_table(rows=0), "out_of_domain", "tables.t.rows"),
    ("rows_negative", one_table(rows=-4), "out_of_domain", "tables.t.rows"),
    ("columns_empty", one_table(columns={}), "empty_spec", "tables.t.columns"),
]


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("doc,code,path", [c[1:] for c in SHAPE_CASES], ids=[c[0] for c in SHAPE_CASES])
def test_a_malformed_document_gets_one_record_with_a_mirrored_path(doc, code, path, engine):
    assert refusals(doc, engine) == [(code, path, None)]


@pytest.mark.parametrize("engine", ENGINES)
def test_an_unknown_top_key_is_one_record_at_the_key_whose_message_does_not_start_blank(engine):
    (record,) = dataset.check_dataset({**one_table(), "k": 1}, engine)
    assert (record["code"], record["path"], record["column"]) == ("unknown_param", "k", None)
    assert record["message"][0] not in " \t\n"


@pytest.mark.parametrize("name", ["orders", "Order_2", "order-items", "console", "COM10", "method"])
def test_a_legal_table_name_is_accepted(name):
    assert dataset.legal_name(name) is True
    assert refusals({"tables": {name: {"rows": 1, "columns": {"id": PK}}}}) == []


@pytest.mark.parametrize("name", ["", "a.b", "..", "a/b", "a\\b", "a:b", "a b", "pedidos_ç", "CON", "nul", "Aux", "PRN", "COM1", "lpt9", "COM9"])
def test_an_illegal_table_name_is_out_of_domain_at_its_path(name):
    assert dataset.legal_name(name) is False
    assert refusals({"tables": {name: {"rows": 1, "columns": {"id": PK}}}}) == [("out_of_domain", f"tables.{name}", None)]


def test_a_table_name_that_is_not_text_is_wrong_type():
    assert dataset.legal_name(3) is False
    assert refusals({"tables": {3: {"rows": 1, "columns": {"id": PK}}}}) == [("wrong_type", "tables.3", None)]


def test_two_names_equal_ignoring_case_are_duplicate_output_at_the_second():
    doc = {"tables": {"orders": {"rows": 1, "columns": {"id": PK}}, "Orders": {"rows": 1, "columns": {"id": PK}}}}
    assert refusals(doc) == [("duplicate_output", "tables.Orders", None)]
    doc = {"tables": {"orders": {"rows": 1, "columns": {"id": PK}}, "order-items": {"rows": 1, "columns": {"id": PK}}}}
    assert refusals(doc) == []


@pytest.mark.parametrize("engine", ENGINES)
def test_a_column_rule_is_judged_in_its_table_under_the_mirrored_path(engine):
    doc = two_tables()
    doc["tables"]["orders"]["columns"]["amount"] = {"method": "integer", "min": 10, "max": 1}
    assert refusals(doc, engine) == [("out_of_domain", "tables.orders.columns.amount.max", "amount")]


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("references", ["ghosts.id", "customers.nope", "customers.name", "customers", "", ".id", "orders.c"])
def test_a_reference_to_nothing_or_to_a_non_pk_is_refused(references, engine):
    doc = two_tables()
    doc["tables"]["orders"]["columns"]["c"]["references"] = references
    assert refusals(doc, engine) == [("key_rule", "tables.orders.columns.c.references", "c")]


def test_a_reference_that_is_not_text_is_wrong_type_at_its_path():
    doc = set_at(two_tables(), 5, "tables", "orders", "columns", "c", "references")
    assert refusals(doc) == [("wrong_type", "tables.orders.columns.c.references", "c")]


@pytest.mark.parametrize("engine", ENGINES)
def test_a_table_above_its_own_permuted_domain_is_refused(engine):
    permuted = {"method": "pk", "style": "permuted", "domain": 10}
    for rows in (11, 1000):
        doc = {"tables": {"t": {"rows": rows, "columns": {"id": permuted}}}}
        assert refusals(doc, engine) == [("key_rule", "tables.t.columns.id.domain", "id")]


def test_rows_equal_to_the_permuted_domain_is_accepted_and_its_child_resolves():
    permuted = {"method": "pk", "style": "permuted", "domain": 10}
    doc = {"tables": {"p": {"rows": 10, "columns": {"id": permuted}},
                      "c": {"rows": 30, "columns": {"f": {"method": "fk", "references": "p.id"}}}}}
    assert dataset.check_dataset(doc, "numpy") == []
    spec, rows = dataset.compile_table(doc, "c", "numpy")
    assert (rows, spec["f"]["references"]) == (30, {"parent": permuted, "rows": 10})


@pytest.mark.parametrize("engine", ENGINES)
def test_two_table_names_with_one_stream_key_are_a_stream_collision_at_the_second(engine):
    assert zlib.crc32(b"plumless") == zlib.crc32(b"buckeroo")
    doc = {"tables": {n: {"rows": 1, "columns": {"id": PK}} for n in ("plumless", "buckeroo")}}
    assert refusals(doc, engine) == [("stream_collision", "tables.buckeroo", None)]


@pytest.mark.parametrize("doc,expected", [
    (two_tables(), True),
    ({"tables": {"method": {"rows": 1, "columns": {"id": PK}}}}, True),
    ({"tables": {"method": 5}}, True),
    ({"tables": {"method": "pk"}}, False),
    ({"tables": {"method": "pk", "start": 1}}, False),
    ({"tables": 3}, False),
    ({"tables": [1]}, False),
    ({"id": PK}, False),
    ({}, False),
    ([two_tables()], False),
    (None, False),
], ids=["dataset", "table_named_method", "method_not_text", "column_named_tables", "column_named_tables_with_params",
        "tables_int", "tables_list", "column_map", "empty", "list", "none"])
def test_is_dataset_reads_tables_and_a_text_method(doc, expected):
    assert dataset.is_dataset(doc) is expected


def test_a_table_named_method_is_a_valid_table():
    doc = {"tables": {"method": {"rows": 2, "columns": {"id": PK}}}}
    assert dataset.check_dataset(doc, "numpy") == []
    assert dataset.compile_table(doc, "method", "numpy") == ({"id": PK}, 2)


@pytest.mark.parametrize("seed,table", [(1, "orders"), (7, "customers"), (2 ** 40, "Orders"), (0, "pedidos")])
def test_table_seed_equals_the_oracle(seed, table):
    assert dataset.table_seed(seed, table) == table_seed(seed, table)


def test_table_seed_separates_tables_and_seeds():
    assert len({table_seed(1, "orders"), table_seed(1, "customers"), table_seed(2, "orders")}) == 3
    assert len({dataset.table_seed(1, "orders"), dataset.table_seed(1, "customers"), dataset.table_seed(2, "orders")}) == 3


@pytest.mark.parametrize("engine", ENGINES)
def test_compile_table_resolves_each_reference_to_the_parent_pk_and_its_rows(engine):
    spec, rows = dataset.compile_table(two_tables(), "orders", engine)
    assert rows == 8
    assert spec == {"id": PK, "c": {"method": "fk", "references": {"parent": PK, "rows": 5}}}
    spec, rows = dataset.compile_table(two_tables(), "customers", engine)
    assert (spec, rows) == (CUSTOMERS["columns"], 5)


def test_compile_table_names_the_tables_of_an_unknown_one():
    with pytest.raises(RandEngineError, match="no table 'ghosts'") as error:
        dataset.compile_table(two_tables(), "ghosts", "numpy")
    assert not isinstance(error.value, SpecValidationError)
    assert "customers" in str(error.value) and "orders" in str(error.value)
    assert error.value.fix
    with pytest.raises(RandEngineError, match=r"no table \['orders'\]"):
        dataset.compile_table(two_tables(), ["orders"], "numpy")


def test_compile_table_refuses_a_bad_document_with_its_records_before_any_resolution():
    doc = two_tables()
    doc["tables"]["orders"]["columns"]["c"]["references"] = "ghosts.id"
    with pytest.raises(SpecValidationError) as error:
        dataset.compile_table(doc, "customers", "numpy")
    assert [(r["code"], r["path"]) for r in error.value.errors] == [("key_rule", "tables.orders.columns.c.references")]
