# Job 1 — records and residue

Wave 1. FR89. Test tree (T1-T4), then source tree (T5-T7).

Bug `speed-gate-base-rows-all-absent`: `benchmarks/speed.py` `serve` (:121-139) imports `rand_engine.validators.catalog.call_args` at :124 for every request; the base tag 0.8.1 has no such module, so every row the base could run errors, and `run` exits 0 with `base rows 0/54`. Reproduce: `git archive 0.8.1 rand_engine | tar -x -C <scratch>/base; BASE_SHA=x python3 benchmarks/speed.py --base-tree <scratch>/base --out <scratch>/out --sizes 2000`. With the import moved, `uuid4` compares (head/base 1.00 at 1e6 rows, 0.87 at 1e7).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J1.T1 | sr | AC89.2 | `tests/test_benchmarks.py` | RED, subject `test(speed-gate-base-rows-all-absent): …`. (a) new `test_serve_times_a_plain_row_on_a_tree_without_the_catalog_module`: `monkeypatch.setitem(sys.modules, "rand_engine.validators.catalog", None)`, `assert speed.serve({"row": "uuid4", "rows": 10})["s"] > 0`. (b) `test_no_base_tree_renders_every_row_absent` (:276): `ab(...)` now raises `SystemExit` with `code == "no row compared with the base"`; the files are written before it, so read `benchmarks.json` and `BENCHMARKS.md` from `tmp_path` and keep every existing assert on them. The commit body names ruling C3 for the moved assert. | — |
| J1.T2 | jr | AC89.1 | `tests/test_benchmarks.py` | `TERMINAL_HEAD = "c66ccc49c48abc8ba2c33b10da5fad07cca518ea"` (:389), `TERMINAL_BASE` unchanged, `UNRECORDED = frozenset()` (:402). Red until J1.T6. | J1.T1 |
| J1.T3 | sr | AC89.4 | `tests/test_1_spec_validator.py` | RED, intake 461: `check` of `{"x": {"method": "weighted_choice_map", "map": {"a": [["p", 1e308]], "b": [["q", 1e308]], "c": [["bad"]]}, "cols": ["k", "v"]}}` gives exactly two records at `x.map`: `("wrong_type", "every pool item must be a [value, weight] pair")` then `("out_of_domain", "weights must sum to a finite float")`. Today: the first only. | — |
| J1.T4 | jr | AC89.3 | `tests/test_9_cli.py` | Delete `test_generate_column_map_stem_refused_by_the_name_rule` and its decorator (about :509-518), ruling 42. Keep the next test and `name_records`. | — |
| J1.T5 | sr | AC89.2 | `benchmarks/speed.py`, `.github/workflows/benchmarks.yml` | Move the `call_args` import below the `if "extra" not in req` return of `serve`. In `run`, after the `compare_modifiers` call: `if not baseline(records): failures.append("no row compared with the base")` (after both reports are written and after the exit-3 check). In the workflow comment, "speed.py without a base directory records every row absent" gains "and fails". Lineage first (`dd-bug-resolution/LINEAGE.md`; the import came with d025a9a, J5.T11): the subject is `fix(bugs): speed-gate-base-rows-all-absent — …` or the `refactor(bugs): … — REBUILD serve: …` shape it decides. | J1.T1 |
| J1.T6 | jr | AC89.1 | `docs/benchmarks.json`, `docs/BENCHMARKS.md` | `gh run download 51593871830 -n benchmarks -D <scratch>`; copy both files byte for byte (60 records, head c66ccc4, base 46ce1b1). | J1.T2 |
| J1.T7 | sr | AC89.4, AC89.5 | `rand_engine/validators/spec_validator.py`, `benchmarks/speed.py` | Intake 461: in `_map_weights` (:300-304) the cross-pool check runs over the well-formed pairs only (items that are a list or tuple of length 2), and the second `isinstance(node.get("map"), dict)` test goes (net lines at most 0). Intake 469: the comment at `speed.py:79` states the exemption without the delivery process. Subject `fix(J1.T7): …`. | J1.T3, J1.T5 |

## After the merge (on the `wt-rc`, not a job task)

`bugs.py resolve speed-gate-base-rows-all-absent` with its cause, `caused_by` as lineage decided, `solution`; commit shape 4.
