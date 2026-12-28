# SPEC — Release: 0.8.2, candidate 16 (version 1.0.0)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-27
**Origin:** backlog:release-1-0

- **Approval**: operator ruling 72 (2026-12-27), "então, congele o escopo e siga até o final", given on the audit page whose closed list holds this candidate as item 5. The main thread applies it to this text (E33), because the candidate holds nothing but that item. The operator did not read this SPEC itself. Two acts stay his: accepting ADR 0010 and ordering the publication.
- **What this is**: the 1.0 candidate. It gives the package the version 1.0.0, measures the public benchmark under that version, and proposes the freeze as ADR 0010. It holds nothing else.
- **Ruling 72** (operator, 2026-12-27, section 7) froze the scope of 1.0.0. The condition of `release-1-0` "only with every rubric dimension >= 9" no longer holds, and there is no third scoring.
- **The directory stays 0.8.2, the package is 1.0.0.** No verb and no workflow compares the two.
- Rulings 71 to 73 and the main thread's decisions E31 to E36 are in section 7; E9 and E10 are in section 8 of the rc-15 SPEC. The corrections the benchmark page needs are in the backlog entry `release-1-0`. Line numbers are those of `2f82bd2`, where this candidate was cut.
- FR numbers continue rc-15, which ends at FR116.

## Bug window review

rc-15 registered 24 bugs. All are closed: 22 resolved, 2 superseded. Each fix is found by its id: `git log -E --grep '^(fix|refactor)\(bugs\): .*<id>'`. This review reads the last fix of each bug. Eight first fixes did not hold inside rc-15: six were reverted and redone, and two were rebuilt a second time (`refused-write-leaves-output-file-open`, `spark-pool-collection-value-expanded-without-bound`). Six records name another bug of rc-15 as their cause; they are marked ↳ below.

| bugs | pattern hit | verdict |
|---|---|---|
| `call-arguments-raise-raw-errors`, `transformers-iterator-applies-once`, `stream-dict-size-zero-never-returns` | none: one judge of arguments and one table of options replaced checks spread over seven files | KEEP |
| `stream-dict-without-columns-never-returns`, `stream-dict-list-with-null-yields-arrays`, `apply-fails-when-cols-renames-the-column`, `get-started-out-traceback-not-error-line`, `csv-dict-pool-raises-raw-arrow-error` | none | KEEP |
| `refusal-texts-mislead`, `schema-accepts-refused-values`, `spec-check-ends-the-process-inside-arrow`, `cols-count-skipped-drops-output-silently`, `spark-pool-collection-value-expanded-without-bound` | none; the count of names no longer sends values to Arrow | KEEP |
| `datetime64-beside-numpy-scalar-crashes-arrow`, `object-column-arrow-cannot-type-raises-raw-error` (superseded), then ↳ `numpy-array-of-another-shape-beside-datetime64-crashes-arrow`, ↳ `column-conversion-failure-raises-raw-error` | one: the last fix moved three asserts of a test born in rc-15, from "the folder is empty" to "the folder holds no file", since a stream leaves the folder it made | KEEP: one judge of types and one function for a failed conversion |
| `refused-write-leaves-output-file-open`, ↳ `parquet-on-a-full-disk-keeps-the-file-open`, ↳ `parquet-append-onto-a-damaged-file-keeps-it-open` | the same shape three times: one more handle left open by the Parquet session | KEEP: each handle now has an owner that closes it. One more bug of this shape makes the session a REBUILD |
| `parquet-append-reads-the-home-file`, ↳ `save-through-a-link-and-dots-fails` | the second corrects the first | KEEP: both sides take the path the system resolves |
| ↳ `output-names-equal-as-text-write-two-columns`, `empty-save-refuses-an-integer-column-name` | none | KEEP: one function judges the names by what each output shows |

Still open: `setuptools-ghsa-xmj3-open-on-master`. It closes when `master` takes the 1.0.0 promote. This candidate touches no unit of these bugs.

## 1. Problem

- The code of 1.0 is ready, but the package still says `0.8.2` and "Beta" (`pyproject.toml:3,11`).
- The CHANGELOG has no 1.0.0 section, and the migration page speaks of "the unreleased changes" (`docs/compatibility.md:54`).
- The benchmark page shows version 0.8.2 and gives a false reason for three missing cells of records at 100M rows.
- The stability page makes a promise that no accepted decision backs.

