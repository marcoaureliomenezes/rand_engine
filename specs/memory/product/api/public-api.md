---
slug: public-api
title: Public API
tldr: "rand_engine exports six names and __version__, is typed and ships the rand-engine CLI and the RandSpec JSON Schema; every other module is internal."
summary: "The supported import surface is the six names in rand_engine.__all__ — three entry points, the RandSpec type, RandEngineError and the structured SpecValidationError — the typed dictionaries of rand_engine.randspec_types, the __version__ string read from installed metadata and the rand-engine console script; the wheel ships only the rand_engine package, typed, with its get-started scaffolds, llms.txt and randspec.schema.json."
tags: [api, package, exceptions]
sources:
  - rand_engine/__init__.py
  - rand_engine/py.typed
  - rand_engine/validators/exceptions.py
  - rand_engine/randspec_types.py
  - pyproject.toml
---

## Surface

- `from rand_engine import DataGenerator, SparkGenerator, RandSpecs, SpecValidationError, RandSpec, RandEngineError` is the public surface (`__all__`) — [[data-generator]], [[spark-generator]], [[templates-and-examples]], [[rand-spec-grammar]].
- `DataGenerator(random_spec, seed=None, max_memory="1GB")`, `DataGenerator.from_dataset(dataset, table, seed=None, max_memory="1GB")`, `SparkGenerator(spark, F, random_spec, seed=None)` and `SparkGenerator.from_dataset(spark, F, dataset, table, seed=None)` build the generators; no export is added for them ([[data-generator]], [[spark-generator]]).
- `RandSpec` is the typing alias generated from the method catalog; a caller annotates `spec: RandSpec = {...}` to have a type checker flag a misspelt method or parameter, while `DataGenerator` also accepts a plain `dict` ([[rand-spec-grammar]]). `from rand_engine.randspec_types import TableSpec, DatasetSpec` types a dataset; the same module holds one type per method, such as `IntegerSpec`, with which a type checker names the wrong key of a single column. None of them is in `__all__`.
- `rand_engine.examples` also exposes `CommonRandSpecs` and `AdvancedRandSpecs`; `RandSpecs` is `CommonRandSpecs`, whose helpers `faker_pool` and `from_schema` build specs ([[templates-and-examples]]).
- Every public class and method of that surface, of the writer objects `write` and `writeStream` return, and of the exception classes carries a numpy-style docstring whose examples run as doctests, Spark ones skipped; the docs site's API reference renders one entry per callable export — `DataGenerator`, `SparkGenerator`, `CommonRandSpecs` as `RandSpecs`, `SpecValidationError` and `RandEngineError`; `RandSpec` is introduced in the DataGenerator guide ([[documentation]]).
- Cores, validators and writers are internal modules, importable but not part of the contract; the one module path in the contract is `rand_engine.randspec_types`. The site's Stability page states the contract: names, grammar, spec types, command line, error codes and the seed rule, with what is not promised ([[documentation]]). The generators' and writers' plumbing attributes carry a leading underscore (`_map_methods`, `_lazy_random_spec`, `_batch_def`, `_freq`, `_size_def`, `_file_def`, `_write_format`, `_write_mode`, `_write_options`, `_max_memory`); a writer object has no public attribute, only methods.
- Every public method and property of the generators and the writers declares its return type, and a parameter whose default is `None` admits it, so a type checker reads the package through its `py.typed` marker. Spark objects are typed `Any`.
- The surface hands back DataFrames, record dicts and files — never a sink client; the caller forwards them to any platform.
- `rand_engine.__version__` is a string read from the installed distribution's metadata, outside `__all__`; where the distribution is not installed, `import rand_engine` still succeeds with a fixed placeholder. `pyproject.toml` holds the one version literal.

```python
rand_engine.__version__  # the installed rand-engine version, else "0.0.0+unknown"
```

- The `rand-engine` console script and `python -m rand_engine` list and scaffold runnable examples and write the files of a JSON dataset or column map (`generate`) ([[get-started-cli]]).

## Errors

- The library's own exceptions derive from `RandEngineError`, imported from `rand_engine`; its `fix` attribute holds the correction a raiser passes for the cause it names, else `None`, and is not part of `str(error)`.
- `SpecValidationError` — the spec or dataset document failed validation at generator construction or in `from_dataset`, at a callable spec's evaluation or in `from_schema`, or a `DataGenerator` column could not generate its one-row check at construction. `.errors` is the list of records, one per defect, with `column`, `path`, `code`, `message`, `fix` and `did_you_mean`; `str(error)` is one plain line per record, `<code> at <path>: <message>` followed by ` Fix: <fix>` when there is one, and the line holds its path once, since a `message` holds no path ([[rand-spec-grammar]], [[data-generator]]).
- `ColumnGenerationError` — a named column's generation step raised: the method call, the conversion or the multi-column unpack.
- `TransformerError` — a per-column transformer raised; the message names the column and the transformer's zero-based index. Global transformer errors propagate unwrapped.
- Plain `RandEngineError` — a wrong call argument, judged by one module, `validators/arguments.py` (seed, size, path, transformers, trigger interval, stream rates, `faker_pool` arguments), an output the system refuses to create, two columns named alike in a file, a value a format cannot write, an unset size or one that is not a non-negative integer, `size()` on a `from_dataset` generator, a table a dataset lacks, an invalid writer option or compression, a write mode other than `overwrite` or `append`, a write destination of the wrong shape, an unwritable schema, a `max_memory` value outside its forms, a `get_df` above the budget, a `plan` format outside its list, a `stream_dict` rate that is not usable, a budget chunk whose type would change a value, anomaly values a column cannot keep after its transformers at generation, a modifier column a global transformer dropped, a key that cannot be generated, or a global transformer that changes the row count ([[writers-and-streaming]], [[data-generator]]).

## Distribution

- PyPI distribution `rand-engine`, import package `rand_engine`; the wheel holds only `rand_engine/` — the `py.typed` marker, the `cases/` starter resources, `llms.txt` and `randspec.schema.json` (read with `importlib.resources.files("rand_engine") / "randspec.schema.json"`) included, the agent skill excluded — and declares the `rand-engine` console script. The source package also holds `tests/`.
- The metadata is a static PEP 621 `[project]` table; only the runtime dependencies stay dynamic, from Poetry. It declares `Requires-Python: >=3.11`, the Python classifiers 3.11 to 3.14 that CI tests, `Typing :: Typed`, the `Topic` classifiers `Software Development :: Testing`, `Software Development :: Testing :: Mocking`, `Software Development :: Libraries :: Python Modules` and `Scientific/Engineering`, 17 keywords and `License-Expression: MIT`. The Summary is `project.description`, which states no speed claim, and the package docstring's first line repeats it.
- The project URLs are `Homepage`, `Repository`, `Documentation`, `Issues`, `Changelog`, `llms.txt` and `Agent skill`; `Documentation` is the docs site, and the last two are the site's published copies of `llms.txt` and the skill ([[documentation]]).
- Mandatory dependencies are NumPy `>=1.26`, pandas `>=2.2,<4` and PyArrow `>=19.0.0`, with no other cap. Faker is the optional extra `rand-engine[faker]`, `>=28.4.1` and uncapped; without it only `RandSpecs.faker_pool` fails, with a `RandEngineError` naming the extra. `jsonschema` is a test-group dependency only, never a runtime one.
