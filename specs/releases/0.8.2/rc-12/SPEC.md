# SPEC — Release: 0.8.2, candidate 12 (the gaps before 1.0: weights, native dates and decimals, nullable fk, the writer contract)

**Status:** Approved
**Release ID:** 0.8.2
**Owner:** dd-product-engineer
**Opened:** 2026-12-13
**Origin:** backlog:fractional-weights-alias-sampler,native-datetime-output,nullable-fk,decimal-money-columns,dates-time-directives-perf

- Sources: the pre-SPEC record `.dadaia/reports/rand-engine/2026-12-13T202226Z-main-thread-grill-rc12-gaps.md` (picked set, positions G1-G5, operator rulings 28-35, main-thread rulings B1-B16 and, on the drafts, B17-B26; a B ruling holds wherever it and a G position or the as-is disagree); operator rulings 25-27 in `.dadaia/reports/rand-engine/2026-12-08T215708Z-main-thread-grill-rc11-dataset-generate.md` ("Operator rulings at closure"); the as-is review `.dadaia/reports/rand-engine/2026-12-13-dd-sw-engineer-sr-rc12-asis.md` (read at `e563b87`; "as-is §n"); the researchers' findings `2026-12-13-dd-researcher-rc12-asis.md` and `2026-12-13-dd-researcher-rc12-web-practice.md` (URLs there); intake records of `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md` ("intake n").
- Operator demands outside the backlog, verbatim (2026-12-13): ruling 25 (intake 340) "… Movo o lock para pandas 3? A perna do CI fixada em pandas 2.2.0 continua guardando o piso; nenhum gate é adicionado e a suíte é a mesma." → "Mover para pandas 3 (Recommended)"; ruling 26 (intake 236, 237) "… Para a 1.0, fecho isso no rc-12: modo desconhecido é recusado com erro e o overwrite apaga só os arquivos que o próprio writer produz?" → "Fechar os dois na 1.0 (Recommended)"; ruling 27 (intake 352) "… Reescrevo a regra no rc-12 para 'a mensagem não começa com o caminho' e devolvo os nomes a essas duas mensagens?" → "Reescrever a regra (Recommended)"; ruling 31, quoted under FR85; the record pass (FR87): no operator words beyond rulings 26 and 27; its records are the main thread's picks, and a record below HIGH becomes work only when the operator names it (intake header), which the approval of this SPEC does.
- Constitution invariant 12, approval by name: ruling 30 names `gen_distincts_prop` and `gen_dates` → "Aprovar as duas (Recommended)"; ruling 35 names `gen_distincts_map_prop` → "Aprovar (Recommended)". `SparkCore.gen_distincts_prop` (`rand_engine/core/_spark_core.py:80-82`, the same list expansion) is read as covered by ruling 30's name (main-thread reading, grill record). `_alias_draw` is a 0.7.0 helper, not v0.6.4 code; ruling 34 approves its rebuild. No other `gen_*` body, no `StreamHandler` body and no `SparkCore.gen_ints` body changes (B6, B7).
- rc-12 owns FR78–FR88. Vehicle (operator, 2026-12-08): nothing is published before 1.0.0; `pyproject.toml` stays `0.8.2`; CHANGELOG under `## [Unreleased]`; user-facing text names 1.0 as the version that carries the break.

## Bug window review

Prior candidate: rc-11, whose review judged two fixes KEEP (`fef34b4`, `cdd255e`). `git log -E --grep '^(fix|refactor)\(bugs\): ' 193b515..HEAD` prints six fix commits: `fef34b4` and `cdd255e`, judged by rc-11, and four since rc-11's define (`4a9d019`, 2026-12-08): `9c3b93a`, `1389167`, and `8196c6e` and `f098b61`, which landed on the work branch at `5b28190` before this define ended (B20). `9c3b93a` is an ancestor of `4a9d019` only because rc-11's `wt-rc` was rebased onto the work branch after its lane landed (2026-12-13T05:26Z); rc-11's review did not judge it.