## 2. Goals

- A wheel built from the head says 1.0.0, and no public text calls the changes unreleased.
- The benchmark page was measured on this candidate, under 1.0.0.
- The operator has one decision record to accept or reject.
- One job, three tasks. `git diff --stat` of the job shows no file under `rand_engine/`.

Wave ranking: one wave, promote-facing (FR117, FR118, then closure). FR119 is written at definition.

## 3. Out of scope

| left out | reason |
|---|---|
| any change under `rand_engine/`, `benchmarks/*.py` or `scripts/` | the scope is frozen; a change after the measurement would also make the page describe other code |
| the internal speed record, `benchmarks/record/` | it is not the public benchmark. It names its own commit, and CI measures 1.0.0 against 0.8.1 again on the PR to `master`. Replacing it would move a second assert (`TERMINAL_HEAD`, `tests/test_benchmarks.py:408`) |
| versioned docs, named in `release-1-0` | not in the closed list of ruling 72; goes to the list for 1.0.1 |
| a third scoring of the rubric | ruling 72 |
| a new test, gate or workflow | none is needed |
| the acceptance of ADR 0010, the publication, the install check and the security advisory | steps 6 and 7 of ruling 72, by the operator, after this candidate |

A finding holds 1.0.0 only when it loses data, crashes or hangs, or gives a wrong result. Any other is one line for 1.0.1.

## 4. Requirements

### FR117 — The package and its texts say 1.0.0

- D117.1: `pyproject.toml` has `version = "1.0.0"` and the classifier `Development Status :: 5 - Production/Stable` (E10).
- D117.2: the content of `## [Unreleased]` in `CHANGELOG.md` moves under `## [1.0.0] - <date>`. An empty `## [Unreleased]` stays above it, as an existing test asks. The date is provisional: the day of the version commit, since a test asks for a real date. When the operator orders the publication, one `wt-change` lane sets the day, before PR 58 merges into `development`. A date written too early was already a bug once: `changelog-082-date-predates-the-release`.
- D117.3: `docs/compatibility.md:54` says that version 1.0 refuses several specs that 0.8.1 accepted, and that the 1.0.0 CHANGELOG entries name each one.
- AC117.1 (integration, existing test, literal moved): `python -m pytest -q -p no:cacheprovider tests/integrations/test_public_api.py::test_extracted_wheel_reports_the_pyproject_version` passes with `"1.0.0"`. It is red before D117.1.
- AC117.2 (command): `git grep -n "Production/Stable" -- pyproject.toml` prints one line.
- AC117.3 (unit, existing): `python -m pytest -q -p no:cacheprovider tests/test_docs.py` passes with no assert changed.
- AC117.4 (command): `grep -nE '^## \[(Unreleased|1\.0\.0)\]' CHANGELOG.md` prints two lines in that order, and `git grep -niE "unreleased" -- docs README.md rand_engine skills` prints nothing.

### FR118 — The public benchmark is measured on this candidate

- D118.1 (E9): the existing workflow `benchmarks.yml` runs once, on the pushed job branch, at the commit that holds FR117. Its artifact replaces `docs/benchmark.json`, `docs/benchmark.md` and the three charts. No figure is typed by hand.
- D118.2: the records cells at 100M rows are measured for rand-engine, DuckDB and NumPy.
- D118.3: `docs/why.md:26` changes only if a new figure makes one of its sentences false.
- D118.4: the measured commit keeps its sha until the merge into `master`, because the page names it. Nothing is rebased after the run. PR 58 (into `development`) and the PR into `master` are merged with a merge commit, never by squash or rebase.
- AC118.1 (unit, existing): `python -m pytest -q -p no:cacheprovider tests/test_endtoend.py tests/test_docs.py` passes; the committed JSON gives the committed page byte for byte.
- AC118.2 (command): prints `1.0.0 [None, None, None]`:
  `python -c "import json; d=json.load(open('docs/benchmark.json')); print(d['versions']['rand-engine'], [c['reason'] for c in d['cells'] if c['output']=='records' and c['rows']==10**8 and c['tool'] in ('rand-engine','duckdb','numpy')])"`
