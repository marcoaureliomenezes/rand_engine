# PLAN — Release: 0.8.2, candidate 9

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-9/SPEC.md` (2839ac3)

Sources: the as-is review of `dd-sw-engineer-sr` (2026-12-06, read-only, run with the shared venv on this tree); the SPEC's ruling 4 and open questions. Tree `worktrees/rand-engine/0.8.2/rc-9/wt-rc`. Every `path:line` is a `1ce4125` anchor; the define commits touch only `specs/`. Open bug: `setuptools-ghsa-xmj3-open-on-master` only; no rc-9 file touches its pin. The bug window review is the SPEC's. Rulings the main thread must give at approval: SPEC open questions 1 and 2 (one docstring line and one `llms.txt` line under `rand_engine/`); the job file assumes both are "allowed", and J1.T2's `W:` drops the file of a question ruled "no".

## 1. As-is review

Bug history = the ledger plus `git log -E --grep '^(fix|refactor)\(bugs\): ' -- <file>`; none open on a unit below.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `README.md:1-39` (pitch, badges, Install, 30-second example, When to use it) | 62-word pitch ending in run id `39153239357` (`:3`); one example ending in `assert`, no output (`:17-31`); three bullets (`:35-39`) | 3 resolved, none after a REBUILD: `faker-extra-undocumented-unpinned-install`, `landing-test-reads-first-extra-only`, `landing-test-regex-unmatchable-dollar` | REBUILD | the demand changes the behaviour (a pitch becomes a need sentence, an assert example becomes printing examples plus a which-tool table); the 4.8x sentence is deleted (held at `docs/comparison.md:91`), the bullets and the assert example are replaced, not stacked |
| `README.md:40-end` (starters, docs and support) | stays | same | KEEP | no line changes from `## Get-started starters` |
| `pyproject.toml:4` `description` | "Sink-agnostic synthetic data ... Faker composes on top." | `unused-runtime-deps-shipped` (resolved, unrelated) | REBUILD | contract changes: the words searched |
| `rand_engine/__init__.py:1` docstring | the identical sentence | none | UPDATE | `test_public_api.py:465` requires equality with the wheel Summary; one line |
| `rand_engine/llms.txt:9` | README "30-second example" | none | UPDATE | false after FR55; one line |
| `CHANGELOG.md:10`, `:41` | date `2026-11-02`; bullet says the README opening carries the 4.8x figure | `changelog-070-header-says-unreleased` (resolved) | UPDATE | a date token and one bullet; history of an unreleased 0.8.2 |
| `tests/test_docs.py` `_readme_landing` (`:841-865`), `test_readme_python_blocks_execute_in_order` (`:211`), `_changelog` (`:875`) | pin the old order; run the blocks without comparing output; no 0.8.2 date assert | `landing-test-*` (2, resolved) | UPDATE | retarget the order list; add one assert per test, no new file |
| `tests/test_docs.py:1035-1048` speed scan, `tests/integrations/test_public_api.py:465` | refuse "fast" in README and pyproject; docstring equals Summary | none | KEEP | unchanged; the new texts avoid the word |
| `docs/comparison.md:30,91` | holds 4.8x, run id, three samples, the Spark row | none | KEEP | nothing is moved there |

### 1.1 Authorities

| question | authority | consults | deleted |
|---|---|---|---|
| the PyPI summary text | `pyproject.toml` `description` | `rand_engine/__init__.py:1` (equality test) | the README's pitch stops being a summary copy |
| the 4.8x Faker figure and its run id | `docs/comparison.md:91` | the README links, copies nothing | `README.md:3` |
| a printed output in the README | the README's own run, compared by `test_readme_python_blocks_execute_in_order` | none | hand-typed output |
| first-screen order | `_readme_landing` | none | the old order pins |
| the date of 0.8.2 | `CHANGELOG.md:10`, pinned by `_changelog` | none | none |

## DAG

