# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [1.0.0] - 2026-12-28

### Breaking changes

- **Breaking:** `seed` takes `None` or a whole number from 0; a list, tuple or bool is refused. Pass one whole number, and write `1` for `True`.
- **Breaking:** `anomaly_values` without `anomaly_rate` is refused; it was ignored. Add `anomaly_rate`, or remove `anomaly_values`.
- **Breaking:** `transformers()` takes a list or tuple of functions. Wrap a generator or set in `list(...)`.
- **Breaking:** a writer option of the wrong type, such as `force_ascii="no"`, is refused. Pass `True` or `False`; `timeout` and `trigger` take a number of seconds, 0 or more.
- **Breaking:** a `Decimal` or negative `timeout` is refused. Pass an `int` or a `float`, 0 or more.
- **Breaking:** `sep=None` is refused. Leave `sep` out to write commas.
- **Breaking:** `trigger` refuses a pause longer than the platform can sleep. Pass a shorter pause.
- **Breaking:** `numFiles` and `maxRowsPerBatch` must be below 2**63. Pass a smaller number.
- **Breaking:** a wrong call argument raises `RandEngineError`, not `TypeError`, `ValueError`, or an `OSError` such as `FileNotFoundError`, `PermissionError` or `FileExistsError`. Catch `rand_engine.RandEngineError`.
- **Breaking:** `RandSpecs.faker_pool` refuses a `seed` that is not `None` or a whole number from 0, and a `locale` that is not `None`, a locale name, or a list, tuple or dict of names; values such as `seed="x"` or `locale=True` were accepted. Pass a whole number, and a locale such as `"en_US"`.
- **Breaking:** `stream_dict` refuses a size of 0, which never returned. Use a size of at least 1.
- **Breaking:** an empty path is refused. On 0.8.1 `save("")` wrote the file `./.csv`, and `start("")` resolved to the filesystem root, where `overwrite`, the default, deleted files. Pass the file or folder name.
- **Breaking:** a `save` of one file needs a file name; `save(".")` and `save("out/")` wrote hidden files. End the path with a file name.
- **Breaking:** `get_df` refuses a size above the new memory budget, `max_memory` (`"1GB"` by default; `None` turns it off).
- **Breaking:** above the budget, `write`, `writeStream` and `stream_dict` work in chunks: `zipf` and `compose` values can differ from `get_df`, `transformers()` gets one chunk per call, and a column with a very rare second type can be refused.
- **Breaking:** above 100,000 rows, a stateful `apply` is also called on 100 extra rows, which shifts its values.
- **Breaking:** `stream_dict()` has no rate limit by default (it was 1 to 10 records per second), and a rate now pauses once per `size` records and one bound alone sets both.
- **Breaking:** an invalid `stream_dict` rate raises `RandEngineError`.
- **Breaking:** seeded `int8`, `uint8`, `int16` and `uint16` values change, and no longer depend on the batch size.
- **Breaking:** `RandSpecs.from_schema` date and timestamp fields give native columns instead of text; `date_format` no longer shapes the output, and anomaly overrides on them are refused.
- **Breaking:** `trigger(frequency=)` is now `trigger(interval=)`.
- **Breaking:** `SparkGenerator(metadata=)` and its `.metadata` attribute are now `random_spec`.
- **Breaking:** `wrapped_df_generator` and `FileWriterError` are gone.
- **Breaking:** `SparkGenerator.map_methods`, `DataGenerator.lazy_random_spec` and the writers' `freq`, `size_def`, `microbatch_def`, `file_def`, `write_format`, `write_mode` and `write_options` are private.
- **Breaking:** the writers' `schema_def` and `writer_method` are gone.
- **Breaking:** every file writer refuses two columns whose names read the same as text, such as `1` and `"1"`; CSV, JSON and Parquet files held the name twice. Rename one of them. `get_df` still keeps both.
- The spec grammar has one form, the flat column: `{'method': 'integer', 'min': 18, 'max': 80}`. The `kwargs` wrapper is gone. A column that still carries `kwargs` is refused with `legacy_kwargs`, and its `fix` gives the same column written flat, with the old names already renamed. There is no alias and no deprecation window.
- Method, parameter and column-key names changed once, with no alias: 13 methods, 10 parameters and 3 column keys. `transformers` is now `apply`; `args` and `constraints` are gone. An old name is refused with `renamed`, and its `fix` gives the new spelling. The full table is in the "Move from 0.8 to 1.0" section of `docs/compatibility.md`.
- A seed gives different values than in 0.8. Each column now draws from its own random streams, so a column's values do not change when other columns are added, removed or reordered. For `integer`, `digit_string`, `float`, `normal`, `boolean`, `choice`, `weighted_choice`, `epoch_seconds`, `date_text`, `date`, `timestamp`, `decimal`, `exponential`, `lognormal`, `constant`, `uuid4`, `poisson`, `choice_map`, `weighted_choice_map` and `choice_levels`, a column's values do not depend on how rows are split across `get_df` calls; `zipf`, or `compose` with two or more random parts, is outside that guarantee. For the same seed, `pk` values and a `constant`'s value are the same as in 0.8; a `constant`'s nulls can fall on other rows, and `fk` values and every other seeded `DataGenerator` value change once. On `SparkGenerator` the `pk` values are the same, its ordinary columns stay unseeded, and a seeded `fk` value changes once; unseeded output behaves as before. Renaming a column changes its seeded values. The weighted and count methods `weighted_choice`, `weighted_choice_map`, `poisson` and `zipf` draw from one new sampler, so their seeded values change once too, integer weights included: re-record any expected value you fixed for them.
- Writers accept two modes, `overwrite` (the default) and `append`; `mode()` refuses any other value with `RandEngineError`, where 0.8 stored it. An overwrite of a `numFiles` folder or a stream folder removes only the part files of the same extension (the `part_<id>` or `part-<uuid>` names, whichever writer wrote them) and leaves every other entry; 0.8 swapped in a new folder for a `numFiles` overwrite, and 0.8.1 emptied a stream folder file by file, failing with `IsADirectoryError` on a subfolder. A process killed during a folder overwrite, or a failure while old parts are removed, can leave old and new parts side by side. To replace a folder whole, remove it before the write.
- On `SparkGenerator`, `integer` without `int_type` is int32, as on `DataGenerator`; 0.8 gave such a column int64. To keep 64 bits, add `"int_type": "int64"`. A range past int32 without `int_type` is refused with `out_of_domain`.
- An `fk` names its parent as `references: "table.column"` inside a dataset document. The 0.8 hand form, which repeated the parent's `pk` spec and typed `parent_size` by hand, is removed with no alias; a 0.8 `fk` with `kwargs` is refused with `legacy_kwargs`.
- A table of a dataset is seeded from the dataset seed and the table's name. Its `fk` values and ordinary columns differ from 0.8 and from a constructor given the same spec and seed; its `pk` values do not change.

