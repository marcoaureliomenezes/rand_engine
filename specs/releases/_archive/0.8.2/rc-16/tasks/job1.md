# Job 1 — version 1.0.0 and the public benchmark measured under it

Tasks run in order, each in its own task tree. The workflow run happens between J1.T2 and J1.T3 (PLAN section 2).

| task | who | AC | `W:` | outcome |
|---|---|---|---|---|
| J1.T1 | jr | AC117.1 | `tests/integrations/test_public_api.py` | RED, `test(J1.T1)`: the expected version of the wheel test becomes `"1.0.0"` |
| J1.T2 | jr | AC117.1, AC117.2, AC117.3, AC117.4 | `pyproject.toml`, `CHANGELOG.md`, `docs/compatibility.md` | the package and its texts say 1.0.0; this commit is the one measured |
| J1.T3 | sr | AC118.1, AC118.2, AC118.3, AC118.4 | `docs/benchmark.json`, `docs/benchmark.md`, `docs/bench-rows-per-us.svg`, `docs/bench-peak-memory.svg`, `docs/bench-chunk-curve.svg`, `docs/why.md` | the page from the run on the J1.T2 commit |

## J1.T1

- In `test_extracted_wheel_reports_the_pyproject_version`, `"0.8.2"` becomes `"1.0.0"`. No other line changes.
- The commit body names what allows the assert to move: ruling 72, item 5, and section 5 of the SPEC.
- Done when that test fails only because the wheel says `0.8.2`, and the rest of the file passes.

## J1.T2

- `pyproject.toml`: `version = "1.0.0"`; classifier `Development Status :: 5 - Production/Stable`.
- `CHANGELOG.md`: add `## [1.0.0] - <today, YYYY-MM-DD>` (provisional, SPEC D117.2) under `## [Unreleased]`, so the current entries fall under 1.0.0 and `[Unreleased]` is left empty. No entry is reworded.
- `docs/compatibility.md:54`: the sentence says that 1.0 refuses several specs that 0.8.1 accepted, and that the 1.0.0 CHANGELOG entries name each one.
- Done when `tests/integrations/test_public_api.py` and `tests/test_docs.py` pass with no other test edit; `git grep -n "Production/Stable" -- pyproject.toml` prints one line; `grep -nE '^## \[(Unreleased|1\.0\.0)\]' CHANGELOG.md` prints both, in that order; `git grep -niE "unreleased" -- docs README.md rand_engine skills` prints nothing.
- Hand back with the full sha of the commit. Do not push.

## J1.T3

Starts when the main thread gives the id of a finished run on the J1.T2 commit.

- Download the artifact `benchmark-page` (`gh run download <id> -n benchmark-page -D <an empty scratch folder outside the tree>`).
- Before copying, check: `commit` in its `benchmark.json` is the J1.T2 sha, `versions.rand-engine` is `1.0.0`, and the records cells at 100,000,000 rows of rand-engine, DuckDB and NumPy have no `reason`. If one check fails, stop and report.
- Copy `benchmark.json`, `benchmark.md` and the three charts into `docs/`, byte for byte.
- Read each sentence of `docs/why.md` about DuckDB against the new tables. Change one only if a figure makes it false.
- Commit `docs(J1.T3)`; the body names the run id and the measured sha.
- Done when `python -m pytest -q -p no:cacheprovider tests/test_endtoend.py tests/test_docs.py` passes, this prints `1.0.0 [None, None, None]`:
  `python -c "import json; d=json.load(open('docs/benchmark.json')); print(d['versions']['rand-engine'], [c['reason'] for c in d['cells'] if c['output']=='records' and c['rows']==10**8 and c['tool'] in ('rand-engine','duckdb','numpy')])"`
  and, with `C` the `commit` of `docs/benchmark.json`, `git merge-base --is-ancestor $C HEAD` exits 0 and `git diff --stat $C HEAD -- rand_engine 'benchmarks/*.py' pyproject.toml` prints nothing.
