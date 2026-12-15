"""Exception classes raised by Rand Engine.

The errors Rand Engine raises on purpose are subclasses of ``RandEngineError``,
so one ``except`` clause covers them. The narrower subclasses name the stage
that failed: spec validation, column generation, or a per-column transformer.
"""


class RandEngineError(Exception):
    """Base class of the errors Rand Engine raises on purpose.

    Raised directly for size faults, an fk column with no eligible parent, a
    modifier column that a global transformer dropped, anomaly values that
    cannot keep the dtype the column's transformers (embedded or global) left, a global transformer
    that changes the row count, an empty schema that cannot be derived, the pk
    index and sequence guards, ``RandSpecs.faker_pool``, and the writers. A
    failure in the generation step (the method call, the conversion, the
    multi-column unpack) surfaces as ``ColumnGenerationError``.

    ``fix`` is the text a raiser passes for the cause it names, else None; it is not part of ``str(error)``.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> from rand_engine.validators.exceptions import RandEngineError
    >>> try:
    ...     DataGenerator({"age": {"method": "integer", "min": 1, "max": 9}}).get_df()
    ... except RandEngineError as error:
    ...     print(str(error).startswith("No size set"))
    True
    """

    def __init__(self, *args, fix=None):
        super().__init__(*args)
        self.fix = fix


class SpecValidationError(RandEngineError):
    """A spec failed validation before any row was generated.

    ``errors`` is the list of records the validator built, one dict per
    defect, with the keys ``column``, ``path``, ``code``, ``message``, ``fix``
    and ``did_you_mean``. ``str(error)`` has one line per record:
    ``<code> at <path>: <message>``, ``<code>: <message>`` when the path is
    empty; `` Fix: <fix>`` is appended when the record has a fix.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> from rand_engine.validators.exceptions import SpecValidationError
    >>> try:
    ...     DataGenerator({"age": {"method": "invalid"}})
    ... except SpecValidationError as error:
    ...     print(error.errors[0]["code"], error.errors[0]["path"])
    unknown_method age.method
    """

    def __init__(self, errors):
        self.errors = errors
        super().__init__("\n".join(_line(record) for record in errors))


def _line(record):
    where = f" at {record['path']}" if record["path"] else ""
    fix = f" Fix: {record['fix']}" if record["fix"] else ""
    return f"{record['code']}{where}: {record['message']}{fix}"


class ColumnGenerationError(RandEngineError):
    """A column's generation step failed.

    Raised by ``DataGenerator`` when a column's method call, its conversion of
    the values, or the unpack of a multi-column result raises during generation,
    after the spec passed validation. The message names the column and the
    original error, which is chained as ``__cause__``.

    Examples
    --------
    >>> from rand_engine.validators.exceptions import ColumnGenerationError, RandEngineError
    >>> issubclass(ColumnGenerationError, RandEngineError)
    True
    """


class TransformerError(RandEngineError):
    """A per-column transformer raised while transforming its column.

    Raised by ``DataGenerator`` when a transformer in a column's
    ``transformers`` list raises. The message names the column and the
    transformer's zero-based position in that list, and the original error
    is chained as ``__cause__``. Global transformers are not wrapped: their
    errors propagate unchanged.

    Examples
    --------
    >>> from rand_engine import DataGenerator
    >>> from rand_engine.validators.exceptions import TransformerError
    >>> spec = {"age": {"method": "integer", "min": 1, "max": 9, "apply": [lambda value: 1 / 0]}}
    >>> try:
    ...     DataGenerator(spec).size(3).get_df()
    ... except TransformerError as error:
    ...     print(error)
    Error applying transformer 0 to column 'age': ZeroDivisionError: division by zero
    """


class FileWriterError(RandEngineError):
    """A file writer failed. Writers raise ``RandEngineError`` instead.

    The class stays importable so callers can name it in their own handlers.

    Examples
    --------
    >>> from rand_engine.validators.exceptions import FileWriterError, RandEngineError
    >>> issubclass(FileWriterError, RandEngineError)
    True
    """