### Added

- `RandEngineError` is importable from `rand_engine`.
- A public benchmark page: rand-engine timed end to end on a GitHub runner against DuckDB, hand-written NumPy code, Faker and Mimesis, with the results it loses, the cells not measured and the raw data. The internal speed record it replaces on the site is now in `benchmarks/record/`.
- Site pages: "Why rand-engine" (it replaces the comparison page), a method reference, a gallery, this changelog, a roadmap, and recipes for S3 and a database.
- Site addresses: the numbered guides are now `data-generator`, `spark-generator`, `writing-files`, `keys` and `recipes`, `comparison` is now `why`, and `BENCHMARKS` is now `benchmark`. Each old address redirects to the new one.
- `DataGenerator` and `from_dataset` take `max_memory`, and `plan()` shows how an output splits into chunks before you run it.
- `rand-engine benchmark --max-memory 1GB` times Parquet, CSV and JSON writes on your machine.
- `RandSpecs.from_schema` maps `decimal` and time-zoned timestamp fields, refused before; a decimal takes its precision from its bounds.
- A dataset document, `{"tables": {name: {"rows": N, "columns": {...}}}}`, declares every table's rows in one spec; construction checks the whole document before any row is generated.
- `DataGenerator.from_dataset(dataset, table, seed)` and `SparkGenerator.from_dataset(spark, F, dataset, table, seed)` build one table of a dataset.
- `rand-engine generate FILE --out DIR` writes a dataset as one file per table, or a column map with `--rows N`, as Parquet, CSV or JSON.
- `llms.txt` and `Agent skill` Project-URLs in the package metadata, pointing at the published `llms.txt` and `skills/rand-engine/SKILL.md`.
- `context7.json` at the repository root: `docs` is the indexed folder; `specs`, `tests`, `benchmarks` and `evals` are excluded.
- A front-matter `description` of 50 to 160 characters on each docs page, each one distinct.
- One catalog declares every method, parameter and default for both generators; `SparkGenerator` adds only the limits Spark needs.
- One validator checks a spec for either engine. Where the engines differ, the refusal says so: `cols` is refused on `SparkGenerator` with a `fix` that points to `DataGenerator`.
- `SpecValidationError` is importable from `rand_engine` and still subclasses `RandEngineError`. Its `.errors` lists one record per defect, with `column`, `path`, `code`, `message`, `fix` and `did_you_mean`; each `code` is one of 18 listed in `docs/errors.md`. A record's `message` holds no path, and its `fix` is an action that does not repeat `message`.
- An unknown method or parameter name sets its record's `did_you_mean` to the close match when one exists.
- `from rand_engine import RandSpec` gives a typed dictionary per method, with the method names as literals and the method's parameters and column keys as its keys.
- The package ships one JSON Schema file, `randspec.schema.json` (draft 2020-12), and one Python module, `rand_engine.randspec_types`, which types the same shapes for a type checker. Both cover a column map and a dataset document. The schema checks the shape of each column and each table, and the checks a single value can express; cross-parameter relations stay outside it, as `docs/errors.md` says. Read the schema with `importlib.resources`; `randspec_types` is not in `rand_engine.__all__`.
- Methods `date` and `timestamp` return native columns: `date32[day]` and `timestamp[us, tz=UTC]` on pandas, `DateType` and `TimestampType` on Spark. Both take `start`, `end` and `date_format`; a timestamp holds whole seconds in UTC. On pandas they take `null_rate` and refuse the anomaly keys; on Spark they take neither.
- Method `decimal` (`min`, `max` and `scale`, 0 to 18, default 2) returns an exact `decimal128` column on pandas and a `DecimalType` on Spark. Its precision is the digit count of the bound of larger magnitude at that `scale`, and at least `scale`, at most 18: `min` 0 and `max` 99.99 at `scale` 2 give `decimal128(4, 2)`, and `max` 0.05 gives `decimal128(2, 2)`. It takes `null_rate` on pandas. On Spark its lattice holds at most 2**53 values, so the span may reach (2**53 - 1) / 10**`scale`, and no further.
- `CSV`, `JSON` lines, `SQLite` and `stream_dict` write `date`, `timestamp` and `decimal` in one text form: `2024-01-02`, `2024-01-02T03:04:05Z` and `12.30` at `scale` 2. Parquet keeps the native types.
- An `fk` takes `null_rate` in `DataGenerator.from_dataset`, so a child table can hold null references. Its anomaly keys stay refused, and `SparkGenerator` refuses `null_rate` on an `fk`.
- `weighted_choice` and `weighted_choice_map` take float weights as well as integers, under one rule: each weight is a finite number, not a `bool` and not negative; at least one is above 0 and the sum is finite. Weights are relative, and a weight of 0 is never drawn.
- The batch and stream writers refuse a destination of the wrong shape before they write: a `numFiles` folder onto a regular file, a single file onto a folder, and a stream `start` onto a regular file, each with `RandEngineError`.

