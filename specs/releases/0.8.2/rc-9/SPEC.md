# SPEC — Release: 0.8.2, candidate 9 (the first screen: README, PyPI summary, changelog date)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-06
**Origin:** operator-demand

- Operator ruling 4, 2026-12-06, verbatim: "rc-9 só da 1ª tela, hoje (Recommended)" — one more candidate in 0.8.2, one job: the README first screen, the PyPI summary line, the changelog date; a finding below HIGH is a record, not work; 0.8.2 is published the same day, after rc-9 merges (grill record `.dadaia/reports/rand-engine/2026-12-06T143028Z-main-thread-grill-publish-flat-form.md`, handoff `2026-12-06T143101Z-main-thread-grill-publish-flat-form`).
- Why now: PyPI freezes the README and the summary at publish, and ruling 2 ("Publicar cada release fechada") publishes 0.8.2 today.
- Sources: the grill record above; the as-is review of `dd-sw-engineer-sr` (2026-12-06, read-only); the draft `readme_draft` of `.dadaia/reports/rand-engine/20261202-full-audit/lenses/docs-onboarding.json`, a starting point only. Every `path:line` is a `1ce4125` anchor; the PLAN re-greps each one.
- FR numbers continue the release: rc-9 owns FR55–FR58. Not an ADR: text only, no public name changes, every change reversible.

## Bug window review

Prior candidate: rc-8. Its window review found no fix in rc-7's window. rc-8's window (`git log dea4f23..1ce4125 -- specs/bugs`) holds one bug, registered and resolved: `sqlite-overwrite-leaks-database-error`. One bug is open: `setuptools-ghsa-xmj3-open-on-master` (CRITICAL), outside rc-9; it closes at the 0.8.2 promote. No open or resolved bug sits on a unit rc-9 touches; the three resolved bugs on the README and its landing test (`faker-extra-undocumented-unpinned-install`, `landing-test-reads-first-extra-only`, `landing-test-regex-unmatchable-dollar`) are older than rc-8's window and none was followed by a bug on the same surface (as-is §1).

| bug | fix | pattern hit | verdict | why |
|---|---|---|---|---|
| `sqlite-overwrite-leaks-database-error` | `e8ecbfd` `refactor(bugs)` REBUILD, `_writer_batch.py` +4/−12; RED `dd6ad92`, `02485ad` | none | KEEP | two hand-placed `sqlite3.Error` conversions became one at the `save` dispatch; the test change tightens the match to the exact message and adds partitions (append mode, a directory, an injected insert failure), no assert loosened; the first fix `1b09e8f` (mislabelled `fix(bugs)`) was reverted by `aa1a895`, history kept |

## 1. Problem

- `README.md:3` opens with a 62-word sentence that ends in a CI run id (`39153239357`) and sample counts; the 4.8× Faker figure it carries is already held by `docs/comparison.md:91`.
- The README's one example (`README.md:17-31`) ends in an `assert` and prints nothing: a reader sees no output.
- "When to use it" (`README.md:35-39`) states in bullets what an example could show.
- The PyPI summary (`pyproject.toml:4`, mirrored by `rand_engine/__init__.py:1`) reads "Sink-agnostic synthetic data from declarative specs, with related tables through pk/fk key columns; Faker composes on top." — none of the words a data engineer searches with.
- `CHANGELOG.md:10` dates 0.8.2 `2026-11-02`, a day on which nothing was released; `CHANGELOG.md:41` says the README opening carries the 4.8× figure, which FR55 makes false.

## 2. Measurable goals

- `git grep -nE '39153239357|4\.8' -- README.md` prints nothing (2 hits at `1ce4125`).
- Each of the three README examples prints its output, and that output is in the README, byte-equal to a run on this tree with the seed shown.
- `python -m pytest -q -p no:cacheprovider tests/test_docs.py tests/integrations/test_public_api.py` passes with no test or assert removed or skipped.
- `git diff 1ce4125 -- README.md` changes no line from `## Get-started starters` to the end.
- `git diff 1ce4125 -- rand_engine` changes `rand_engine/__init__.py:1` only, if open question 1 is ruled as proposed.

### Wave ranking

| wave | scope | FRs |
|---|---|---|
| 1 — law, skills and dev loop | none | — |
| 2 — shared foundation | none | — |
| 3 — features and bugs | none | — |
| 4 — promote-facing | the README first screen, the PyPI summary, the changelog; closure | FR55, FR56, FR57, FR58 |

