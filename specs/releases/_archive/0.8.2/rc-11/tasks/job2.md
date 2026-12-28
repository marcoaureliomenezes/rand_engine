# Job 2 — artifacts and catalog record pass

Wave 1; waits on —. Tasks run in series; J2.T1 (record 331) is first. Record 325 is not here: it moves to J3.T1 (PLAN section 1).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J2.T1 | jr | AC75.1 | `tests/test_docs.py` | 331 first: assert the `Column fields` cell and the card's parameter names (mutation check in the hand-back) | — |
| J2.T2 | jr | AC75.10 | `tests/test_docs.py` | 326: `_expressible` calls `_type_ok`; owner `tests/test_docs.py` | J2.T1 |
| J2.T3 | sr | AC75.7, AC75.8, AC75.11 | `tests/test_docs.py` | RED 324 (`{"c": {"min": 1}}` gives one schema error), 327 (marker missing exits 1, path printed), 321 (types file absent or not compiling) | J2.T2 |
| J2.T4 | jr | AC75.7, AC75.8, AC75.11 | `rand_engine/randspec.schema.json`, `scripts/catalog_artifacts.py` | `required: [method]` per `if`, marker reporting in both modes, the bootstrap; owner `tests/test_docs.py` | J2.T3 |
| J2.T5 | jr | AC75.12 | `rand_engine/validators/catalog.py` | 328: `summary=` in each `_m(...)`, `SUMMARIES` deleted; owner `tests/test_docs.py` (artifacts unchanged) | J2.T4 |