One candidate, one job; its tasks run in numeric order (each writes files the next reads).

| job | waits on | wave | W: |
|---|---|---|---|
| Job 1 | — | 4 | `tests/test_docs.py`, `README.md`, `pyproject.toml`, `rand_engine/__init__.py`, `rand_engine/llms.txt`, `CHANGELOG.md` |
| Reconciliation | Job 1 | 4 | `specs/memory/product/onboarding/documentation.md`, `specs/memory/product/api/public-api.md`, `specs/memory/product/catalog.json` (only if an atom changes) |

### Schedule and sizing

| job | task | who | net lines (estimate) | shape |
|---|---|---|---|---|
| 1 | J1.T1 | sr | +10 (landing order retarget about 0, `text`-block assert +6, 0.8.2 date assert +1) | `test(J1.T1)` |
| 1 | J1.T2 | sr | README about -5 (the pitch, the assert example, three bullets out; three printing examples and a table in), 1 line each in `pyproject.toml`, `__init__.py`, `llms.txt` | `docs(J1.T2)` |
| 1 | J1.T3 | jr | 0 (one date, one bullet) | `docs(J1.T3)` |

- 3 tasks. A behaviour is a RED test then its implementation: J1.T1 is the RED, J1.T2 and J1.T3 turn it green; T3 waits on T2 (its bullet describes the new README). T2 is `sr`: choosing the words of the need sentence, the summary and the table rows is a design choice and each table claim is checked against that tool's own README; T3 is fully stated by its AC and `W:`.
- A path under `tests/` goes only in a `test(...)` commit; the rc's net outside `specs/` stays near 0 lines, under the ~100-line bound.

## 2. Gates

The job gate is the repo's `verify:` line (`python scripts/ci.py job`), unchanged; no preflight, matrix or local gate is added. Job 1's Done-when is `verify:` plus `tests/test_docs.py` and `tests/integrations/test_public_api.py`. 3 task merges, 1 job merge and one `wt-rc` merge run the existing line.

## Acceptance map

| AC | owner task | check |
|---|---|---|
| AC55.1, AC55.5 | J1.T1 (RED), J1.T2 | `_readme_landing`; the README, links, agent and `AGENTS.md` tests unchanged |
| AC55.2 | J1.T1 (RED), J1.T2 | the added assert in `test_readme_python_blocks_execute_in_order` |
| AC55.3 | J1.T2 | `git grep -nE '39153239357\|4\.8\|×' -- README.md` prints nothing; diff read against `docs/BENCHMARKS.md`; `docs/comparison.md` unchanged |
| AC55.4 | J1.T2 | the speed-scan test unchanged; each non-rand-engine row links that tool's repository and repeats only its README |
| AC56.1 | J1.T2 | `test_package_docstring_first_line_is_the_wheel_summary` and the speed scan, both unchanged; length at most 160 |
| AC57.1 | J1.T1 (RED), J1.T3 | one assert added to `_changelog` |
| AC57.2 | J1.T3 | diff read |
| AC58.1, AC58.2 | Reconciliation | |

### Reconciliation (the rc's last commits, `RC-FLOW.md` step 4)

Order, `dd-product-engineer`: (1) `release.py phase CLOSURE`; (2) the memory pass from the final diff (AC58.1), then `catalog generate` only if an atom changed; (3) the closure summary quoting `git diff --numstat 1ce4125..HEAD -- . ':!specs'` and the `tests/test_docs.py` result (AC58.2).

## 3. Where this PLAN and the SPEC differ

- AC57.1 says `_changelog` is unchanged, but it asserts no 0.8.2 date, so the check could not go red. J1.T1 adds one assert (`0.8.2` header equals ` - 2026-12-06`, as the 0.8.0 line does), which makes AC57.1 a RED-first AC.
- The SPEC's J1.T2 is `jr`; here it is `sr` (the words and the per-tool claim checks are design). J1.T3 stays `jr`.
