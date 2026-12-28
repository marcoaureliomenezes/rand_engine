# Job 5 — dataset schema and types

Wave 3; waits on Job 3. The schema's discriminator is the A7 form of PLAN section 2.6.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J5.T1 | sr | AC74.1-AC74.4 | `tests/test_docs.py`, `tests/integrations/test_public_api.py` | RED: schema accepts and refuses dataset documents as `check_dataset` does; `is_dataset` agrees with the schema `if` (§2.6); `fk` has no `parent`; `DatasetSpec`, `TableSpec` outside `__all__` | Job 3 |
| J5.T2 | jr | AC74.1, AC74.3, AC74.4 | `scripts/catalog_artifacts.py`, `rand_engine/randspec.schema.json`, `rand_engine/randspec_types.py` | root `if/then/else`, `TableSpec`, `DatasetSpec`; owners `tests/test_docs.py`, `tests/integrations/test_public_api.py` | J5.T1 |

Delivered where it differs from a row (reasons: the grill record of the PLAN's Sources, under each ruling id):

- J5.T2 (main thread, 2026-12-13, A30, A32; intake 370): the schema's `if` starts with `"type": "object"`; the table and dataset nodes of the schema and `TableSpec`/`DatasetSpec` are derived from the catalog's `TABLE` and `DATASET`; the table-name device rule is built from `rand_engine.validators.dataset.DEVICES`.