## 3. Non-goals

Each is a record for 0.9.0, never work here:

- The docs site pages and `mkdocs.yml`; the GitHub About field; images and recordings; the cookbook pages; the starters section (`README.md:41-57`); the 0.9.0 grammar.
- Any change under `rand_engine/` but the one docstring line of open question 1 (and `llms.txt:9`, open question 2).
- A Downloads badge: the four badges stay as they are.
- A new gate or a new test file: the existing docs tests carry every AC.
- A whole-table timing on the first screen: no CI row measures a multi-column table, and a local timing is not a CI row (as-is §5).
- `CHANGELOG.md:86` ("a 30-second example"): history of an earlier release, unchanged.

## 4. Requirements

### FR55 — The README first screen shows the need and the output (REBUILD `README.md:1-39`)

- AC55.1 (unit, `tests/test_docs.py` `_readme_landing`, retargeted RED first under ruling 4): the README reads, in this order: the title; one plain sentence in the words of the need, with no digit and no link; the four existing badges (`pypi/v`, `pypi/pyversions`, `pypi/l`, `github/actions`); the install lines `pip install rand-engine` and `pip install "rand-engine[faker]"`; three example sections — a table with a null rate, a parent and a child table joined by `pk`/`fk` with an orphan count of 0, a dict stream ready for a queue producer; a which-tool table; `## Get-started starters`; the last docs-site link. The `## .*30` and `## .*when to use` order entries are retargeted to the examples and the which-tool table; the badge, slug, `SITE`, `SKILL.md`, `derived-from` and `| Method |` asserts stay unchanged. Reference sentence (J1.T2 may tighten it): "Test data for your pipelines from one Python dict: a pandas DataFrame, related tables whose foreign keys always match, files or a dict stream, the same rows for the same seed."
- AC55.2 (unit, `tests/test_docs.py` `test_readme_python_blocks_execute_in_order`, one added assert in that test, no new file): each example's `python` block is followed by a `text` block equal to the stdout of that block run in order. Reference outputs, measured on this tree by the as-is (`rand_engine` 0.8.2 code, two runs, identical): seed 42, 1,000,000 rows → `1000000 rows, 49805 null amounts` after the three-row head; seeds 1 and 2 → `orphans: 0` after `C-0265`, `C-0658`, `C-0169`; seed 7 → `{"event_id": 1, "kind": "buy", "amount": 206.12}` and two more lines. No output is typed by hand. Why the assert: the 0.9.0 grammar break changes every spec, and a printed block no test reads would go stale silently.
- AC55.3 (no test; a grep and a diff read against `docs/BENCHMARKS.md`): the prose before `## Get-started starters`, fenced blocks aside, holds no duration, no ratio and no run id — `git grep -nE '39153239357|4\.8|×' -- README.md` prints nothing; speed is at most one sentence that links the speed benchmark page and copies no number from it. `docs/comparison.md` is unchanged (it already holds the 4.8× sentence at `:91`).
- AC55.4 (unit, `tests/test_docs.py` `test_public_texts_carry_no_unmeasured_speed_claim`, unchanged): the which-tool table has one row for rand-engine and one per other tool; each other tool's row links that tool's own repository and states only what that tool's own README states, checkable in one click; a claim that is not (the draft's "Mimesis (47 locales)" unless Mimesis's README says it) is dropped; no row calls rand-engine's Spark speed a strength (`docs/comparison.md:78,91`: dbldatagen is 2.6× lower there); no row says "fast".
- AC55.5 (unit, `tests/test_docs.py`, every README test passes unchanged but `_readme_landing` and the AC55.2 assert): `## Install`, `## 30-second example` and `## When to use it` are gone, their content carried by AC55.1; `git diff 1ce4125 -- README.md` changes no line from `## Get-started starters` to the end; every link is `https://` and repo links point to `master` (`test_links_resolve`); the README still names `rand-engine get-started agent` and `AGENTS.md`.

### FR56 — The PyPI summary in the words a data engineer searches with