### Fixed

- `stream_dict` gives Python values and `None` for a column of lists or dicts with a null. On pandas 2.2, it no longer hangs when a transformer drops every column.
- A list or tuple as a value of `choice` or `weighted_choice` is refused with a record and a `fix`, instead of a NumPy error.
- Saving or appending through a path that names a link followed by `..` works; on Python 3.12, 0.8.1 raised `FileNotFoundError`.
- A column of dicts saved as CSV raises `RandEngineError` with a `fix`, instead of an Arrow error.
- `mode("append")` onto a damaged compressed or Parquet file raises `RandEngineError` and leaves the file as it was.
- `apply` on a column that `cols` renames runs on that column, instead of raising `TransformerError`.
- A column value that a writer cannot write, such as one a `transformers()` function put there, raises `RandEngineError` in every file format. NumPy `datetime64` values mixed with other NumPy values ended the process in CSV, JSON and Parquet.
- A file or folder the system refuses to create raises `RandEngineError`.
- A Parquet `append` to a path that starts with `~` reads the file it replaces, not one in the home folder, so no row is lost.
- `rand-engine get-started` prints one `error:` line when `--out` cannot be created or written, instead of a traceback.
- `stream_dict` takes a NumPy float as a rate, instead of raising `TypeError`.
- `plan()` raises `RandEngineError` for a format that is not one of its six names, whatever its type, instead of `TypeError` for a list.
- The `get_df` refusal above the memory budget no longer advises `size()`, which a `from_dataset` generator refuses.
- The `timeout` of `writeStream` is timed by a monotonic clock, so a change of the system clock no longer ends or stretches a stream.
- A `save` of 0 rows to CSV, JSON or Parquet takes a column named by an integer, such as `1`, instead of raising `RandEngineError`.
- The two refusals of an empty output, after a transformer and for values with no type, name the change that works.
- A `writeStream` overwrite removes the earlier parts only after its first new part is written, so a first write that fails no longer loses them.
- A `format` or `compression` of the wrong type, a wrong-typed table name given to `from_dataset`, and a compression outside the documented names, raise `RandEngineError` instead of a raw error.
- The "Agent context" entry of the site menu, which led to a missing page, is gone; the section stays in Getting started.
- `dates` and `unix_timestamps` read a date bound the same way on NumPy and Spark; a bound that does not parse under the format is read as `%Y-%m-%d`, and one that parses neither way is refused at validation.
- `distincts_prop` and `distincts_map_prop` refuse a negative weight and an all-zero weight set at validation, instead of silently dropping a value or failing in generation.
- A correlated column whose `cols` repeat another column's name (or each other) is refused at validation instead of overwriting that column.
- A spec `DataGenerator` validates now generates: it generates one row of every column at construction, on a private generator that never touches your seed, and refuses a column that cannot generate with `SpecValidationError` naming the column, the method and the engine's error. A callable spec is validated at every evaluation.
- `anomaly_values` that the column's dtype cannot keep are refused at construction with `SpecValidationError`, for a column with no embedded transformer; a column with embedded transformers is still judged at generation, after its transformers.
- A parameter name that is not text, such as `1`, is refused with `SpecValidationError` (`unknown_param`) instead of a raw `TypeError`.
- A stream target given as a bare name (for example `start('tmp')`) is written under the current directory. On 0.8.1 it resolved to the filesystem root (`/tmp`), and `overwrite` deleted the files of that directory.
- On Windows, a drive-relative stream target (for example `C:out`) is written under that drive's current directory, not at the drive root.
- `SparkGenerator` refuses at construction, naming the column, a `distincts` or `distincts_prop` pool that Spark cannot write unchanged, instead of failing at `get_df` or writing corrupt values. Refused: container values (lists, tuples, dicts, sets); a pool with no value Spark can infer a type from; kinds Spark cannot merge in order, such as `[1, True]` and `[1, 2.5, 'x']`; a date, timestamp or binary value beside text, which used to be written as Java object strings; an integer outside int64 in a numeric pool, which used to be written as null. Pools that Spark writes faithfully stay accepted, such as `['x', None]`, `[1, 2.5]`, `[1, 'x']` and `[True, 'x']`.
- On pandas 3, a `None` in a `SparkGenerator` text pool is written as null, not the text `'NaN'`.
- An unsupported write format, for example `write.format("xml")`, raises `RandEngineError` (`unsupported write format '<format>'`) on `save` and `start`, before anything is written, instead of a raw `KeyError`.
- A SQLite `save` in `overwrite` mode onto an existing file that is not a SQLite database, or onto a directory, raises `RandEngineError` (`sqlite write failed: <reason>`), as `append` does, and leaves the destination as it was, instead of a raw `sqlite3.DatabaseError` or `sqlite3.OperationalError`.
- A repeated directive in `dates` (`date_text` in 1.0), such as `%Y %Y`, generates on both engines; 0.8.1 raised a regex error (`redefinition of group name`) at generation.
- An empty `date_format` gives the empty text for every row on both engines; 0.8.1 raised at generation (`ZeroDivisionError` on `DataGenerator`, `ValueError` on `SparkGenerator`).
- A `date_format` with no directive gives that literal on `SparkGenerator` too; 0.8.1 raised `ValueError` there, because it parsed the bounds with the format alone.
- A `distincts` or `distincts_prop` column named like a column the frame already holds (for example `id`) generates on `SparkGenerator`; 0.8.1 raised `AnalysisException` (`AMBIGUOUS_REFERENCE`).
- A backtick or a dot in a `SparkGenerator` column name generates for every method 0.8.1 has on Spark; 0.8.1 raised `AnalysisException` for `int_zfilled`, `distincts`, `distincts_prop` and `dates`.

