# Job 11 — what 1.0.0 still owes its readers

Wave 8, the last job of this candidate: the scope is frozen (ruling 72). One agent, `wt-main`.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J11.T1 | sr | AC112.1 | `docs/stability.md`, `docs/data-generator.md`, `tests/test_docs.py` | the per-method types are a promise of 1.x, with one short example (ruling 71, E31) | Job 10 |
| J11.T2 | sr | AC113.1 | `scripts/docs_site.py`, `tests/test_docs.py` | the home page has share tags, and a quote in a description breaks none | J11.T1 |
| J11.T3 | sr | AC114.1 | `CHANGELOG.md`, `docs/compatibility.md` | the lines Job 9 owes | J11.T2, Job 9 |
