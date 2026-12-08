"""Valid flat specs for the engine `check(spec, engine)`.

Each is accepted on NumPy. `spark` is None (accepted on Spark too) or the
`(code, column, path)` record Spark returns. `bug` names the ledger bug whose
repro the spec translates.
"""


def ok(id, spec, spark=None, bug=None):
    return {"id": id, "spec": spec, "spark": spark, "bug": bug}


def no_spark(column):
    return ("unknown_method", column, f"{column}.method")


def no_modifier(column, key):
    return ("unknown_param", column, f"{column}.{key}")


PK = {"method": "pk", "start": 1}

RIGHT = [
    ok("integer", {"age": {"method": "integer", "min": 18, "max": 80}}),
    ok("integer_int64", {"n": {"method": "integer", "min": 0, "max": 3_000_000_000, "int_type": "int64"}}),
    ok("digit_string", {"z": {"method": "digit_string", "length": 8}}),
    ok("float", {"x": {"method": "float", "min": 0, "max": 1000, "decimals": 2}}),
    ok("normal", {"x": {"method": "normal", "mean": 170, "std": 10, "decimals": 2}}),
    ok("boolean", {"b": {"method": "boolean", "true_rate": 0.7}}),
    ok("epoch_seconds", {"u": {"method": "epoch_seconds", "start": "1970-01-01", "end": "2023-01-01"}}),
    ok("date_text_default_format", {"d": {"method": "date_text", "start": "2024-01-01", "end": "2024-12-31"}},
       bug="date-format-required-but-docs-omit-it"),
    ok("date_text_format", {"d": {"method": "date_text", "start": "01/01/2020", "end": "31/12/2020", "date_format": "%d/%m/%Y"}}),
    ok("choice", {"c": {"method": "choice", "values": ["free", "premium"]}}),
    ok("weighted_choice", {"c": {"method": "weighted_choice", "weights": {"mobile": 70, "desktop": 30}}}),
    ok("uuid4", {"u": {"method": "uuid4"}}),
    ok("exponential", {"x": {"method": "exponential"}}, spark=no_spark("x")),
    ok("lognormal", {"x": {"method": "lognormal"}}, spark=no_spark("x")),
    ok("poisson", {"x": {"method": "poisson", "mean": 3}}, spark=no_spark("x")),
    ok("zipf", {"x": {"method": "zipf", "exponent": 1.5}}, spark=no_spark("x")),
    ok("constant", {"x": {"method": "constant", "value": None}}, spark=no_spark("x")),
    ok("choice_map",
       {"device_os": {"method": "choice_map", "map": {"smartphone": ["android", "ios"]}, "cols": ["device", "os"]}},
       spark=no_spark("device_os"), bug="validator-warnings-raised-as-errors"),
    ok("weighted_choice_map",
       {"c": {"method": "weighted_choice_map", "map": {"a": [["b", 1], ["c", 2]]}, "cols": ["k", "v"]}},
       spark=no_spark("c")),
    ok("choice_levels",
       {"c": {"method": "choice_levels", "map": {"a": [["b", "c"], ["d"]]}, "cols": ["k", "l", "m"]}},
       spark=no_spark("c")),
    ok("compose",
       {"c": {"method": "compose", "pattern": "x.x", "slot": "x",
              "parts": [{"method": "digit_string", "length": 3}, {"method": "choice", "values": ["a", "b"]}]}},
       spark=no_spark("c")),
    ok("pk_sequence", {"id": {"method": "pk", "style": "sequence", "start": 1, "step": 1}}),
    ok("pk_permuted", {"id": {"method": "pk", "style": "permuted", "domain": 1000, "key": 7}}),
    ok("fk", {"id": PK, "o": {"method": "fk", "parent": PK, "parent_size": 10, "skew": 1.1}}),
    ok("fk_born_before",
       {"o": {"method": "fk", "parent": PK, "parent_size": 100,
              "born_before": {"parent_start": 0, "parent_rate": 1.0, "child_start": 0, "child_rate": 2.0}}}),
    ok("modifiers", {"a": {"method": "integer", "min": 0, "max": 9, "null_rate": 0.1, "anomaly_rate": 0.1, "anomaly_values": [99]}},
       spark=no_modifier("a", "null_rate")),
    ok("apply", {"n": {"method": "choice", "values": ["a", "b"], "apply": [str.upper]}}, spark=no_modifier("n", "apply")),
    ok("several_columns",
       {"id": PK, "age": {"method": "integer", "min": 18, "max": 80}, "c": {"method": "choice", "values": ["a", "b"]}}),
    ok("cols_with_a_number", {"c": {"method": "integer", "min": 0, "max": 9, "cols": [1]}},
       bug="cols-rule-refuses-non-string-names"),
    ok("spark_integer_width_2_pow_53", {"x": {"method": "integer", "min": 0, "max": 2**53, "int_type": "int64"}},
       spark=("out_of_domain", "x", "x.max"), bug="spark-integers-width-2pow53-validates-then-raises"),
    ok("spark_uint64", {"x": {"method": "integer", "min": 0, "max": 100, "int_type": "uint64"}},
       spark=("out_of_domain", "x", "x.int_type")),
    ok("spark_digit_string_length_16", {"z": {"method": "digit_string", "length": 16}},
       spark=("out_of_domain", "z", "z.length")),
]