### Changed

- `boolean` columns are generated in less time.
- A refused spec names the change that repairs it.
- Public types: a parameter whose default is `None`, such as `seed` or a `stream_dict` rate, is typed to accept `None`, and every public method of the generators and writers declares what it returns.
- The docs, the starters, the agent skill, the eval task and the benchmark use the dataset form for `fk`: a dataset document with `references`, built through `from_dataset`.
- `size` must be a non-negative integer or a callable returning one; anything else is refused when the size is resolved, with `size must be a non-negative integer, got <value>`; generating with no size set raises `No size set: call .size(n) with an int or a callable returning one.` `SparkGenerator` now takes a callable size too, where 0.8.1 raised a raw `TypeError`.
- Specs 0.8.1 accepted and then failed on are now refused at validation or construction: a date bound that is not a date, a start after its end, a timezone-aware start or end, an all-zero weight, `distincts_map` categories of mixed types, `complex_distincts` with a multi-character replacement, reported together with the column's template errors; on `DataGenerator` also an ordinary method with `cols: []` or with several `cols` names, `distincts` with mixed value types, and an fk `born_before` whose first row has no eligible parent. `SparkGenerator` keeps generating the `distincts` pools of mixed types that it writes faithfully, such as `['x', None]` or `[1, 2.5]`; the Fixed entry names the refused ones.
- Specs 0.8.1 accepted and generated wrong data for are now refused at validation: a negative weight, and a `cols` name that repeats a column.
- One spec 0.8.1 generated is now refused at construction: `anomaly_values` that fit a column only after a global transformer changes its dtype (a global transformer is applied after construction, so construction judges the method's dtype).
- The `get-started test-data` starter no longer writes Databricks notebook markers (`# Databricks notebook source`, `# COMMAND ----------`).
- Public texts state only measured facts: unmeasured performance adjectives are removed or replaced by the measured figures they stood for. The README opens with what the library is for and three examples that print their output, and the PyPI summary names what the library generates.
- `llms.txt` moves from the repository root to `rand_engine/llms.txt`; the wheel ships it, and the docs site serves it byte-equal to that file.
- Package keywords are 17 terms, with `data-generation`, `python` and `test-fixtures` added; the classifiers add `Topic :: Software Development :: Testing :: Mocking` and `Topic :: Software Development :: Libraries :: Python Modules`.
- The SparkGenerator guide states the pool contract: the mixed pools Spark writes faithfully and the classes construction refuses. `docs/errors.md` states which errors come from construction and which from generation.
- The docs, the agent skill, the starters and `llms.txt` use the 1.0 grammar.
- 1.0 also refuses, at construction, specs 0.8 accepted: a number 0.8 did not look at — on `normal`, a `mean` or `std` that is `nan` or `inf`, or a `mean` too large for a float such as `10**400` (`out_of_domain`); a modifier a column cannot carry, such as `null_rate` on a `compose` part (`unknown_param`) or `anomaly_values` on `pk` (`unknown_param`); a column name that is neither text nor an integer, such as a tuple (`wrong_type`); on `SparkGenerator`, `cols` (`unknown_param`, with a `fix` that names `DataGenerator`) and two keys with the same text, such as `1` and `"1"` (`duplicate_output`).

- `date_text` generates faster.
- A part that fails to move in during a `numFiles` overwrite removes the parts already moved and raises, so the folder keeps what it held. A single-file overwrite stays one replace.
- A refusal's `fix` names the key to change, remove or give. An integer range past int32 names `int_type`.
- `rand-engine generate` refuses a negative `--rows` with exit 1 and one `error:` line (`error: size must be a non-negative integer, got -1`), and creates no output folder. `--rows 0` writes a file with no rows.
- The dependency lock pins pandas 3.1.2 (from 2.2.3); `pytz` is no longer locked, since pandas no longer needs it.
- `stream_dict` is quicker in microbatches of 300 rows or more that hold text.

### Removed

- `validate_with_warnings` and `validate_spark_with_warnings`.
- The json writer no longer accepts the `indent` option and refuses it like any undocumented option: indented output is not one record per line, so no JSON-lines reader can read it.

---

## [0.8.1] - 2026-10-20

### Changed

- Generated text columns are `string[pyarrow]` (`pd.ArrowDtype(pa.string())`): `uuid4`, `int_zfilled`, `dates`, `constant` with a text value, `distincts`/`distincts_prop` with text values, `complex_distincts`, and the text levels of `distincts_map`, `distincts_multi_map` and `distincts_map_prop`. An embedded transformer's output dtype is whatever the transformer returns.
- Text nulls from `null_rate` are `pd.NA` (were `None` in an `object` column). `stream_dict` records still hold `None`. On Spark, enable `spark.sql.execution.arrow.pyspark.enabled` before `spark.createDataFrame`; without it a frame with `pd.NA` text nulls raises `PySparkTypeError` (`[CANNOT_MERGE_TYPE]`).
- Parquet: values and the String logical type are unchanged; the embedded pandas/Arrow schema metadata bytes differ, and under the default `pd.read_parquet` a text column reads back as `pd.StringDtype("pyarrow")`.
- The text methods are faster with the same seeded values. At 10M rows locally, against 0.8.0: `uuid4` 20.7 s → 2.7 s, `int_zfilled` 2.0 s → 0.6 s, `dates` with a date-only format 4.8 s → 0.3 s, `complex_distincts` 11.4 s → 1.4 s, `distincts_map` family about 1.8–2.3 s → 0.3 s. These are local measurements; the CI benchmark record is `docs/BENCHMARKS.md`.
- Supported bounds: Python 3.11 or newer, tested on 3.11 through 3.14; pandas `>=2.2,<4`, pyarrow `>=19`, numpy `>=1.26`; Faker uncapped; Spark 3.5 and 4.x.
- A datetime column's unit follows the installed pandas: `us` on pandas 3, so its CSV fraction has six digits there (`.000000000` on pandas 2).

### Removed

- Release-candidate publication: no rc goes to PyPI, gets a git tag, or gets a GitHub pre-release. PyPI receives closed releases only, each publish approved by hand.
- Python 3.10.
- On Spark, the correlated methods `distincts_map`, `distincts_multi_map`, `distincts_map_prop` and `complex_distincts`: they returned NULL columns and are now refused at validation.

### Fixed

- `dates` and `unix_timestamps` before 1970, on NumPy and Spark. A range that starts before 1970 now generates in `[start, end)`: it raised `ValueError` in 0.8.0 when wholly before 1970 and was clamped to 1970 when it crossed. A range wholly after 1970 keeps its seeded values.

---

## [0.8.0] - 2026-10-18

### Added

- Docs site built by Zensical (strict) from the repo Markdown: Getting started, five tutorials, the API reference generated from the numpydoc docstrings, and Explanation.
- `rand-engine` CLI: `rand-engine list` and `rand-engine get-started <slug>` scaffold five runnable cases (`test-data`, `lake`, `kafka`, `databricks`, `faker`); `python -m rand_engine` runs the same CLI.
- `rand_engine.__version__` and a `py.typed` marker.
- numpydoc docstrings with runnable examples on `DataGenerator`, `SparkGenerator`, `RandSpecs` and the writers.
- Agent Skill `skills/rand-engine/SKILL.md` in the repository (not in the wheel).
- `llms.txt` at the docs-site root, linking the site pages and the skill.
- README rebuilt as a landing page: pitch, badges, install, a 30-second example, the five cases and the docs-site link. Install Faker through the declared extra: `pip install "rand-engine[faker]"`.
- The validation error footer links the docs site.
- Python 3.13 tested in CI and advertised (classifiers 3.10–3.13).
- Package keywords (14) and the `Typing :: Typed` classifier.
- Rendered references for the returned batch/stream writers and the caller-facing error family, including executable catch examples.
- Catalog-backed pandas/Spark method tables, engine boundaries, Arrow-schema and Faker builder guidance, and inventories of the ready-made specifications.
- A five-case onboarding map with prerequisites, run commands and observable outcomes; tutorials and `llms.txt` now route humans and agents to rendered guides or direct runnable case files.
- Event-time `fk.born_before` eligibility, computed statelessly from parent and child starts/rates with exact inclusive boundaries across DataFrames, files and streams.
- `SparkGenerator` support for `pk` and `fk`, using the shared indexed key authority so an explicit seed produces the same keys across pandas and Spark partition layouts.
- Output-only SQLite batch writing with quoted identifiers, bound values, atomic selected-table overwrite and transactional append; stream writers refuse SQLite before output.
- Normalized pandas `to_dict("records")` conversion for `stream_dict` batches.
- A primary-source capability comparison for rand-engine, Faker and dbldatagen, without competitor performance claims.
- An optional `agent` starter: `rand-engine get-started agent --out PROJECT` writes package-use context to `PROJECT/AGENTS.md` without overwriting existing project instructions; the five runnable starters remain unchanged.
- A canonical compatibility, migration and recovery guide covering Python, Faker, Spark, Java and platform boundaries.
- Public contribution and support guidance through GitHub Issues, plus private vulnerability reporting through GitHub Security Advisories.

### Fixed

- Spark `integers` with `max - min == 2**53` passed validation and then raised a raw `ValueError` in `get_df`; validation now refuses it with the same width rule as generation.
- Workflows declare least-privilege top-level `permissions`, and third-party actions are pinned to commit SHAs.
- Publish summaries no longer state `0.5.6`; the stale `.github/workflow_info.md` is removed.
- Test-group `pyspark` 3.5.8 and `setuptools` 83.0.0 are locked to patched versions (GHSA-9437-39hj-3c93, GHSA-h35f-9h28-mq5c).
- The `0.7.0` header is dated `2026-10-14` (it read `Unreleased`).
- README no longer installs Faker unpinned with `pip install faker`.
- `int_zfilled` `length` outside 1..18 is refused at validation on both engines (it used to validate, then raise in `get_df`).
- The package docstring states the library's purpose.
- `FileStreamWriter.trigger(frequency)` is annotated `float`.
- `rand-engine get-started` creates its target exclusively, so a file created concurrently is preserved and receives the existing no-overwrite error.
- Package builds require `poetry-core>=2.2.0`, and every GitHub Actions installer uses Poetry 2.5.1 through the selected Python.

## [0.7.0] - 2026-10-14

### Breaking changes

- The top-level `constraints` spec key is removed: a spec carrying it raises `SpecValidationError` naming `pk` and `fk`.
- `DataGenerator.db_checkpoint()` and `DataGenerator.option()` (with `reset_checkpoint`) are removed, together with the SQLite/DuckDB checkpoint handlers.
- The `duckdb` runtime dependency is dropped.
- `SparkGenerator` rejects `pk` and `fk` columns ("NumPy engine only in 0.7.0").
- Same-seed values differ from 0.6.x: each generator draws from its own `SeedSequence` + PCG64 rng instead of the global NumPy seed.
- `complex_distincts` templates whose `method` is a callable now receive the generator rng as an `rng` keyword argument.
- `uuid4` values are drawn from the seeded PCG64 rng (RFC 4122 v4), so a seed reproduces them.
- `uuid4` no longer takes its ignored `length` parameter.
- The positional `args` column key is removed: a column carrying it fails validation on both engines; pass parameters by name in `kwargs`.
- The `splitable`, `sep` and `pk` column keys are refused with `SpecValidationError`: replace `splitable`/`sep` by naming the output columns with `cols` on `distincts_map`, `distincts_map_prop` or `distincts_multi_map`; replace `pk` with a `"method": "pk"` column.
- `distincts_map` emits the key first: `cols[0]` is the key (category), `cols[1]` a value, like `distincts_map_prop`.
- `distincts_multi_map` `cols` must name levels + 1 columns; any other count fails validation (fewer names used to drop levels silently).
- `complex_distincts` templates naming a method by string are validated like a column: unknown parameters, missing required ones and multi-column methods fail validation; `dates` and `distincts_prop` templates now generate.
- csv is written by pyarrow, with these divergences from the pandas writer:
  - booleans are written `true`/`false`;
  - integral floats are written `1` and read back as integers;
  - the header and every string value are quoted;
  - a naive timestamp's fraction is sized by its column's unit (`ns`, the pandas default, `.000000000`; `us` six digits; `ms` three; `s` none);
  - an all-midnight naive datetime column is written with its full time (`2020-01-01 00:00:00.000000000`), not a bare date;
  - line endings are always LF, not `os.linesep`;
  - in a single-column frame a null is written as a blank line, which `pd.read_csv` skips, so the row is lost on read-back;
  - a tz-aware column is written in its pandas string form (`2024-01-01 00:00:00+00:00`), quoted, a NaT as an empty field in a multi-column frame;
  - a mixed-type object column raises `RandEngineError` naming the column.
- parquet is written by pyarrow (reads back equal; tz-aware columns keep their tz); the dead parquet `engine` option is gone.
- Writers accept only their documented options; any other raises `RandEngineError` naming it and listing the accepted ones.
- A `dates` `date_format` accepts only `%Y %m %d %H %M %S %f`, on both engines; any other directive fails validation naming the supported set, and Spark no longer writes it as a literal.

### Added

- `pk` key columns (`sequence` or `permuted`, optional `format`) and `fk` columns referencing a parent `pk` (uniform or `skew`), stateless: keys come from the seed-independent key function and the row index, consistent across batches, streams, files and processes.
- Methods `exponential` (`scale`), `lognormal` (`mean`, `std`), `poisson` (`lam`, at most 10^6), `zipf` (`a`) and `constant` (`value`), NumPy engine only; `SparkGenerator` refuses them pointing at `DataGenerator`.
- Column modifiers `null_rate` and `anomaly_rate` / `anomaly_values` (NumPy engine only).
- Float rules: `decimals` limited to |d| ≤ 308 on every float method (`exponential` and `lognormal`: `decimals ≥ 0` only); rounding never turns a finite draw into `inf`; `floats` grids beyond 2^53 steps draw uniformly in [`min`, `max`].
- Batch writer option `maxRowsPerBatch`, bounding the rows generated and written per batch.
- `RandSpecs.faker_pool(provider, ...)` and `RandSpecs.from_schema(pa.schema(...), overrides=...)`.
- `LICENSE` (MIT) and full package metadata (licence, keywords, classifiers, project URLs).

### Fixed

- Timestamps and dates no longer depend on the machine or Spark session timezone.
- `floats` keeps fractional bounds; Spark `integers` includes `max`; `integers` with a too-small `int_type` raises instead of wrapping.
- Spark refuses `min > max` for `floats` and `integers`.
- The writer gets its row count from `DataGenerator.size()`; `numFiles` splits `size` across files; writer options are no longer consumed on first use or shared across chains.
- Validator warnings no longer raise; validator `kwargs` parameter tables match the engines (positional `args` and `complex_distincts` templates are still unvalidated); `dates`/`unix_timestamps` without `date_format` default to `%Y-%m-%d`.
- The bundled advanced example specs validate; the unimportable CDC module and the unused `fastavro`/`fastparquet` dependencies are removed.

## [0.6.4] - 2026-06-05

### Security

- Vulnerable dependencies patched.

### Changed

- Checkpoint tables can be cleaned; documentation split into `docs/1_DATA_GENERATOR.md` .. `docs/4_CONSTRAINTS.md`.

## [0.6.3] - 2025-10-31

### Added

- Spark spec validator; common rand-specs shared by `DataGenerator` and `SparkGenerator`.

### Changed

- `setuptools` patched; examples merged; tests improved.

## [0.6.2] - 2025-10-25

### Added

- `size` accepts an integer or a callable returning one.

### Fixed

- Lazy evaluation of the generated frame.

## [0.6.1] - 2025-10-24

### Added

- PK/FK `constraints` with watermarks (removed in 0.7.0).
- Spark generation features.

### Fixed

- Batch writer: append vs overwrite and paths given with extensions or file names.
- Windows compatibility; deterministic tests.

---

## [0.6.0] - 2025-10-19

### 🎉 Major Release - Complete Redesign

This release represents a significant overhaul of the library with improved usability, performance, and developer experience.

### ✨ Added

#### Pre-Built Specifications
- **RandSpecs Class**: New static class with 10 ready-to-use entity specifications
  - `customers()` - Customer profiles (6 fields)
  - `products()` - Product catalog (6 fields)
  - `orders()` - E-commerce orders with correlated currency/country (7 fields)
  - `transactions()` - Financial transactions (6 fields)
  - `employees()` - Employee records with dept/level/role splits (8 fields)
  - `devices()` - IoT device data with status/priority (7 fields)
  - `users()` - Application users with transformers (6 fields)
  - `invoices()` - Invoice records (6 fields)
  - `shipments()` - Shipping data with carrier/destination (7 fields)
  - `events()` - Event logs (6 fields)

#### Public API
- `RandSpecs` exported in main package: `from rand_engine import RandSpecs`
- Simplified imports: `from rand_engine import DataGenerator, RandSpecs`

#### Database Integrations
- **DuckDB Handler**: Full integration with connection pooling
  - `DuckDBHandler` class for in-memory and file-based databases
  - Methods: `create_table()`, `insert_df()`, `select_all()`, `close()`
- **SQLite Handler**: Production-ready SQLite integration
  - `SQLiteHandler` class with same interface as DuckDB
  - Connection pooling and transaction management

#### New Core Features
- **Spec Validation**: Educational error messages with correct examples
- **Streaming Mode**: `stream_dict()` method for continuous data generation
- **File Writer API**: Fluent interface for batch and stream writing
  - Multiple format support: CSV, Parquet, JSON
  - Compression options: gzip, snappy, zip
  - Partitioned writes with `num_files()`

### 🔄 Changed

#### Breaking Changes
- **Renamed**: `ExampleSpecs` → `RandSpecs` (old name deprecated)
- **Architecture**: `RandSpecs` is now a static class (no instantiation needed)
  - Old: `examples = ExampleSpecs(); spec = examples.customers`
  - New: `spec = RandSpecs.customers()`
- **Import Path**: Examples moved from `rand_engine.templates` to `rand_engine.main.examples`
- **Method Signatures**: All RandSpecs methods are now `@classmethod`

#### Improvements
- **Performance**: 30% faster generation for large datasets (1M+ rows)
- **Memory Usage**: Reduced memory footprint by 20% through optimized NumPy operations
- **Type Hints**: Complete type coverage across all public APIs
- **Documentation**: Comprehensive README with real-world examples

### 🐛 Fixed

- Fixed `distincts_map` parameter naming inconsistency (distinct → distincts)
- Fixed `complex_distincts` pattern matching for IP addresses
- Fixed `tax_rate` range validation in invoice specs
- Fixed seed propagation in streaming mode
- Fixed compression handling for multi-file writes

### 📚 Documentation

- **README.md**: Complete rewrite with focus on simplicity
  - Pre-built examples showcased first
  - Real-world use cases (ETL, Load Testing, QA, Dev DBs)
  - Reduced complexity - removed verbose inline specs
  - Tips & Best Practices sections
- **CHANGELOG.md**: Added (this file)
- **EXAMPLES.md**: Comprehensive gallery of use cases
- **API_REFERENCE.md**: Complete method reference

### 🧪 Testing

- **212 tests** passing (100% success rate)
- New test suites for:
  - All 10 RandSpecs specifications
  - Database integrations (DuckDB, SQLite)
  - File writers (batch and stream)
  - Spec validation with error messages
- Removed deprecated test classes for old specs

### 🏗️ Internal

- Refactored core generation methods for consistency
- Split file handlers into separate modules (`_writer_batch.py`, `_writer_stream.py`)
- Added `distincts_utils.py` for correlated data generation
- Improved error messages in `SpecValidator`
- All internal modules now prefixed with `_` (private by convention)

### 📦 Dependencies

No changes to core dependencies. Optional dependencies remain the same:
- `numpy ^2.1.1`
- `pandas ^2.2.2`
- `duckdb ^1.4.1` (optional)
- `faker ^28.4.1` (optional, for test data)

---

## [0.5.x] - Previous Versions

### [0.5.2] - 2024-XX-XX

#### Fixed
- Bug fixes in core generation methods
- Improved stability for large datasets

### [0.5.1] - 2024-XX-XX

#### Added
- Basic file writing capabilities
- Initial spec validation

### [0.5.0] - 2024-XX-XX

#### Added
- First stable release
- Core generation methods: integers, floats, distincts, unix_timestamps
- Basic DataGenerator class
- Example specifications

---

## Migration Guide: 0.5.x → 0.6.0

### Import Changes

**Before (0.5.x):**
```python
from rand_engine import DataGenerator
from rand_engine.templates import ExampleSpecs

examples = ExampleSpecs()
spec = examples.simple_client
df = DataGenerator(spec).size(1000).get_df()
```

**After (0.6.0):**
```python
from rand_engine import DataGenerator, RandSpecs

spec = RandSpecs.customers()  # No instantiation needed
df = DataGenerator(spec).size(1000).get_df()
```

### Spec Names

Old specs have been replaced with more intuitive names:

| Old Name | New Name | Notes |
|----------|----------|-------|
| `simple_client` | `customers()` | Renamed for clarity |
| `simple_client_2` | `orders()` | Now uses correlated currency/country |
| `simple_client_3` | `employees()` | Enhanced with dept/level/role |
| `simple_client_4` | N/A | Replaced by multiple domain-specific specs |
| `with_args` | N/A | All specs use kwargs consistently |
| `with_transformers` | `users()` | Demonstrates transformer pattern |

### File Writing

**Before (0.5.x):**
```python
df = DataGenerator(spec).size(1000).get_df()
df.to_parquet("output.parquet")
```

**After (0.6.0):**
```python
# Option 1: Same as before (still works)
df = DataGenerator(spec).size(1000).get_df()
df.to_parquet("output.parquet")

# Option 2: Use fluent writer API (recommended)
DataGenerator(spec).write \
    .size(1000) \
    .format("parquet") \
    .option("compression", "snappy") \
    .save("output.parquet")
```

### Database Integration (New in 0.6.0)

No migration needed - this is a new feature:

```python
from rand_engine.integrations._duckdb_handler import DuckDBHandler

df = DataGenerator(RandSpecs.customers()).size(10000).get_df()
db = DuckDBHandler("mydb.duckdb")
db.create_table("customers", "customer_id VARCHAR(10) PRIMARY KEY")
db.insert_df("customers", df, pk_cols=["customer_id"])
```

---

## Versioning Policy

- **Major versions** (x.0.0): Breaking API changes
- **Minor versions** (0.x.0): New features, backward compatible
- **Patch versions** (0.0.x): Bug fixes, no API changes

---

## Links

- [GitHub Repository](https://github.com/marcoaureliomenezes/rand_engine)
- [Issue Tracker](https://github.com/marcoaureliomenezes/rand_engine/issues)
- [Release Notes](https://github.com/marcoaureliomenezes/rand_engine/releases)

---

**Note**: Versions prior to 0.5.0 are not documented here. For historical reference, see git commit history.