- AC118.3 (command): with `C` the `commit` of `docs/benchmark.json`, `git merge-base --is-ancestor $C HEAD` exits 0, and `git diff --stat $C HEAD -- rand_engine 'benchmarks/*.py' pyproject.toml` prints nothing. Read at the job's review, at closure, and before each of the two PR merges of D118.4.
- AC118.4 (a read by the reviewer): each sentence of `docs/why.md` about DuckDB agrees with the new tables.

### FR119 — The freeze is one proposed decision

- D119.1: ADR 0010 joins `specs/ADRs/decisions.jsonl` as `proposed`. It promises what `docs/stability.md` promises, and no more. The page must be true before the operator accepts: an accepted record is never edited.
- D119.2 (rulings 71, E31): the page names `rand_engine.randspec_types` as the one module path that 1.x keeps. The page holds that line (`docs/stability.md:30` and `:117`); this candidate only checks it.
- AC119.1 (command): `.dadaia/.venv/bin/dadaia doctor --specs-dir <this candidate's wt-rc>/specs` prints no line with `LEDGER-ADR-SCHEMA`. Its other lines and its exit code are not judged here.
- AC119.2 (command): `grep -n "randspec_types" docs/stability.md` prints at least one line. It printed two at the definition.
- AC119.3 (unit, existing): every test id in `measured_by` is collected and passes.

### FR120 — Closure

- AC120.1 (command): `release.py check` exits 0; the memory pass covers what `release.py drift` lists; `backlog.py check` exits 0. The benchmarks atom loses its "Known limit of the committed page", and its line on the published run states the new figures.
- AC120.2 (command): `release-1-0` leaves the backlog as `delivered`. (`quality-rubric-nine` left it at the closure of rc-15.)
- AC120.3 (a read): the summary gives the minutes of the benchmark run, read from the run, and the list for 1.0.1.

## 5. Existing asserts that move

| test | change | reason |
|---|---|---|
| `tests/integrations/test_public_api.py:724`, `test_extracted_wheel_reports_the_pyproject_version` | `"0.8.2"` becomes `"1.0.0"` | FR117; the version is item 5 of ruling 72. The body of the test commit names ruling 72 item 5 and this section |

No other assert moves, and none is removed or skipped. An assert that must move and is not here stops the job.

## Replaces

- The version 0.8.2 and the Beta classifier; the benchmark figures measured under 0.8.2 with their false reason. No behaviour of the library changes.

## 6. Risks

| risk | control |
|---|---|
| the run fails, or a cell passes its time | the job stops and the main thread decides; the old page is never edited by hand |
| the CHANGELOG date is not the publication day (bug `changelog-082-date-predates-the-release`) | one `wt-change` lane sets the day before PR 58 merges into `development` (D117.2) |
| a squash or a rebase of a PR removes the measured commit from the history | both PRs are merge commits (D118.4); AC118.3 is read before each |
| a fix lands under `rand_engine/` after the run | AC118.3 fails at closure; the page is measured again |

## 7. Rulings

Operator, 2026-12-27, verbatim:

- **71**: whether to publish the types of the methods (`IntegerSpec` and the others) → "Publicar na 1.0 (Recomendado)".
- **72**, on the audit page that shows the closed list: "Posso retirar a exigência de nota 9 e terminar a 1.0.0 só com essa lista fechada, deixando para a 1.0.1 todo achado que não perca dados, trave ou gere resultado errado?" → "então, congele o escopo e siga até o final". Item 5 of that list, as the page says it: "Candidata final: número 1.0.0, medições refeitas e registro do congelamento". The classifier goes with the version (E10, in the rc-15 SPEC that ruling 68 approved).
- **73**, on the example addresses in commits of rc-15 not yet pushed → "Autorizo a troca (Recomendado)". It touches nothing here.

Main thread, delegated:

- **E31**: the types are published where they are, in `rand_engine.randspec_types`; the root of the package gains no name.
- **E32**: `docs/stability.md` is made true before the ADR is accepted.
- **E33**: ruling 72 approves this SPEC and its PLAN as long as they hold only item 5; anything more goes back to the operator.
- **E34**: `benchmarks/record/` is not measured again, and the date of the 1.0.0 header is provisional.
- **E35** and **E36** settle rc-15 alone: one assert born in that candidate moved inside it, and no CHANGELOG line is owed on `cols_count`.
