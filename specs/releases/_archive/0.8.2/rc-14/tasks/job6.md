# Job 6 — the docs findings of Job 3's review

Wave 3; waited on Jobs 3 and 5. FR106 (intake 508, 510). Added after approval. Reviewed APPROVED at `185bd03`. The tasks are the commits that landed.

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J6.T3 | sr | AC106.5 | `mkdocs.yml`, `tests/test_docs.py`, `specs/bugs/BUGS.jsonl` | bug `agent-context-nav-link-404` (`6ac5192`, `cff8036`, `db7d697`, `9819d7b`) | — |
| J6.T1 | sr | AC104.1, AC106.5 | `scripts/catalog_artifacts.py`, `docs/methods.md` | each method example runs alone and gives the values its section lists (`01e6a42`) | — |
| J6.T2 | sr | AC100.7, AC106.5 | `docs/writing-files.md`, `docs/compatibility.md`, `docs/data-generator.md`, `docs/spark-generator.md`, `docs/recipes.md`, `docs/getting-started.md`, `docs/explanation.md`, `mkdocs.yml`, `CHANGELOG.md` | chunk text forms in one sentence whose remedy always works, the `writeStream` overwrite, recipes that run twice, plainer paragraphs (`185bd03`) | J6.T1 |