- AC56.1 (integration, `tests/integrations/test_public_api.py` `test_package_docstring_first_line_is_the_wheel_summary`, unchanged; unit, the speed-scan test, unchanged): `pyproject.toml` `description` is one sentence of at most 160 characters naming test data, pandas, Parquet, Kafka, Spark and foreign keys, without the word "fast" (the constitution's speed is a measured rows/µs, and the existing scan refuses the adjective in `pyproject.toml`); `rand_engine/__init__.py:1` is the same sentence (open question 1). Reference (J1.T2 may tighten it): "Synthetic test data from one Python dict: pandas or Spark DataFrames, Parquet, CSV and JSON files, dict streams for Kafka, and related tables with foreign keys." (160 characters)

### FR57 — The changelog dates and describes 0.8.2 as shipped

- AC57.1 (unit, `tests/test_docs.py` `_changelog`, unchanged): `CHANGELOG.md:10` reads `## [0.8.2] - 2026-12-06`.
- AC57.2 (no test; a diff read): the 0.8.2 Changed bullet at `CHANGELOG.md:41` no longer says the README opening carries the 4.8× figure; it says the README opens with what the library is for and three examples that print their output, the 4.8× Faker figure staying in the comparison page, and the PyPI summary names what it generates. No other changelog line changes.

### FR58 — Closure: the memory pass record and the summary

- AC58.1 (closure memory pass, `pe`, from the final diff): `release.py memory` records the pass over rc-9's diff; `specs/memory/product/onboarding/documentation.md` and `specs/memory/product/api/public-api.md` are read against FR55 and FR56 and change only if one states the old README order or the old summary; `catalog.json` is regenerated only when an atom changes.
- AC58.2 (no test; rc-9's closure summary): it quotes the net lines of the candidate (`git diff --numstat 1ce4125..HEAD -- . ':!specs'`) and the `tests/test_docs.py` result.

## Replaces

- The 62-word pitch with its run id and sample counts → the need sentence (AC55.1); the 4.8× figure stays only in `docs/comparison.md`. Consumers: `README.md` is the PyPI long description (`pyproject.toml:7`) and the site home (`scripts/docs_site.py:44`), both rebuilt from the file.
- `## Install`, `## 30-second example` (the `assert` example) and `## When to use it` → the install lines, three printing examples and the which-tool table (AC55.1, AC55.5). Consumers: `tests/test_docs.py:852-865` (retargeted), `rand_engine/llms.txt:9` (open question 2).
- The PyPI summary and its docstring copy → AC56.1. Consumers: the wheel `Summary`, `tests/integrations/test_public_api.py:465`; no workflow reads it (`auto_tag_publish_master.yml:35` reads `version` only).
- The 0.8.2 date `2026-11-02` → `2026-12-06`, and the false Changed bullet → AC57.2.

## 5. Constraints and risks

| risk | control |
|---|---|
| A printed output drifts from the code | AC55.2's assert compares each `text` block with the run's stdout |
| The 1,000,000-row example slows the default suite | measured by the as-is at 0.06-0.07 s locally for the whole call |
| A first-screen figure no CI row supports | AC55.3 grep; speed is a link, never a copied number |
| The description loses its docstring mirror | the existing equality test, unchanged (AC56.1) |
| A test path lands outside a `test(...)` commit | `tests/test_docs.py` rides J1.T1's `test(J1.T1)` commit |

One job, wave 4 (ruling 4). Tasks (the PLAN owns them): J1.T1 (`sr`) RED retarget of `_readme_landing` and the AC55.2 assert; J1.T2 (`jr`) `README.md`, `pyproject.toml`, `rand_engine/__init__.py:1`; J1.T3 (`jr`) `CHANGELOG.md` (AC57.1, AC57.2).

## 6. Open questions

For the main thread; both are HIGH-grade scope seams of the as-is (F1) or found by it, each with one position.

1. **`rand_engine/__init__.py:1` (as-is F1).** Ruling 4's brief forbids any change under `rand_engine/`, yet `test_package_docstring_first_line_is_the_wheel_summary` requires the docstring's first line to equal the wheel summary, so FR56 turns it red unless the line changes. Position: allow the one docstring line (no behaviour, one line); the alternative, retargeting the equality, loosens an assert and needs the operator.
2. **`rand_engine/llms.txt:9`.** It describes the README as "landing page with install, a 30-second example, five runnable starters…"; after FR55 it is false, and agents read it from the wheel. Position: the same one-line text exception as question 1, in J1.T2's `W:`; else it is a 0.9.0 record and 0.8.2 ships the stale line.

The speed word (as-is F2) is settled by the law, not asked: the constitution measures speed in rows/µs and `test_public_texts_carry_no_unmeasured_speed_claim` refuses "fast" in `README.md` and `pyproject.toml`, so the new texts avoid the word and the guard stays as it is.
