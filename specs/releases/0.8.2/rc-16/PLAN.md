# PLAN — Release: 0.8.2, candidate 16 (version 1.0.0)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-sw-engineer-sr
**SPEC:** `rc-16/SPEC.md`

Approved by operator ruling 72 (2026-12-27), "então, congele o escopo e siga até o final", given on the audit page whose closed list holds this candidate as item 5; applied by the main thread (E33), as in the SPEC.

Sources: the SPEC and the code. Line numbers are those of `2f82bd2`, where this candidate was cut.

## 1. As-is review

No open bug on a unit below. The `bugs` column counts the records of the ledger and its archive on that file. rc-15's fixes are judged in the SPEC.

| unit | today | bugs | verdict | why |
|---|---|---|---|---|
| `pyproject.toml` version and classifier | `0.8.2`, `4 - Beta` | 1 (`unused-runtime-deps-shipped`) | UPDATE | two lines |
| `tests/integrations/test_public_api.py` `test_extracted_wheel_reports_the_pyproject_version` | expects `"0.8.2"` | 1 (`wheel-test-subprocess-dilutes-coverage`) | UPDATE | the one assert that moves; the child process keeps its clean environment |
| `CHANGELOG.md` | `## [Unreleased]` | 2 (`changelog-070-header-says-unreleased`, `changelog-082-date-predates-the-release`) | UPDATE | both bugs are a header that was wrong on the day of the release, so the date is set again when the publication is ordered (SPEC D117.2); empty header stays, `## [1.0.0]` below it; `_changelog` in `tests/test_docs.py` holds unchanged |
| `docs/compatibility.md:54` | "The unreleased changes" | 0 | UPDATE | one sentence |
| `docs/benchmark.json`, `docs/benchmark.md`, three `docs/bench-*.svg` | version 0.8.2; three 100M records cells not measured | 0 | UPDATE | output of one workflow run, copied as it is |
| `docs/why.md:26`, the DuckDB line | prose about the old figures | 0 | KEEP | changes only if a new figure contradicts it |
| `benchmarks/endtoend.py`, `.github/workflows/benchmarks.yml` | measures the 100M records cells; has a manual dispatch | 0 | KEEP | nothing to add |
| `benchmarks/record/` | internal record, names its own commit | 0 | KEEP | out of scope (SPEC section 3) |
| `rand_engine/` | code of 1.0 | — | KEEP | scope frozen |

### 1.1 Authorities

| question | authority | consults | deleted |
|---|---|---|---|
| what version is this | `pyproject.toml` `version` | the wheel metadata, `rand_engine.__version__`, the benchmark's `versions` | none |
| what the benchmark page says | `docs/benchmark.json` from the run, rendered by `benchmarks/endtoend.py` | `docs/benchmark.md`, the charts, the site | none |

## DAG

| job | waits on | wave | W: |
|---|---|---|---|
| Job 1 | — | 1 | `tests/integrations/test_public_api.py`, `pyproject.toml`, `CHANGELOG.md`, `docs/compatibility.md`, `docs/benchmark.json`, `docs/benchmark.md`, `docs/bench-rows-per-us.svg`, `docs/bench-peak-memory.svg`, `docs/bench-chunk-curve.svg`, `docs/why.md` |

One job, three tasks in order, one agent at a time.

## 2. Order of the job

`M` is the measured commit (J1.T2). `N` is the commit that records the run (J1.T3).

1. The define commits, the ADR proposal and the move to IMPLEMENTATION are all in `wt-rc` before the job is cut.
2. J1.T1, then J1.T2. Each implementer commits and hands back; the main thread merges each into the job's `wt-main`.
3. The J1.T2 implementer hands back with the sha of `M`. After the merge (a fast-forward), `wt-main` HEAD is `M`.
4. The main thread pushes `wt/0.8.2/rc-16/job-1/wt-main`, checks that the remote head is `M`, and runs `gh workflow run benchmarks.yml --ref wt/0.8.2/rc-16/job-1/wt-main`. It watches both the push checks and the dispatch run until green.
5. The main thread gives the run id to the J1.T3 implementer, who commits `N` (child of `M`) and hands back.
6. Merge of the task, one review of the job (`M` and `N`), merge of the job, closure.

**From step 4 to the merge into `master`, `M` keeps its sha**, because the page names it. While the candidate is open: no rebase, no `WT sync`, no lane lands on the work branch, and nothing is committed to `wt-rc` while the job tree is open. After it: PR 58 into `development` and the PR into `master` are merged with a merge commit, never by squash or rebase (GitHub allows all three on this repo, so the person who merges picks it). The lane that sets the CHANGELOG date is cut from the work branch after the candidate merged, so it adds a commit after `M` and moves none.

If a fix is needed under `rand_engine/`, `benchmarks/*.py` or `pyproject.toml` after the run, or the run fails, or a 100M records cell has no figure, the job stops and the main thread decides. The page is never edited by hand.

Time of one run: the public benchmark job took 11 min 48 s in run 52043355709; rc-15's SPEC estimates about 9 min more for the 100M records cells. The limits in the workflow are 120 minutes for the job and 110 for the benchmark step.

## 3. Gates

Nothing new. `verify:` and one review per job merge, CI on push. An implementer is done when the tests its change reaches pass as the job file says and the self-check of `dd-release-implementation` is done.

## Acceptance map

| AC | owner task | check |
|---|---|---|
| AC117.1 | J1.T1 (RED), J1.T2 | the wheel version test |
| AC117.2, AC117.3, AC117.4 | J1.T2 | the SPEC's commands; `tests/test_docs.py` unchanged |
| AC118.1, AC118.2, AC118.3 | J1.T3 | `tests/test_endtoend.py`, `tests/test_docs.py`, the SPEC's two commands; AC118.3 again at closure and before each PR merge |
| AC118.4 | job review | a read of `docs/why.md` against the new tables |
| AC119.1, AC119.2, AC119.3 | definition | doctor with `--specs-dir`, no `LEDGER-ADR-SCHEMA` line; `grep -n "randspec_types" docs/stability.md`; the ids in `measured_by` |
| AC120.1, AC120.2, AC120.3 | closure | FR120 |

## 4. Risks

The SPEC's section 6. One more: the dispatch also runs the stress and speed job; its artifact is not committed, but a red there is handled like any red run.