| bug | RED test | fix | pattern hit | verdict | why |
|---|---|---|---|---|---|
| `get-started-path-print-raises-on-console-encoding` (MEDIUM, caused by `0.8.0-rc1/J6.T2`) | `bab40ce` +11 in `tests/test_9_cli.py`; `596f7aa` pins the test stream's newline and codec (ruling A35), no existing assert touched | `9c3b93a` REBUILD, `rand_engine/cli.py` +1: `main` sets stdout's `errors="backslashreplace"` once for every verb | none (the `getattr` no-op for a stream without `reconfigure` is not a test-value case; intake 391 restates it as a plain `if`) | KEEP | the property lives on the one stream every verb prints through, not on one print; no child bug since: `generate-depth-test-red-on-python-3-14` touches the same test file with its own cause (`0.8.2-rc11/J4.T2`); the uncovered `generate` partition is intake 400 (AC87.13) |
| `generate-depth-test-red-on-python-3-14` (HIGH, caused by `0.8.2-rc11/J4.T2`) | the fix is the test change itself (shape 3) | `1389167` REBUILD of the depth partition of `test_generate_unreadable_and_non_json_files_exit_1_with_one_error_line`, +8/−4: `json.loads`, the stdlib boundary, raises `RecursionError` on a valid document (ruling A37) | a test the fix changed | KEEP | the false premise (a fixed depth is every CPython's limit) leaves; every assert stays (exit 1, one `error:` line, nothing written); the mock is at a boundary; intake 411 records what it no longer proves |
| `sibling-gate-fails-on-runner-noise` (MEDIUM, caused by `0.7.0-rc2/J2.S2.T1`) | none: operator ruling 32 orders the gate and its three tests removed | `8196c6e` REBUILD, `benchmarks/speed.py` and `tests/test_benchmarks.py` +2/−56: `METHOD_SIBLINGS`, `SIBLING_LIMIT`, `compare_siblings` and its call leave; the artifact test drops its sibling term | deleted functionality; tests the fix changed | KEEP | the third bug on one gate (`a76abde`, `cd775e9`) shows the gate itself was the cause (two rows timed apart never cancel drift); the deletion is the operator's order, the base gate (1.3x) still fails a slower row; `benchmarks.md:33` and `QUALITY.md:37` still state the rule (AC88.7) |
| `codeql-flags-dataset-test-helper-as-unhashable` (HIGH, caused by `0.8.2-rc11/J3.T5`) | the fix is the test change itself | `f098b61` REBUILD, `tests/test_1_dataset.py` +2/−10: the `drop` helper leaves; `no_rows` and `no_columns` are literal documents | a test the fix changed (two case inputs) | KEEP | each literal equals what `drop(one_table(), …)` built (`one_table`, `tests/test_1_dataset.py:21-22`); case ids, codes and paths unchanged; no suppression |

- Open: only `setuptools-ghsa-xmj3-open-on-master` (CRITICAL, default branch only, closes at the 1.0.0 promote).
- Units this candidate REBUILDs carry bug chains the as-is §1 judges, not this window: the writers' `_remove` (`bde99e5`, child intake 266: a symptom patch, FR83 removes the cause), the weights validator (`449bbc8`), the date-bound chain on `gen_dates`.

No fix is judged REBUILD; no bug is proposed.

## 1. Problem

- `weighted_choice` and `weighted_choice_map` refuse a fractional weight (`spec_validator.py:224-226`) and expand a list of sum(weights) items (`_np_core.py:226-228`, `_spark_core.py:80-82`, `_py_core.py:59-66`): a weight of 10**9 builds 10**9 items (ruling 30's probe). `_alias_draw` draws twice per row (`_np_core.py:66,68`), so `poisson` and `zipf` are outside ADR 0004's chunk guarantee.
- No column is a real date, instant or exact decimal: `date_text` is text, `epoch_seconds` an int64, money a float64.
- An fk refuses `null_rate` (`spec_validator.py:408-412`), though a child row without a parent is legal SQL (PostgreSQL docs, web practice §3).
- `date_text` with time directives runs about 14x slower than date-only (ruling 30: 3.35 against 47.1 million rows/s at 1M rows).
- A writer stores any mode string (`writer.py:69`) and treats it as overwrite; overwrite empties the whole folder (`_writer_batch.py:98-112`, `_writer_stream.py:109-112`); two destination shapes leak raw OS errors (intake 267, 268).
- The local `verify:` runs pandas 2.2.3 while 11 of 12 CI legs run pandas 3 (intake 340).
- `integer` without `int_type` is int32 on NumPy and int64 on Spark (`catalog.py:142`).
- The record rule of rc-11 (AC75.5) took the names out of two messages (intake 352); five fix texts are false (386-388, 393, 396); rc-11's reviews left records for this candidate.

## 2. Measurable goals

- A weight of 10**9 draws 1000 rows with a traced peak below 1 MiB on NumPy (AC78.3); fractions validate on both engines.
- `date`, `timestamp` and `decimal` read back with their native type from Parquet and pandas and in the one text form from CSV, JSON, SQLite and `stream_dict` (FR79, FR80).
- 0 non-null orphan fks read back from files for a nullable fk (AC81.2).
- `date_text` with `%Y-%m-%d %H:%M:%S` at 1M rows: about 6x today's tree (as-is §3e: 0.238 s to about 0.040 s; probe env Python 3.12.3, NumPy 2.1.1, pyarrow 23.0.1), with every seeded value unchanged (FR82).
- The code set stays the 18 codes; `rand_engine.__all__` keeps its five names; no new runtime dependency.
- `python -m pytest -q -p no:cacheprovider tests/` passes on pandas 3; no test or assert is removed or skipped but the rows of "Asserts this candidate changes".
- Net hand-written lines are reported per directory at closure (`git diff --numstat`); the as-is estimates (unmeasured): `core/` about +10, `validators/` about −5, `main/` about +20, `file_handlers/` about −3, `tests/` about +250, `docs/` about +30.

### Wave ranking (B13, B14)

| wave | work | FRs |
|---|---|---|
| 0 — dev loop | the lock, alone, so every later tree is cut on it | FR84 |
| 1 — shared foundation | writers; validator records; CLI and scripts records | FR83, FR86, FR87 |
| 2 — features | weights and the sampler (with `gen_distincts_map_prop`); `gen_dates`; native types; nullable fk (merge order on `_np_core.py`: weights, dates, types) | FR78, FR82, FR79, FR80, FR81 |
| 3 — promote-facing | Spark `integer`; then docs, skill, `llms.txt`; the reconcile | FR85, FR88 |

At most eight tasks per job, one behaviour per job, at most four agents at once (B14).

## 3. Non-goals

The scope edge as the record states it: a seed for ordinary Spark columns (ADR 0003; intake 300 is text only); the chunk study, the memory budget and the stream rate (next candidate); the docs restructure and the benchmark page (the one after). Also out: a sub-second `timestamp` draw (B4; additive later); `null_rate` on a Spark fk (B11); `anomaly_rate` and `anomaly_values` on the three new methods (B16); the `ignore` and `errorifexists` modes (G1; adding a mode after 1.0 is additive); a `precision` parameter on `decimal`; any `gen_*` body but the three named in the Origin; `RandSpecs.from_schema`'s type mapping (an Arrow date and a zone-less timestamp stay `date_text`; a decimal128 and a zoned timestamp stay refused), asked of the operator with this approval for a later candidate before 1.0 (B25).

## 4. Requirements

Every ruling cited is quoted in the Origin, under its FR, or in the grill record; each decision is labelled "operator ruling", "main-thread ruling B<n>" or "agent default, unruled".

### FR78 — Fractional weights on one sampler

Operator's words: backlog provenance (grill 2026-10-31): A "Pesos fracionários (Recomendado), Data e hora nativas (Recomendado), fk que aceita nulo (Recomendado), Decimal / dinheiro (Recomendado)"; ruling 30: "`gen_distincts_prop`: aceitar pesos fracionários sem montar a lista de soma(pesos) itens …, sorteando um número por linha; os valores com seed de `weighted_choice` mudam uma vez, antes da 1.0." → "Aprovar as duas (Recommended)"; ruling 33: "… `weighted_choice` passa a sortear pelo amostrador alias, um número por linha. … Fico com um único caminho e aceito esse custo nessa linha (ela sai da comparação com a 0.8.1 até existir a tag 1.0.0)?" → "Um caminho, aceitar o custo (Recommended)"; ruling 34: "… reconstruo `_alias_draw` com um número por linha: `poisson` e `zipf` ficam ~10% mais lentos …, os valores com seed dos dois mudam uma vez, antes da 1.0, e `poisson` ganha a garantia de lote. Aceita?" → "Um amostrador só (Recommended)"; ruling 35: "Aprova eu alterar `gen_distincts_map_prop` para os dois métodos ponderados terem a mesma regra de pesos (frações aceitas, sem lista)?" → "Aprovar (Recommended)".

- D78.1 (agent default, unruled: G2 as as-is §3a states it): a weight is a finite `int` or `float`, not a `bool`, not negative; at least one is positive; their sum is finite; weights are relative and the library normalises them (Python `random.choices`, Snowfakery, dbldatagen; web practice §4). One rule for `weighted_choice` `weights` and the pairs of `weighted_choice_map` `map` (B3), on both engines.
- D78.2 (main-thread ruling B2, operator ruling 34): `_alias_draw` is rebuilt to one uniform number per row and is the one sampler of `weighted_choice`, `weighted_choice_map`, `poisson` and `zipf`; no engine builds a list of sum(weights) items; Spark draws one `rand()` per row against the cumulative weights (as-is §3a).
- D78.3 (B2): `poisson` joins the chunk-invariant methods; `zipf` does not (its tail draws a data-dependent count). Agent default, unruled: `date`, `timestamp` and `decimal` join (one values draw per row, as `epoch_seconds` and `integer`); if the RED test refutes one, the implementer stops and the main thread asks. The correlated methods, `weighted_choice_map` included, stay outside until a SPEC measures them.
- D78.4 (B1, ruling 33; B22, B23): the `weighted_choice` rows leave the base comparison of `benchmarks/speed.py` until the 1.0.0 tag is the base: one named set, stated in the rendered benchmark page, deleted by the first candidate after the tag. Whether the `weighted_choice_map` rows join it is asked of the operator at approval (B23): the senior engineer's scratch probe, best of 5, the generator alone, measured 22.0 to 34.2 ms at 1M rows (1.55 times) and 326 to 382 ms at 10M (1.17 times). If any other row measures above 1.3x its base, the implementer stops and the main thread asks the operator; the implementer judges a row by a scratch probe of the changed method against the base tree, and the Benchmarks run of the push judges it after.

- AC78.1 (unit, the corpus, `tests/test_1_spec_validator.py`): `{"a": 0.25, "b": 0.75}`, `{"a": 1, "b": 0.5}` and `{"a": 0, "b": 2.5}` get no record on NumPy or Spark, for `weighted_choice` and as `weighted_choice_map` pairs; each exactly one record at `<c>.weights` (`<c>.map` for the map): a `bool` or text weight `wrong_type`; a negative, NaN or infinite weight `out_of_domain`; all zero `out_of_domain`; `{"a": 1e308, "b": 1e308}` `out_of_domain`. Spark's pool rule (`spec_validator.py:342-349`, today applied only when every weight is an int) covers every numeric weight map: on Spark `{1: 0.5, 2.5: 0.5, "x": 0.5}` gets exactly `out_of_domain` at `c.weights`, the record `{1: 1, 2.5: 1, "x": 1}` (`tests/fixtures/f1_corpus_right.py:134`) gets today, and no record on NumPy.
- AC78.2 (unit, `tests/test_0_np_core.py`, `tests/test_0_py_core.py`): at 10^4 rows, seed 42, weights `{"a": 0.1, "b": 0.3, "c": 0.6}`: each value's frequency is within 4 sigma of its share, for `gen_distincts_prop` and `gen_distincts_map_prop`; a zero-weight value never appears.
- AC78.3 (unit, same files): weights `{"a": 10**9, "b": 1}` draw 1000 rows with a `tracemalloc` peak below 1 MiB, for both NumPy weighted methods; on Spark (`tests/test_0_spark_core.py`) the same weights collect 10 rows.
- AC78.4 (unit, `tests/test_0_np_core.py`): the seeded values of `gen_distincts_prop`, `gen_distincts_map_prop`, `gen_poisson` and `gen_zipf` equal an oracle written in the test from NumPy primitives, calling no `rand_engine` function, that states the one-uniform alias rule of the PLAN; the re-pins of "Asserts this candidate changes" come from it; the existing `poisson` and `zipf` pmf tests (`test_poisson_support_and_pmf_within_four_sigma`, `test_zipf_support_and_pmf_within_four_sigma`, `test_zipf_heavy_tail_is_exact_beyond_any_table`) pass unchanged.
- AC78.5 (unit, `tests/test_2_data_generator.py`): the chunk test (ten `get_df` of 100 rows equal one of 1000, values, nulls and anomalies) covers the thirteen methods plus `poisson`, `date`, `timestamp`, `decimal`; `zipf` is not asserted.
- AC78.6 (unit, `tests/test_benchmarks.py`): a head row of the named set at 2x its base passes `compare`; the same ratio on a row outside it fails; the set holds exactly the rows the operator's rulings name (ruling 33 and the answer to section 6 item 4), at 1M and 10M.
- AC78.7 (no test; a read): `docs/1_DATA_GENERATOR.md` and `docs/errors.md` state the weight rule of D78.1 (as-is: `docs/1_DATA_GENERATOR.md:89`, `docs/errors.md:126` say int-only); `docs/compatibility.md` "Move from 0.8 to 1.0" says the seeded values of `weighted_choice`, `weighted_choice_map`, `poisson` and `zipf` change once, integer weights included.

### FR79 — `date` and `timestamp`, native columns

Operator's words: backlog provenance "Data e hora nativas (Recomendado)"; ruling 28: "… hoje `date_text` devolve texto e `epoch_seconds` devolve inteiro; não existe coluna de data de verdade. Crio dois métodos novos, `date` (o dia) e `timestamp` (o instante, em microssegundos, UTC), que saem como tipo nativo no pandas, no Parquet e no Spark, e mantenho `date_text` para quem quer texto formatado?" → "Dois métodos novos (Recommended)".

- D79.1 (ruling 28; B4): `date` and `timestamp` take `epoch_seconds`'s parameters (`start`, `end`, `date_format`) and its `date_bounds` check. `timestamp` holds whole seconds: the `epoch_seconds` draw times 10^6, type timestamp in microseconds, UTC. `date` is that draw's UTC day. `date_text` stays.
- D79.2 (agent default, unruled: G4): on pandas, Arrow-backed dtypes `date32[day][pyarrow]` and `timestamp[us, tz=UTC][pyarrow]` (pandas has no native date dtype; one family with `string[pyarrow]`).
- D79.3 (B5, B6; the form: main-thread ruling B19): one text form for the native columns, produced by one helper with no time-zone database and written by CSV, JSON lines, SQLite (TEXT) and `stream_dict`: `2024-01-02` (date), `2024-01-02T03:04:05Z` (timestamp), `12.30` (decimal, its `scale` digits). B19's measure, 1M rows, best of 3: Arrow's cast of `timestamp[us, UTC]` 0.775 s (needs the database Windows lacks), `np.datetime_as_string` 0.256 s, Arrow's cast of naive seconds with `T` and `Z` set by two string kernels 0.099 s; the PLAN picks the rendering and states its cost. `stream_dict` calls the helper in `data_generator.py` before `StreamHandler.convert_dt_to_str`, whose body stays.
- D79.4 (B9, rulings 28 and 29): `date`, `timestamp` and `decimal` run on Spark; ordinary Spark columns stay unseeded.
- D79.5 (B16): the three new methods take `null_rate`; `anomaly_rate` and `anomaly_values` are refused through per-method catalog data (B11's), so a spec that validates generates (invariant 3).

- AC79.1 (unit, `tests/test_1_catalog.py`): the catalog holds `date` and `timestamp` with exactly `start`, `end` (text, required) and `date_format` (text, default `%Y-%m-%d`), engines NumPy and Spark; every `date_bounds` corpus row of `epoch_seconds` gives the same code and path for each.
- AC79.2 (unit, `tests/test_2_data_generator.py`): for one spec key and seeds 1 and 42, 10^4 rows, bounds `2020-01-01`..`2025-12-31` and `1901-01-01`..`1969-12-31`: `timestamp` equals `epoch_seconds` times 10^6 as int64 microseconds and `date` equals `epoch_seconds // 86400` as days since 1970-01-01.
- AC79.3 (unit, same file): `get_df().dtypes` are `pd.ArrowDtype(pa.date32())` and `pd.ArrowDtype(pa.timestamp("us", tz="UTC"))`; with `null_rate` 0.2 the null rows are `pd.NA` and the others keep AC79.2's values.
- AC79.4 (integration, `tests/test_5_files_write_batch.py`, read back in `tmp_path`): Parquet read with `pyarrow.parquet.read_table` has fields `date32[day]` and `timestamp[us, tz=UTC]` equal to `get_df()`; CSV, JSON lines and SQLite hold D79.3's text (SQLite declared type TEXT), the instant at epoch second −1 written `1969-12-31T23:59:59Z`; a null is an empty CSV field, JSON `null`, SQLite `NULL`.
- AC79.5 (unit, `tests/test_6_stream_objects.py`): `stream_dict` records hold D79.3's text and `None` for a null.
- AC79.6 (unit, `tests/test_3_spark_generator.py`): `SparkGenerator` gives `DateType` and `TimestampType`; under session time zones `UTC` and `America/Sao_Paulo`, every timestamp's epoch second lies in `[start, end)` and every date in `[start, end)` by UTC day.
- AC79.7 (unit, the corpus): `anomaly_rate` or `anomaly_values` on `date` or `timestamp` is `unknown_param` at that key on both engines; `null_rate` is accepted on NumPy and `unknown_param` on Spark, as every Spark modifier.
- AC79.8 (unit, `tests/test_benchmarks.py` and `tests/test_2_data_generator.py`): the benchmark inventory has `date` and `timestamp` rows at 1M and 10M; `GOLDEN_SHA256` has seed-42 goldens for both.

### FR80 — `decimal`, exact

Operator's words: backlog provenance "Decimal / dinheiro (Recomendado)"; ruling 29: "… hoje um valor em dinheiro só sai como `float` (float64, aproximação binária). Crio um método novo `decimal` (com `min`, `max` e o número de casas `scale`) que sai exato no pandas (Arrow decimal128), no Parquet (DECIMAL) e no Spark (DecimalType), e deixo `float` como está?" → "Método novo decimal (Recommended)".

- D80.1 (ruling 29; agent default, unruled: types and default): `min`, `max` are numbers (int or float, as `float`'s); `scale` an int from 0 to 18, default 2. A value is `k * 10**-scale` with `k` an integer between the bounds rounded inward from their shortest decimal text (`float_lattice_bounds`), both ends inclusive; no float is computed on the way.
- D80.2 (agent default, unruled: as-is §3c): precision is derived, `max(digits of the larger bound's lattice integer, scale, 1)`; the type is `decimal128(precision, scale)`; a precision above 18 is refused. No `precision` parameter.
- D80.3 (B5, B6): SQLite stores exact TEXT; JSON and `stream_dict` hold the text form (a JSON number would drop the scale).

- AC80.1 (unit, `tests/test_1_catalog.py`, the corpus): the catalog holds `decimal` with `min`, `max` (number, required), `scale` (int, default 2), engines NumPy and Spark. Each exactly one record: `scale` 19 or −1 `out_of_domain` at `<c>.scale`; `scale` 1.5 or `True` `wrong_type` there; `min` 0, `max` 10**17, `scale` 2 (precision 20) `out_of_domain` at `<c>.max`; `min` 0.001, `max` 0.009, `scale` 2 (no lattice point) `out_of_domain` at `<c>.max`; `min` above `max` `out_of_domain` at `<c>.max`; on Spark only, a lattice width above 2**53 `out_of_domain` at `<c>.max`.
- AC80.2 (unit, `tests/test_0_np_core.py`): `min` 0, `max` 1000, `scale` 2 gives type `decimal128(6, 2)` and `decimal.Decimal` values with exponent −2 within the bounds; `min` −0.05, `max` 0.09 gives `decimal128(2, 2)`; `min` 0, `max` 0.03 at 10^4 rows gives exactly the values `0.00, 0.01, 0.02, 0.03`.
- AC80.3 (unit, same file): `min` 0, `max` 10**15, `scale` 2 gives `decimal128(18, 2)` and over 10^4 rows the hundredths take more than 8 distinct values (float64 spacing at 10^15 is 0.125, so a float on the way gives at most 8).
- AC80.4 (integration, `tests/test_5_files_write_batch.py`, `tests/test_6_stream_objects.py`): pandas dtype `pd.ArrowDtype(pa.decimal128(p, s))`; Parquet read with `pyarrow.parquet.read_table` keeps `decimal128(p, s)` and the values; CSV, JSON lines, SQLite (TEXT) and `stream_dict` hold the text with exactly `scale` digits (`"12.30"`); nulls as in AC79.4.
- AC80.5 (unit, `tests/test_3_spark_generator.py`): `SparkGenerator` gives `DecimalType(p, s)` with values on the lattice and within the bounds.
- AC80.6 (unit, the corpus; B16): the modifiers as AC79.7.
- AC80.7 (unit): benchmark rows `decimal` at 1M and 10M; a seed-42 golden in `GOLDEN_SHA256`.
- AC80.8 (main-thread ruling B21; unit, the corpus and `tests/test_2_data_generator.py`): a `compose` with `pattern` `x|x|x`, `slot` `x` and parts `date`, `timestamp`, `decimal` gets no record on NumPy; for one key and seed its first three rows equal literals pinned in the test, each part in D79.3's form (`YYYY-MM-DD|YYYY-MM-DDTHH:MM:SSZ|` and the decimal with its `scale` digits).

### FR81 — An fk that accepts nulls (`DataGenerator` only)

Operator's words: backlog provenance "fk que aceita nulo (Recomendado)"; outcome: "an fk column accepts null_rate, so a child row may have no parent. Lands with a 1M/10M benchmark row and seeded goldens (ADR 0003)."

- D81.1 (main-thread ruling B11; G3 withdrawn for Spark): `null_rate` on an fk is accepted by `DataGenerator.from_dataset`; Spark keeps the refusal (no Spark column takes a modifier; keys come from a non-nullable `mapInPandas` schema). `anomaly_rate` and `anomaly_values` stay refused on an fk. The guarantee: every non-null fk value exists in its parent.
- D81.2 (B11): which modifiers a method refuses is per-method catalog data (pk: the four keys; fk: the anomaly keys; correlated methods: the three modifiers; the new methods: the anomaly keys); `_excluded` names no method.
- D81.3 (agent default, unruled): the benchmark row is the `fk` row with `null_rate` 0.1, judged as a modifier row; the seeded golden is a pinned literal re-derived from `Keys.gen_fk` and the column's null stream (ADR 0004), since `GOLDEN_SHA256` omits keys.

- AC81.1 (unit, the corpus): `au_null_rate_on_fk` gets no record on NumPy; on Spark it keeps `unknown_param` at its `null_rate` path; `rl_anomaly_values_on_fk` and the anomaly-rate twin keep `unknown_param` on both; a grep: `_excluded` in `spec_validator.py` holds no method name.
- AC81.2 (integration, `tests/test_8_consistency.py`, read back from Parquet and CSV in `tmp_path`): `customers` 1000 rows, `orders` 5000 rows with an fk referencing `customers.customer_id` and `null_rate` 0.2, seed 1 and seed `None`: every non-null order fk is in the customer pk set; with seed 1 the null count equals the oracle's null-mask count and the non-null rows hold the values the same dataset without `null_rate` gives at those rows.
- AC81.3 (unit, `tests/test_3_spark_generator.py`): that document on `SparkGenerator.from_dataset` raises `SpecValidationError` with `unknown_param` at `tables.orders.columns.customer_id.null_rate`; the record's `fix` names `DataGenerator.from_dataset`, and the same document builds there (the fix applied).
- AC81.4 (unit, same consistency file): the first 8 values of that fk at seed 5 equal a literal holding `None`s, derived from the oracle; every fk assert of the file without `null_rate` keeps its assert line.
- AC81.5 (unit, `tests/test_benchmarks.py`): the modifier rows hold the `fk` with `null_rate` at 1M and 10M.

### FR82 — `date_text` with time directives at the date-only speed class

Operator's words: backlog `dates-time-directives-perf` (operator, 2026-11-11: "Ratify as proposed (Recommended)"); ruling 30: "`gen_dates`: formato com hora é hoje ~14x mais lento que só data (medido em 1 M de linhas: 3,35 contra 47,1 milhões de linhas/s), por causa de um laço por linha." → "Aprovar as duas (Recommended)".

- D82.1 (as-is §3e): the cause is full-width arithmetic over every row (unit conversions, field arrays, 14 digit columns), not a Python loop; the date-only path renders each distinct day once. `gen_dates` renders each run of directives once per distinct day or second of day and gathers; the date-only shortcut folds into the same function; when the distinct count exceeds the rows, it formats directly.
- D82.2 (agent default, unruled): the speed target is a number read from the Benchmarks run of this candidate's push (B22), not a gate: about 6x today's tree at 1M rows (as-is §3e: 0.238 s to about 0.040 s, 4.2 to about 24 rows/µs, probe env above).

- AC82.1 (unit, `tests/test_2_data_generator.py`, `tests/test_0_np_core.py`): `test_golden_seeded_output[date_text]` and `test_gen_dates_equals_per_row_utc_strftime` pass with literals unchanged; the latter gains the formats `%Y-%m-%d %H:%M:%S`, `%H:%M`, `%d/%m/%Y %H`, `%Y%m%d%H%M%S` over `1901-01-01`..`2300-12-31` and `1969-12-31`..`1970-01-02`, and a size below the distinct count; each equals the per-row UTC `strftime`.
- AC82.2 (unit, `tests/test_benchmarks.py`; the speed: a read of the Benchmarks run of this candidate's push, B22): the inventory gains a `date_text` row with `date_format` `%Y-%m-%d %H:%M:%S` at 1M and 10M; it passes the existing 1.3x base gate; the closure summary quotes D82.2's target and names that run as where the measurement is read.

### FR83 — The writer contract: two modes, overwrite removes only the writer's files

Operator's words: ruling 26 (Origin).

- D83.1 (agent default, unruled: G1): the modes are exactly `overwrite` (default) and `append`, on every format and on `start`; any other value is refused by `FileWriter.mode()` with `RandEngineError`; the SQLite-only check leaves.
- D83.2 (B12): a writer owns, per shape: a single file, its path; a `numFiles` folder, the files named `part_<8 hex>-<4 hex>-<4 hex>.<ext>` with the current extension; a stream folder, `part-<uuid4>.<ext>`; SQLite, the table named by `table`. One matcher decides it. Overwrite of a folder puts the new parts in place, then removes the regular files it owned before; every other entry stays (a foreign file, a subfolder, a link, a part of another extension). A stream `start` in overwrite removes its owned parts before the first microbatch. A symlinked destination folder is written into, never replaced. A failure raised while the new parts are moved in removes the parts already moved (their names are new), so the destination holds what it held and the error is raised (B24); what stays non-atomic, and documented, is a process killed between the move and the removal of the earlier parts, and a failure raised during that removal; a single-file overwrite stays atomic.
- D83.3 (main-thread ruling, record "Answered via inspection", intake 267, 268): a destination of the wrong shape is refused with `RandEngineError` by one helper, before anything is written; an operating-system failure (permission, disk) stays `OSError` (`docs/errors.md:6-11`).

- AC83.1 (unit, `tests/test_5_files_write_batch.py`, `tests/test_5_files_write_stream.py`): `mode(m)` raises `RandEngineError` for `ignore`, `errorifexists`, `apend`, `replace`, `""`, `None`, on the batch and the stream writer, and the destination does not exist after; `overwrite` and `append` are accepted for csv, json, parquet and sqlite; a grep: `_writer_batch.py` holds no mode check.
- AC83.2 (unit, batch file): a `numFiles=2` overwrite onto a folder holding two earlier parts, `keep.txt`, `part_original.csv`, a subfolder with a file, a link and a part of another extension leaves exactly the two new parts plus every foreign entry byte for byte; the read-back has the asked rows; `append` keeps the earlier parts; a failure injected at the move of a part raises it and leaves the destination's bytes as before (B24).
- AC83.3 (unit, stream file): the same for `start` and its `part-<uuid4>` names.
- AC83.4 (unit, batch file): a `numFiles` overwrite onto a symlinked folder keeps the link, writes its parts into the target and keeps the target's foreign file.
- AC83.5 (unit, both files): `numFiles` onto a regular file (both modes), a single-file save onto a folder and `start` onto a regular file each raise `RandEngineError` and leave the destination unchanged byte for byte.
- AC83.6 (unit, batch file): a SQLite overwrite replaces only its table; another table of the same database keeps its rows.
- AC83.7 (no test; a grep, intake 266): `shutil.rmtree` and `os.rmdir` under `rand_engine/file_handlers/` act only on the writer's own staging folder; `_remove` and `_commit_directory` are gone.
- AC83.8 (no test; a read): `docs/3_WRITING_FILES.md`, `writer.py` (`mode()` docstring), `_writer_stream.py:72` and the `save()` and `start()` Raises sections state D83.1-D83.3, the rollback and the two non-atomic cases of D83.2 included (as-is §3f: `docs/3_WRITING_FILES.md:68,70-71,128,130-131`, `writer.py:48-49` become false); `docs/compatibility.md` "Move from 0.8 to 1.0" gains the closed modes, what overwrite now leaves and the three refusals.

### FR84 — The lock on pandas 3

Operator's words: ruling 25 (Origin); "The verify duration on pandas 3 is measured and recorded when the lock moves."

- D84.1 (B13): the lock job runs first and alone (wave 0); its hand-back records the `verify:` duration on pandas 3.
- D84.2 (as-is §3g): constitution invariant 11 asks nothing: the range `pandas >=2.2,<4` (`pyproject.toml:42-44`, Tech Stack `ARCHITECTURE.md:22`) does not change and the Tech Stack names no lock version; CI legs install by fresh resolve, and the Ubuntu 3.11 leg keeps the 2.2.0 floor.

- AC84.1 (no test; a diff): `poetry.lock`'s `pandas` block names a 3.x version, only it and the blocks it drags change; `git diff` of `pyproject.toml` and `.github/workflows/` against the base is empty.
- AC84.2 (no test; the hand-back and the closure summary): the `verify:` line exits 0 with pandas 3.x in the shared venv; its measured duration is recorded beside the last pandas 2.2.3 `verify:` duration, each with its log path.

### FR85 — `integer` is int32 by default on both engines

Operator's words: ruling 31: "… sem `int_type`, o DataGenerator devolve int32 e o SparkGenerator devolve int64 (bigint), então o mesmo spec gera schemas diferentes nos dois. Unifico o padrão em int32 nos dois? No DataGenerator nada muda; no Spark a coluna padrão passa de bigint para int, e quem precisa de 64 bits escreve `int_type: int64`." → "int32 nos dois (Recommended)" (measured: int64 takes 76 MiB against 38 MiB at 10M rows).

- D85.1 (B7): the default comes from one authority, the `NPCore.gen_ints` signature, filled by `SparkGenerator.get_df`; `SparkCore.gen_ints` is untouched; the catalog's Spark `defaults` overlay and its merge (`catalog.py:142`, `spec_validator.py:495`) leave.
- D85.2 (agent default, unruled: G5): a bound outside int32 without `int_type` is refused with a fix that names `int_type`.

- AC85.1 (unit, `tests/test_3_spark_generator.py`): no `int_type` gives `IntegerType`; `int_type: "int64"` gives `LongType`; NumPy stays int32 (`tests/test_1_catalog.py:133,226` unchanged).
- AC85.2 (unit, the corpus): `au_int32_overflow` gets `out_of_domain` at `a.max` on Spark too; on both engines its `fix` names `int_type`, and with `int_type: "int64"` applied the spec gets no record.
- AC85.3 (no test; a grep and a diff): no `defaults` key in the catalog and no defaults merge in `spec_validator.py`; `git diff` of `SparkCore.gen_ints` is empty.
- AC85.4 (no test; a read): `docs/2_SPARK_GENERATOR.md`, `skills/rand-engine/SKILL.md` and `docs/compatibility.md` ("Move from 0.8 to 1.0") gain the sentence that `integer` without `int_type` is int32 on both engines; no docs sentence states int64 today.

### FR86 — The record rule and true fix texts

Operator's words: ruling 27 (Origin).

- D86.1 (ruling 27): no record's `message` starts with its `path` (a record with an empty path is exempt); one test judges every emitter: `check`, `check_dataset`, `RandSpecs.from_schema`.
- D86.2 (agent default, unruled): a fix is true when the spec with the fix applied gets no record; each fix test holds the corrected spec and asserts the fix field names the key it changes.

- AC86.1 (unit, `tests/test_1_spec_errors.py`): over the wrong corpus on both engines, the dataset corpus and the `from_schema` refusals (intake 386: an override naming no field), no record's message starts with its path.
- AC86.2 (intake 352; unit, same file): the `duplicate_output` record's message holds the duplicated output name and the earlier column's key, and the renamed spec-level key's record holds the old key (values taken from the spec).
- AC86.3 (intake 387; unit, `tests/test_1_dataset.py`): `{"tables": {...}, "k": 1}` gets one `unknown_param` at `k`, `column` `None`, whose message's first character is not whitespace.
- AC86.4 (intake 388; unit, `tests/test_2_data_generator.py`): `cannot_generate` for anomaly values that cannot keep the column's dtype has a `fix` naming `anomaly_values`, and the column with values of its dtype constructs; its message does not hold the raised exception's class name; `docs/errors.md`'s first list states it.
- AC86.5 (intake 393; unit, the corpus): the `legacy_kwargs` fix of the 0.8 fk (`rl_legacy_kwargs_on_a_0_8_fk`) names `references`, and the dataset it describes gets no record from `check_dataset`.
- AC86.6 (intake 396; unit, the corpus): on Spark, `null_rate`, `anomaly_rate`, `anomaly_values` or `apply` on a `pk` has a fix that does not name `DataGenerator`, and the spec without the key gets no record; an anomaly key on an fk the same; `apply` on an fk names `DataGenerator` and the spec builds there; `null_rate` on an fk: AC81.3. `docs/errors.md:117` follows the code.

### FR87 — The record pass

Operator's words: none beyond rulings 26 and 27 (Origin). Each line: intake record, then its AC. 266-268 are AC83.5 and AC83.7; 386-388, 393, 396 are FR86; 312 is closed with no work (B15: rc-11's `327ff3a`, `999298b` removed the cause; a message pin is not written).

- AC87.1 (300; no test, a read): `docs/2_SPARK_GENERATOR.md` and `docs/compatibility.md` say a Spark seed reproduces `pk` and `fk` only, `date`, `timestamp` and `decimal` included among the unseeded columns.
- AC87.2 (363; unit, `tests/test_8_consistency.py:206`): the stream half of `test_event_time_fk_is_seeded_and_continuous_through_parts_and_streams` streams from a copy of the dataset whose `orders` table has `rows` 2, so its records cross microbatches; with `stream_dict`'s `offset += size` set to `offset += 0` it fails (the reviewer's revert check).
- AC87.3 (365; no test, a grep): one attribute name marks a `from_dataset` generator in `data_generator.py` and `spark_generator.py`.
- AC87.4 (366; no test, a grep; agent default, unruled: as-is keeps it, rc-11 PLAN §2.1 allows the splat): `references` is matched by name only at the two sites intake 366 names; no new site.
- AC87.5 (371; drift test, a grep): the table-name pattern is one constant of `rand_engine/validators/dataset.py`, imported by `scripts/catalog_artifacts.py`; the generated schema is byte-identical.
- AC87.6 (372; integration, `tests/test_9_cli.py`): a refused file stem (`CON.json`, `orders.v2.json`) prints the record the dataset check gives a table of that name, and the device and alphabet cases have different `fix` fields.
- AC87.7 (375; integration, same file): `[1, 2]`, `null`, `{}` and `{"tables": []}` without `--rows` exit 1 with one line per record of `check`; a valid column map without `--rows` still exits 2.
- AC87.8 (376; integration, same file): every refused-run test asserts the out directory does not exist; `git grep -n "iterdir()) == \[\]" tests/test_9_cli.py` prints nothing.
- AC87.9 (379; unit, `tests/test_docs.py`): a derivation partition with `columns` made optional in `TABLE` flips the schema's `required` and `TableSpec`'s `Required` together; `types()` overlays only the value type.
- AC87.10 (382; integration, `tests/test_9_cli.py`): a file of invalid UTF-8 bytes joins the unreadable-file loop: exit 1, one `error:` line.
- AC87.11 (391; no test, a grep): `cli.py` sets the stdout handler under `if hasattr(sys.stdout, "reconfigure"):`; the escape tests pass unchanged.
- AC87.12 (398; main-thread ruling B18): no change. `rand_engine/__init__.py:3-7` imports both generators, so `import rand_engine` alone loads NumPy (probed on this tree: 0.395 s) and a lazy import in `cli.py` saves nothing; the closure summary records the `rand-engine list` start time (0.46-0.52 s, researcher's as-is §7).
- AC87.13 (400; integration, `tests/test_9_cli.py:120`): the cp1252 console test gains `generate` with a CJK `--out`: exit 0, every table file written, the paths printed escaped.
- AC87.14 (401, B8): the ADR of AC88.1 says the crc32 collision refusal's code is `stream_collision`.
- AC87.15 (402; a read): ADR 0005's `measured_by` is repaired in place (`chore(adrs): repair`): 6 corpus rows on both engines plus the fix test, 13 tests.
- AC87.16 (403; unit, `jsonschema`): the schema refuses an fk in a plain column map, as `check` does; `rows: 2.0` stays a library refusal only (2.0 is an integer to a JSON Schema, intake 329).
- AC87.17 (404; integration, `tests/test_9_cli.py`): `generate --rows -1` exits 1 with one `error:` line and the `--out` directory does not exist.

### FR88 — Closure

- AC88.1 (a read of `specs/ADRs/decisions.jsonl`): a proposed ADR, written by `dd-sw-engineer-sr` at the PLAN stage (`docs(adr): propose`), amends 0004: the one-uniform sampler of four methods, the weight domain (D78.1), the chunk-invariant list as it then stands, the values that moved once and the sentence of B8; its `measured_by` names the tests of AC78.1-AC78.5, the chunk test by its new name; `amends` is set by the main thread at acceptance (intake 345); the operator accepts it at closure.
- AC88.2 (same): a second proposed ADR amends 0005: `null_rate` on an fk through `DataGenerator.from_dataset`, the guarantee "every non-null fk value exists in its parent", Spark's refusal; `measured_by` names AC81.1-AC81.4; accepted by the operator at closure.
- AC88.3 (same; main-thread ruling B17): a third proposed ADR amends 0003: `date`, `timestamp` and `decimal` on both engines, the type each engine gives and the one text form (D79.3); `measured_by` names the tests of AC79.3, AC79.4, AC79.6, AC80.4, AC80.5; accepted by the operator at closure.
- AC88.4 (a diff read): the reconcile writes the Direction line this SPEC states (below) into `specs/constitution.md`, as rc-11 did for invariant 4 (`99f0114`).
- AC88.5 (a diff read): the `gen_*` bodies changed are exactly `NPCore.gen_distincts_prop`, `SparkCore.gen_distincts_prop`, `NPCore.gen_dates` and `PyCore.gen_distincts_map_prop`, each in the operator's style (2-space indentation, one-line guards); `StreamHandler` and every other `gen_*` body are unchanged.
- AC88.6 (unit, the drift tests in `tests/test_docs.py`; a read): `docs/1_DATA_GENERATOR.md`, `skills/rand-engine/SKILL.md`, `rand_engine/llms.txt`, the schema and the types are regenerated by `scripts/catalog_artifacts.py`; `CHANGELOG.md` `[Unreleased]` has one bullet in the user's words per FR78-FR86, no id; every docs sentence about 0.8 or 1.0 is written after a probe on that tree (rc-10 ruling M32).
- AC88.7 (closure memory pass, `pe`): `release.py memory` records the pass over `generation-methods`, `data-generator`, `spark-generator`, `writers-and-streaming`, `pk-fk-constraints`, `rand-spec-grammar` (`spark-generator.md:28` and `rand-spec-grammar.md:37` lose the int64 default), `benchmarks` (deleting the removed 1.5x sibling rule, `benchmarks.md:33`, and `specs/memory/QUALITY.md:37`'s sibling clause), `get-started-cli`, `documentation`; the five Origin entries exit as delivered to 0.8.2.

Constitution (B9): this SPEC states the revised Direction line, the authority the code is written against, and the reconcile writes it into `specs/constitution.md` (AC88.4): the line "The NumPy single-node engine comes first; `SparkGenerator` gets nothing new." becomes "The NumPy single-node engine comes first; `SparkGenerator` gets nothing new beyond the `date`, `timestamp` and `decimal` columns." Read against the rulings, no invariant's wording becomes false: invariant 4 still lists what a value depends on (a new sampler moves values, not their inputs; an fk's null mask comes from its own column stream), and its chunk clause names ADR 0004, which AC88.1 amends; invariant 5 holds (the writer still writes exactly the asked rows, format, compression and file count; files it did not write are not its output); invariant 11: D84.2; invariant 12: the Origin.

## Asserts this candidate changes

Each existing test or pinned literal below is re-pinned, moved or removed. **The operator's approval of this SPEC is the order for exactly these rows**; no other assert moves.

| test or literal | change | ordered by | the rule after |
|---|---|---|---|
| `tests/test_0_np_core.py:351-370`, three `gen_distincts_prop` value pins (names say "080") | re-pinned from AC78.4's oracle; names drop "080" | rulings 30, 33 | AC78.4, the 0004 amendment |
| `tests/test_0_np_core.py:819-822` `test_gen_distincts_prop_injected_rng_golden` | hash re-pinned | ruling 33 | AC78.4 |
| `tests/test_0_np_core.py:566-567` `poisson`, `zipf` injected-rng hashes | re-pinned | ruling 34 | AC78.4 |
| `tests/test_2_data_generator.py:573,574,577,584` `GOLDEN_SHA256` `poisson`, `zipf`, `weighted_choice`, `weighted_choice_map` | re-pinned | rulings 33, 34, 35 | AC78.4 |
| `tests/test_0_py_core.py:377,415` `map_prop` value pins | re-pinned | ruling 35 | AC78.4 |
| `tests/fixtures/f1_corpus_wrong.py:98` `au_float_weights` (`wrong_type` at `c.weights`) | moves to the right corpus | backlog "Pesos fracionários (Recomendado)", ruling 33 | AC78.1 |
| `tests/fixtures/f2_seed_oracle.py` `THIRTEEN` and `tests/test_2_data_generator.py:823-824` (named "thirteen") | gains `poisson`, `date`, `timestamp`, `decimal`; the name drops its count | ruling 34; D78.3 | AC78.5, the 0004 amendment |
| `tests/fixtures/f1_corpus_wrong.py:92` `au_null_rate_on_fk` | accepted on NumPy; Spark record kept | backlog "fk que aceita nulo (Recomendado)", B11 | AC81.1, the 0005 amendment |
| `tests/fixtures/f1_corpus_wrong.py:94` `au_int32_overflow` (`spark=None`) | Spark gets `out_of_domain` at `a.max`; fix names `int_type` | ruling 31 | AC85.2 |
| `tests/test_1_catalog.py:50` `SPARK_OVERLAY["integer"]["defaults"]` | removed | ruling 31 | AC85.3 |
| `tests/test_3_spark_generator.py:479,487` the 2**53 width specs | gain `"int_type": "int64"` | ruling 31 | AC85.1 |
| the Spark method-set literal of `tests/test_1_catalog.py::test_engines_name_spark_exactly_for_the_spark_methods` | gains `date`, `timestamp`, `decimal` | rulings 28, 29; B9 | the revised Direction line |
| `tests/test_5_files_write_batch.py:764-771` params `ignore`, `errorifexists` | leave this test for AC83.1; `overwrite` stays and asserts the earlier parts gone | ruling 26 | AC83.1, AC83.2 |
| `tests/test_5_files_write_stream.py:234` `test_overwrite_start_clears_a_folder_holding_a_subfolder` | the subfolder stays, the owned parts go; renamed | ruling 26 | AC83.3 |
| `tests/test_5_files_write_batch.py:1195` `test_numfiles_overwrite_onto_a_symlinked_folder_replaces_the_link…` | the link stays, the parts land in its target, `old.txt` stays; renamed | ruling 26 | AC83.4 |
| `tests/test_5_files_write_batch.py:1155` SQLite `.mode("replace")` attempt | the `mode()` call moves inside `pytest.raises` | ruling 26 (G1) | AC83.1 |
| `tests/test_1_spec_errors.py:125-129` `test_every_corpus_line_holds_its_path_exactly_once` | replaced by AC86.1's test | ruling 27 | AC86.1 |
| `tests/test_benchmarks.py:326-332` `test_committed_benchmark_artifact_has_every_inventory_row_at_1m_and_10m` | compares the record with the inventory minus one named set, in the test file, of the rows added since the recorded head; each job that adds a row adds its key there | this approval (B22) | the first job of the next candidate records the Benchmarks run of this candidate's push, moves the two pinned commits and empties the set |
| `tests/test_1_catalog.py:130-138` `test_optional_parameters_of_the_ordinary_methods_have_their_signature_default_literally` | the literal gains `("date", "date_format"): "%Y-%m-%d"`, `("timestamp", "date_format"): "%Y-%m-%d"`, `("decimal", "scale"): 2` | rulings 28, 29 | AC79.1, AC80.1 |
| `tests/test_benchmarks.py:50-59` `test_modifier_benchmark_inventory_is_literal` (`MODIFIERS`, `MODIFIER_LIMIT`) | gains the fk `null_rate` row (`{"method": "fk", "null_rate": 0.1}`) at the existing `null_rate` limit 1.75 | backlog "fk que aceita nulo (Recomendado)"; D81.3 | AC81.5 |
| `tests/test_1_spec_validator.py:66-71` `test_corpus_holds_35_probe_specs_and_the_ledger_repros` (`FIXTURE_CASES`, `AUDIT_CASES`, `LEDGER_BUGS`) | re-pinned to the counts after the rows FR78 and FR81 move (`au_float_weights`, `au_null_rate_on_fk`) and the rows FR78-FR81, FR85 and FR86 add; the number is the job's, and a name stating it follows | this approval | the corpus itself |
| `tests/test_5_files_write_batch.py:687-717` `test_directory_commit_failure_rolls_the_old_destination_back` | the injected failure moves from the folder swap to the move of a part; its count of moves (`len(moves) >= 3`) is re-pinned; its asserts on the destination stay | ruling 26; B24 | D83.2, AC83.2 |
| `tests/test_8_consistency.py:206` `test_event_time_fk_is_seeded_and_continuous_through_parts_and_streams`, its stream half (`:220`) | streams from the 2-row copy | intake 363 (this approval) | AC87.2 |
| `tests/test_9_cli.py:422-550`, the 8 sites `not exists() or iterdir() == []` (intake 376 counted 9 from `:400`) | `not exists()` | intake 376 (this approval) | AC87.8 |

Every other fk assert keeps its line; a nullable fk adds partitions, never a `dropna()` on an existing assert (as-is §3d proposed it; it would loosen them).

## Replaces

- The list of sum(weights) items in `NPCore.gen_distincts_prop`, `SparkCore.gen_distincts_prop`, `PyCore.gen_distincts_map_prop`, and the int-only weight rule → one-uniform sampling of relative weights (REBUILD). Consumers: every seeded value of the two methods.
- `_alias_draw`'s two draws per row → one uniform number per row (REBUILD); `poisson` and `zipf` seeded values move.
- `gen_dates`'s day-index shortcut and full-width time path → one run-table lookup (REBUILD).
- Any mode string accepted and read as overwrite, and the SQLite-only mode check → two modes refused in `mode()` (DELETE, REBUILD). Consumers: `docs/3_WRITING_FILES.md`, the skill.
- Overwrite emptying the folder, the atomic folder swap `_commit_directory`, `_remove`/`rmtree`, the `_part_path` loop, a `numFiles` overwrite replacing a regular file or a symlinked folder → owned-file matching (DELETE, REBUILD).
- Raw `IsADirectoryError` and `FileExistsError` on a wrong-shaped destination → `RandEngineError` (REBUILD).
- `_excluded`'s by-name `pk` → per-method catalog data (REBUILD); an fk's `null_rate` refusal on NumPy leaves.
- The Spark `integer` default int64 (catalog `defaults` overlay and merge) → int32 from `NPCore.gen_ints` (DELETE).
- AC75.5's "the line holds its path exactly once" and `from_schema`'s `"{name}: "` prefixes → "the message does not start with its path" (REBUILD).
- A `cannot_generate` message carrying the class name with no fix, and the false Spark and `legacy_kwargs` fixes → true fixes (REBUILD).
- The int-only weight sentences of the docs → D78.1.

## 5. Constraints and risks

| risk | control |
|---|---|
| A folder overwrite is no longer atomic | B12, B24: a raised failure rolls back; a killed process or a failed removal is documented (AC83.8); a single file stays atomic |
| Two trees on different locks flip the shared venv's pandas | B13: the lock lands alone first; later trees are cut on it |
| `weighted_choice` is 2.3-2.7x its base at 1M; `weighted_choice_map`'s generator 1.55x at 1M and 1.17x at 10M (B23's probe) | B1's named set, ruling 33; whether the `weighted_choice_map` rows join it is asked at approval (B23); any other row above 1.3x stops the job |
| ADR 0003 (accepted) says `SparkGenerator` gets nothing new | this SPEC revises the Direction line (B9) and a third proposed ADR amends 0003, accepted by the operator at closure (B17, AC88.3) |
| `pandas` 2.2.3 `read_parquet` reads decimal as `object` | the floor leg reads back through `pyarrow.parquet.read_table` |
| A Spark lattice wider than 2**53 loses exactness in `rand()` | refused on Spark (AC80.1) |
| `setuptools-ghsa-xmj3-open-on-master` (CRITICAL) stays open on the default branch | closes at the 1.0.0 promote |

## 6. Operator rulings at approval

2026-12-15T00:37Z (2026-12-14 local), one call, three answers (verbatim; grill record `.dadaia/reports/rand-engine/2026-12-13T202226Z-main-thread-grill-rc12-gaps.md`, rulings 36-38). Approved at wt-rc HEAD `0af8fd6` (SPEC `b494b8d`; PLAN and job files `0af8fd6`).

1. Ruling 36, the SPEC and the PLAN, with the asserts table (item 2 below), the Direction line (item 3) and the correction of ruling 30's cause and factor (B26; the approval by name of ruling 30 stands): "rc-12 (as lacunas antes da 1.0): aprova o SPEC e o PLAN? São 11 requisitos em 14 jobs e 78 tarefas: pesos fracionários num amostrador único; métodos novos `date`, `timestamp` e `decimal` (pandas, Parquet e Spark); fk que aceita nulo (só no DataGenerator); `date_text` com hora mais rápido; writers só com os modos `overwrite` e `append`, e overwrite apagando só o que o writer escreveu; lock em pandas 3; `integer` int32 nos dois motores; mensagens e textos de correção. A aprovação também ordena: (a) as 24 linhas da tabela de asserts que mudam (os valores com seed de `weighted_choice`, `weighted_choice_map`, `poisson` e `zipf` mudam uma vez; os testes dos writers passam a exigir que arquivos alheios fiquem); (b) a linha Direction da constituição: SparkGenerator não ganha nada novo além das colunas `date`, `timestamp` e `decimal`; (c) sobrescrever uma pasta deixa de ser atômico: uma falha durante a troca é revertida, mas um processo morto no meio pode deixar partes antigas ao lado das novas (documentado). Correção minha: na pergunta 30 eu disse que `gen_dates` era lento por um laço por linha e ~14x; o medido é aritmética vetorizada e ~6x em 1 M de linhas." → "Aprovar SPEC e PLAN (Recommended)".
2. The "Asserts this candidate changes" table: approved by ruling 36 (a); the approval is the order for exactly its 24 rows.
3. The revised Direction line: approved by ruling 36 (b); its ADR (the 0003 amendment) is accepted at closure.
4. Ruling 37, the `weighted_choice_map` rows (B23, D78.4): "Benchmark, linha `weighted_choice_map`: com o amostrador único (sua decisão 35), o gerador mediu 22,0 → 34,2 ms por 1 M de linhas (1,55x; em 10 M, 326 → 382 ms, 1,17x), acima do limite de 1,3x contra a 0.8.1. Sua decisão 33 tirou só `weighted_choice` dessa comparação. As linhas de `weighted_choice_map` também saem da comparação com a 0.8.1 até existir a tag 1.0.0?" → "Sair, como weighted_choice (Recommended)". The named set of the base comparison holds the `weighted_choice` and `weighted_choice_map` rows at 1M and 10M.

Not part of this candidate's approval, ruling 38 (B25): "`RandSpecs.from_schema` (fora do rc-12): hoje uma coluna Arrow de data ou de timestamp sem fuso vira `date_text` (texto), e decimal128 ou timestamp com fuso são recusados. Com `date`, `timestamp` e `decimal` existindo, mapear para eles muda o tipo que `from_schema` devolve; depois da 1.0 isso seria quebra. Mapeio os tipos Arrow para os métodos nativos antes da 1.0, numa candidata seguinte?" → "Mapear antes da 1.0 (Recommended)"; an operator demand for the next candidate's SPEC `Origin`.

Operator rulings at closure: 2026-12-24, one call, four answers (verbatim; the same grill record, section "Operator rulings at closure", rulings 39-42).

5. Ruling 39, the approval by name under constitution invariant 12 of the five v0.6.4 `SparkCore` bodies changed beyond the four named in the Origin (section 7, Invariant 12): `SparkCore.gen_distincts`, `SparkCore.gen_ints`, `SparkCore.gen_ints_zfilled`, `SparkCore.gen_unix_timestamps` and `SparkCore.gen_dates`, each approved by name: "A rc-12 está pronta e revisada; o único bloqueio é a regra de que as funções originais da 0.6.4 só mudam com sua aprovação por nome. Cinco funções do SparkCore mudaram além das quatro que você já aprovou: gen_distincts, gen_ints, gen_ints_zfilled, gen_unix_timestamps e gen_dates. A mudança corrige erros do Spark com nomes de coluna com crase ou ponto e com coluna choice chamada 'id'. O estilo foi mantido. Você aprova as cinco?" → "Aprovar as cinco (Recomendado)".
6. Ruling 40, ADRs 0006, 0007 and 0008: "Aceitar os três (Recomendado)"; the main thread wrote the acceptance into `specs/ADRs/decisions.jsonl` (`7ef0ec2`).
7. Ruling 41, the behaviour changes ruled by the main thread during implementation (section 7), exactly the eight items it lists and the tests moved beyond the approved asserts table: "Durante a implementação decidi mudanças de comportamento que você ainda não viu. (1) Peso ou soma de pesos grande demais para float é recusado. (2) Mapa de colunas sem --rows sai com código 2 mesmo com defeito. (3) O overwrite de uma pasta remove as partes de mesma extensão dos dois writers, lote e stream. (4) Pasta por link simbólico só funciona no mesmo sistema de arquivos. (5) Se o primeiro arquivo falha numa pasta nova, sobra uma pasta vazia. (6) Lote com timestamp de fração de segundo sai com seis dígitos. (7) cannot_generate só traz correção quando a causa tem uma; inteiro além de int64 sugere mudar o limite. (8) Formato de data repetido ou vazio gera em vez de dar erro. Você confirma?" → "Confirmar todas (Recomendado)", its description: "Ficam como estão, documentadas. Inclui também os testes ajustados além da tabela que você aprovou; nenhum foi removido."
8. Ruling 42, intake 433, the duplicate CLI test: "Posso remover o teste test_generate_column_map_stem_refused_by_the_name_rule? Ele é um subconjunto do teste ao lado: mesmos três nomes e mesmos passos. Remover teste exige sua ordem." → "Remover (Recomendado)"; the removal is a task of the first job of rc-13, not of this candidate.

## 7. Rulings during implementation

The requirements above stay as approved (`specs/releases/AGENTS.md` §2: a candidate is never amended). Each line below states what was built where a ruling made during implementation moved a decision, an AC or a table row; each was read against the rc tree at `2a53e40`. Reasons: the grill record, section "Main-thread rulings during implementation", under each id (all 2026-12-15); intake numbers are `.dadaia/reports/rand-engine/0.8.2-rc4-intake.md`. Every line is a main-thread ruling; "agent default, unruled" marks a product decision the operator has not ruled.

Weights (FR78):

- D78.1, AC78.1 (B39; intake 443, B64 (3)): "finite" is judged in float64. Every weight converts to a finite float and the float64 sum of the weights is finite, so an int too large for a float (`10**400`) and a set whose float sum overflows (`{10**308, 10**308, 1}`) get `out_of_domain` at `<c>.weights`. For `weighted_choice_map`, the sum is judged once over every pair of the map, across categories. Agent default, unruled; settled by ruling 41 (1) (section 6).
- D78.1, AC78.2 (B36): a value with a zero weight is not in the pool on any engine, so the column type comes from the drawable values (`{1: 3, "a": 0}` gives int64).

Native columns (FR79, FR80):

- D79.3, AC79.4, AC79.5, AC80.4 (B43 (1), B45, replacing B43 (2)): the column's type alone decides whether the text form is written. `date32` and `timestamp("us", tz="UTC")` always render. A `decimal128` renders when its precision is at most 18 and its scale is not negative. Every other type (another unit or zone, a wider decimal, a negative scale) is written as before the candidate. A timestamp batch holding a sub-second value renders every row of that batch with six fraction digits (`2024-01-02T03:04:05.000002Z`), never truncated. A batch is one `maxRowsPerBatch` chunk or the whole file, so one file can mix both forms; only a user's transformer reaches this case, since `timestamp` draws whole seconds. Agent default, unruled; settled by ruling 41 (6) (section 6).
- AC80.3 (intake 448; J15.T7): the test compares the `min` 0, `max` 10**15, `scale` 2 column with the oracle's exact values (`oracle.decimal_values`), not with "more than 8 distinct hundredths", a premise true only near 10**15. `(-1000, 5)` gives `decimal128(6, 2)`: the precision reads the bound of larger magnitude (D80.2).

Nullable fk (FR81):

- AC81.1 (B56 (4); B53): the grep clause is built as behaviour. `test_the_refusal_rule_names_no_method` (`tests/test_1_spec_validator.py:342`) checks through `check()` that every (method, key) pair the catalog's `refuses` names gets `unknown_param`. `test_the_refused_pairs_table_is_the_catalogs` pins the literal `REFUSED`, and `_excluded` (`spec_validator.py:441-444`) reads only `Method.refuses`. `fk_takes_no_null_rate`, the twin of `au_null_rate_on_fk` generated by the wrong corpus's method-by-modifier comprehension, leaves that comprehension (`tests/fixtures/f1_corpus_wrong.py:417-418`).

Writers (FR83):

- D83.2, AC83.4 (intake 456, 457): a symlinked destination folder is written into only while its target is on the filesystem of the staging folder created beside the link. On another filesystem, the first move raises `OSError` and the target keeps what it held. Agent default, unruled; settled by ruling 41 (4) (section 6).
- D83.2, AC83.7 (intake 457): a part that fails to move onto a destination that did not exist leaves that destination as an empty folder (no `rmdir` outside the staging folder). Agent default, unruled; settled by ruling 41 (5) (section 6).
- D83.2 (intake 464): the one matcher `FileWriter._owned_parts` (`writer.py:43-50`, `part[_-]<8-4-4 hex>[-<4-12 hex>].<ext>`) owns both writers' part names. So a batch `numFiles` overwrite removes the stream writer's parts of the same extension, and a stream `start` overwrite removes the batch writer's. Agent default, unruled; settled by ruling 41 (3) (section 6).

Spark `integer` (FR85):

- D85.1 (B55 (1)): `SparkGenerator.get_df` passes every catalog parameter default that is not `None` (each read from the NumPy gen's signature) under the spec's own values, for every method. Of the 15 Spark methods, only `integer.int_type` differs from the Spark gen's own default.
- D85.2, AC85.2 (B55 (2)): the overflow record's `fix` names `int_type` while a wider type exists (below 64 bits); at 64 bits it is `change <name>`.

Records and fixes (FR86, FR87):

- AC86.4 (B30): a `cannot_generate` record's `fix` is the one its cause carries (`RandEngineError(message, fix=None)`). The anomaly values that cannot keep the dtype carry one (`rand_engine/main/_rand_generator.py:157`), and so does an fk child with no eligible parent (`rand_engine/core/_keys.py:131`, the `born_before` fix). Any other generation failure gets no fix. Agent default, unruled; settled by ruling 41 (7) (section 6).
- AC86.5 (B27): `rl_legacy_kwargs_on_a_0_8_fk`'s expected column is re-pinned to the true fix `{"method": "fk", "references": ANY, "skew": 0.5}` (`tests/test_1_spec_validator.py:263`); the codes assert is unchanged.
- AC87.4 (B31): not met as written. `references` is also read by name in `_legacy` (`spec_validator.py:93-94`), to write AC86.5's fix, and in the dataset rule (`:508-513`). The closure summary states it, and the repeated decider goes to the intake.
- AC87.7 (B57 (4), B62): `[1, 2]`, `null`, `{}`, `{"tables": []}` and `{"tables": null}` without `--rows` exit 1 with one line per record of `check`. A non-empty object that `is_dataset` does not take, whose `tables` value (if present) is an object, is a column map: without `--rows` it exits 2, valid or defective. This includes a column named `tables` whose object holds a text `method`, and a dataset whose key is misspelled `table` (`rand_engine/cli.py:58-61`).

Tests and literals moved beyond "Asserts this candidate changes" (each named in its `test(...)` commit; no test removed):

- B37, B38: `GUARD_SHA256` of `tests/test_5_file_batches_formats.py` is re-pinned twice (the sampler's columns, then `weighted_choice_map`), and the test is renamed `test_all_methods_csv_json_bytes_hash_to_the_pinned_literals` (`:491`). The output `README.md` shows for an executed block is rewritten to what the block prints.
- B53: `fk_takes_no_null_rate` (line under FR81). B54: `INT_RANGE_CASES` `int_range_8`, `int_range_9` (`tests/fixtures/f1_corpus_wrong.py:437`) get the NumPy record on Spark too.
- B27 (line under FR86). B32: `test_generate_column_map_stem_refused_by_the_name_rule` (`tests/test_9_cli.py:510`) loses its `startswith("error:")` clause. B35: `test_schema_accepts_every_valid_json_corpus_spec` becomes `test_schema_accepts_a_right_json_corpus_spec_exactly_when_it_needs_no_parent_table` (`tests/test_docs.py:1258-1265`), and its count pin stays.
- B46 (2): `NAMES` (`tests/test_1_catalog.py:18`) gains `date`, `timestamp`, `decimal`, and the method-count test is renamed `test_catalog_holds_exactly_the_twenty_four_methods`. B52 (1): `SPARK_OVERLAY` (`tests/test_1_catalog.py:55`) gains `"decimal": {"checks": {"decimal_lattice_spark": "decimal_lattice"}}`. B47 (1): `test_golden_seeded_output` hashes with `json.dumps(..., default=str)` (`tests/test_2_data_generator.py:605`); its seventeen literals are unchanged.
- B56 (4): `test_the_refusal_rule_names_no_method` (line under FR81). The `_MAP_080` names of `tests/test_0_py_core.py` are renamed to what they hold. The int32 overflow test compares `(path, "int_type" in fix)` (`tests/test_1_spec_validator.py:133`). The rollback fixture gains owned parts. The unseeded Spark frequency test follows its file's convention.

Plan shape (§2 Wave ranking) (B56 (1), B57 (5), B62):

- "One behaviour per job" and "at most eight tasks per job" were not held by the finding batch. The non-blocking findings of the Job 2 to Job 13 reviews were fixed inside rc-12 as Jobs 15 to 17, in one wave, grouped by disjoint write set (validators and NumPy core; Spark; writers, benchmark tool and CLI).
- Job 15's last tree also carried the residue of the Job 16 and Job 17 reviews, past the eight-task cap.
- Job 14 gained a fifth task after Jobs 15 to 17, so the pages state the final behaviour. The candidate has 17 jobs.

Invariant 12 (Origin bullet 3, D85.1, AC85.3, AC88.5) (B42; B57 (2)): not met as written. Five v0.6.4 `SparkCore` bodies beyond the four named also changed:

- `gen_distincts` gained one optional `weights` argument holding the one broadcast join (J7.T6). The REBUILD of `spark-column-name-with-backtick-or-dot-raises-in-text-gens` then rebuilt it: helper columns are named by a random token, and the value is set by `withColumn`.
- `gen_ints`, `gen_ints_zfilled`, `gen_unix_timestamps` and `gen_dates` changed through the same bug's draw seam: `_int_draw` and `_unix_draw` return a Column, and no gen reads its column back by name.
- Invariant 12 needs the operator's approval of each by name, which is asked at closure; given by ruling 39 (section 6). `StreamHandler` and every other v0.6.4 body are unchanged; the new `gen_date`, `gen_timestamp`, `gen_decimal` are added on both cores.

Bugs registered and resolved inside this candidate (B56 (2), B57 (1)-(3), B58, B59, B64 (1), B65):

- The candidate's bug-fixing, not the Bug window review, which judges rc-11's window. The records were appended and resolved on the rc tree, under the operator's standing ruling that a bug found late joins the rc (a departure from the hotfix-lane bullet of the bug law). The window review of the next candidate judges these fixes.
- `date-format-directive-rule-misses-repeat-and-empty` (MEDIUM, caused by `0.7.0-rc2/J4.T2`), fix `3f11816` (REBUILD of `_parse_date_bound`, after the revert of `b58ace5`). A format the parser cannot compile is one the bound does not parse under, so the ISO fallback applies. A repeated directive is accepted and rendered on both engines (`%Y %Y` gives `2020 2020`), and a bound written in such a format gets the existing `out_of_domain` at `start`/`end`. An empty `date_format` gives the empty text on NumPy, as on Spark. No refusal was added; the record's immutable `expected` field still states the withdrawn refusal, and its resolve text corrects it.
- `spark-column-name-with-backtick-or-dot-raises-in-text-gens` (MEDIUM, caused by `spark-timestamps-depend-on-timezone`), fix `08299bc`: a Spark column whose name holds a backtick or a dot generates on every gen that takes a name.
- `spark-distincts-column-named-like-a-frame-column-is-ambiguous` (MEDIUM, caused by `none`), fix `35a0679`, a pointer commit to the REBUILD `08299bc`: a `choice` or `weighted_choice` column named like a column the frame holds (`id`) replaces it in place.
