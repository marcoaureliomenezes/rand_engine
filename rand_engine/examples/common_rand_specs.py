"""Ready-made RandSpec factories for DataGenerator and SparkGenerator."""
import copy
from difflib import get_close_matches
from typing import Dict, Any

import pyarrow as pa

from rand_engine.validators import arguments
from rand_engine.validators.catalog import is_declared_scalar
from rand_engine.validators.exceptions import RandEngineError, SpecValidationError
from rand_engine.validators.spec_validator import check, recorder


class CommonRandSpecs:
    """
    Cross-compatible specification examples for DataGenerator and SparkGenerator.
    
    All specs use the unified API with date_format parameter.

    Examples
    --------
    >>> from rand_engine import DataGenerator, RandSpecs
    >>> df = DataGenerator(RandSpecs.customers(), seed=42).size(100).get_df()
    >>> list(df.columns)
    ['customer_id', 'age', 'city', 'total_spent', 'is_premium', 'registration_date']
    >>> len(df)
    100
    """

    @classmethod
    def faker_pool(
        cls,
        provider: str,
        locale: str = "en_US",
        pool_size: int = 100,
        seed: int | None = None,
    ) -> Dict[str, Any]:
        """
        Build one materialized choice spec with a local Faker instance.

        Parameters
        ----------
        provider : str
            Faker provider method, such as ``"name"`` or ``"city"``.
        locale : str, list, tuple, dict or None, default "en_US"
            Faker locale, or several of them; an unsupported locale raises RandEngineError.
        pool_size : int, default 100
            Number of values to materialize; a positive integer.
        seed : int, optional
            Seed of the Faker instance, a non-negative integer; the same seed gives the same pool.

        Returns
        -------
        dict
            A ``choice`` RandSpec whose ``values`` list holds the pool.

        Raises
        ------
        RandEngineError
            If an argument is not of the kind above, Faker is not installed, the locale
            or provider is unsupported or not callable, the provider fails, or a value is
            not scalar.

        Examples
        --------
        >>> from rand_engine import RandSpecs
        >>> spec = RandSpecs.faker_pool("city", pool_size=5, seed=1)
        >>> spec["method"]
        'choice'
        >>> len(spec["values"])
        5
        """
        provider = arguments.name("provider", provider)
        locale = arguments.locales(locale)
        pool_size = arguments.count("pool_size", pool_size)
        seed = arguments.seed(seed)

        try:
            from faker import Faker
        except ImportError as error:
            raise RandEngineError(
                "Faker is an optional dependency; install rand-engine[faker]"
            ) from error

        try:
            faker = Faker(locale)
        except Exception as error:
            raise RandEngineError("locale is not supported by Faker", fix="pass a locale Faker has, such as 'en_US'") from error

        try:
            faker.seed_instance(None if seed is None else int(seed))  # random refuses a NumPy integer
            factory = getattr(faker, provider)
        except (AttributeError, TypeError, ValueError) as error:
            raise RandEngineError("provider is not supported by Faker", fix="pass the name of a Faker method, such as 'city'") from error
        if not callable(factory):
            raise RandEngineError("provider is not callable", fix="pass the name of a Faker method, such as 'city'")

        try:
            values = [factory() for _ in range(pool_size)]
        except Exception as error:
            raise RandEngineError("provider failed while constructing the pool", fix="pass a Faker method that takes no argument") from error
        if any(not is_declared_scalar(value) for value in values):
            raise RandEngineError("provider outputs must be scalar values", fix="pass a Faker method that returns one value, such as 'city'")

        return {"method": "choice", "values": values}

    @classmethod
    def from_schema(
        cls,
        schema: pa.Schema,
        overrides: dict[str, dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        """
        Build a validated RandSpec from Arrow field metadata only.

        Parameters
        ----------
        schema : pyarrow.Schema
            Arrow schema; each field's type picks a default generation recipe.
        overrides : dict, optional
            Per-field overrides keyed by field name. A ``method`` key replaces the recipe; any other key overrides the recipe's value.

        Returns
        -------
        dict
            RandSpec with one entry per schema field, validated before return.

        Raises
        ------
        SpecValidationError
            Its ``errors`` hold one record each: ``schema``, ``overrides`` or an override is not
            a dict (``not_a_dict``); the schema has duplicate fields (``duplicate_output``);
            an override names a missing field (``unknown_key``); a field type has no default
            recipe and no override with ``method`` (``missing_method``); or the engine's check
            refuses the resulting spec.

        Examples
        --------
        >>> import pyarrow as pa
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> schema = pa.schema([("id", pa.int32()), ("active", pa.bool_())])
        >>> spec = RandSpecs.from_schema(schema, {"id": {"max": 9}})
        >>> {name: column["method"] for name, column in spec.items()}
        {'id': 'integer', 'active': 'boolean'}
        >>> DataGenerator(spec, seed=1).size(5).get_df().shape
        (5, 2)
        """
        out: list = []
        if not isinstance(schema, pa.Schema):
            recorder(out, None)("schema", "not_a_dict", "expected a pyarrow.Schema", "pass a pyarrow.Schema")
        if overrides is None:
            overrides = {}
        if not isinstance(overrides, dict):
            recorder(out, None)("overrides", "not_a_dict", "expected a dict of columns", "pass {field: {...}}")
        if out:
            raise SpecValidationError(out)

        names = schema.names
        for name, override in overrides.items():
            if not isinstance(override, dict):
                recorder(out, name)(str(name), "not_a_dict", "expected a dict", "write the override as {parameter: ...}")
            elif name not in names:
                near = get_close_matches(str(name), names, n=1)
                recorder(out, name)(str(name), "unknown_key", f"the schema has no field {name}", f"use one of {', '.join(names)}", near[0] if near else None)
        for name in sorted({name for name in names if names.count(name) > 1}):
            types = ", ".join(str(field.type) for field in schema if field.name == name)
            recorder(out, name)(name, "duplicate_output", f"the schema repeats the field ({types})", "rename or remove each duplicate")
        copied_overrides = copy.deepcopy(overrides)
        result: Dict[str, Any] = {}
        for field in schema:
            override = copied_overrides.get(field.name, {})
            if not isinstance(override, dict):
                continue
            if "method" in override:
                result[field.name] = override
            elif (recipe := cls._schema_recipe(field.type)) is not None:
                result[field.name] = {**recipe, **override}
            else:
                recorder(out, field.name)(f"{field.name}.method", "missing_method", f"type '{field.type}' has no default recipe", "add method to the override")
        if out:
            raise SpecValidationError(out)
        if out := check(result, "numpy"):
            raise SpecValidationError(out)
        return result

    @staticmethod
    def _schema_recipe(arrow_type: pa.DataType) -> Dict[str, Any] | None:
        if pa.types.is_boolean(arrow_type):
            return {"method": "boolean", "true_rate": 0.5}
        if pa.types.is_integer(arrow_type):
            return {"method": "integer", "min": 0, "max": min(100, 2 ** arrow_type.bit_width - 1), "int_type": str(arrow_type)}
        if pa.types.is_floating(arrow_type):
            return {"method": "float", "min": 0, "max": 1, "decimals": 2}
        if pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
            return {"method": "uuid4"}
        if pa.types.is_date(arrow_type):
            return {"method": "date", "start": "2000-01-01", "end": "2030-12-31"}
        if pa.types.is_timestamp(arrow_type):
            return {"method": "timestamp", "start": "2000-01-01", "end": "2030-12-31"}
        if pa.types.is_decimal(arrow_type) and not pa.types.is_decimal256(arrow_type) and 0 <= arrow_type.scale <= 18:
            maximum = (10 ** min(arrow_type.precision, 15) - 1) / 10 ** arrow_type.scale
            return {"method": "decimal", "min": 0, "max": min(1000, maximum), "scale": arrow_type.scale}
        if pa.types.is_null(arrow_type):
            return {"method": "constant", "value": None}
        return None

    @classmethod
    def customers(cls) -> Dict[str, Any]:
        """
        Return the customer profiles RandSpec (6 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 6 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.customers(), seed=1).size(5).get_df().columns)
        ['customer_id', 'age', 'city', 'total_spent', 'is_premium', 'registration_date']
        """
        return {
            "customer_id": {"method": "uuid4"},
            "age": {"method": "integer", "min": 18, "max": 80, "int_type": "int32"},
            "city": {
                "method": "choice",
                "values": ["São Paulo", "Rio de Janeiro", "Belo Horizonte",
                            "Salvador", "Brasília", "Curitiba", "Porto Alegre"]
            },
            "total_spent": {"method": "normal", "mean": 1500.0, "std": 500.0, "decimals": 2},
            "is_premium": {"method": "boolean", "true_rate": 0.15},
            "registration_date": {
                "method": "date_text",
                "start": "2020-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            }
        }

    @classmethod
    def products(cls) -> Dict[str, Any]:
        """
        Return the product catalog RandSpec (7 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 7 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.products(), seed=1).size(5).get_df().columns)
        ['product_id', 'sku', 'name', 'price', 'stock_quantity', 'category', 'is_active']
        """
        return {
            "product_id": {"method": "uuid4"},
            "sku": {"method": "digit_string", "length": 8},
            "name": {
                "method": "choice",
                "values": ["Laptop Pro", "Wireless Mouse", "USB-C Cable",
                            "Mechanical Keyboard", "Monitor 27inch", "Webcam HD",
                            "Headset Gaming", "SSD 1TB", "RAM 16GB", "Charger USB"]
            },
            "price": {"method": "float", "min": 9.99, "max": 2999.99, "decimals": 2},
            "stock_quantity": {"method": "integer", "min": 0, "max": 500, "int_type": "int32"},
            "category": {
                "method": "weighted_choice",
                "weights": {"Electronics": 40, "Accessories": 30, "Computers": 20, "Peripherals": 10}
            },
            "is_active": {"method": "boolean", "true_rate": 0.85}
        }

    @classmethod
    def orders(cls) -> Dict[str, Any]:
        """
        Return the e-commerce orders RandSpec (6 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 6 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.orders(), seed=1).size(5).get_df().columns)
        ['order_id', 'customer_id', 'amount', 'order_timestamp', 'status', 'payment_method']
        """
        return {
            "order_id": {"method": "uuid4"},
            "customer_id": {"method": "uuid4"},
            "amount": {"method": "normal", "mean": 200.0, "std": 100.0, "decimals": 2},
            "order_timestamp": {
                "method": "epoch_seconds",
                "start": "2025-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "status": {
                "method": "weighted_choice",
                "weights": {"completed": 70, "pending": 20, "cancelled": 10}
            },
            "payment_method": {
                "method": "choice",
                "values": ["credit_card", "debit_card", "pix", "boleto"]
            }
        }

    @classmethod
    def transactions(cls) -> Dict[str, Any]:
        """
        Return the financial transactions RandSpec (7 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 7 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.transactions(), seed=1).size(5).get_df().columns)
        ['transaction_id', 'account_id', 'amount', 'transaction_type', 'timestamp', 'is_approved', 'fee']
        """
        return {
            "transaction_id": {"method": "uuid4"},
            "account_id": {"method": "uuid4"},
            "amount": {"method": "float", "min": 10.0, "max": 5000.0, "decimals": 2},
            "transaction_type": {
                "method": "choice",
                "values": ["deposit", "withdrawal", "transfer", "payment"]
            },
            "timestamp": {
                "method": "epoch_seconds",
                "start": "2025-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "is_approved": {"method": "boolean", "true_rate": 0.90},
            "fee": {"method": "float", "min": 0.0, "max": 50.0, "decimals": 2}
        }

    @classmethod
    def employees(cls) -> Dict[str, Any]:
        """
        Return the employee records RandSpec (8 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 8 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.employees(), seed=1).size(5).get_df().columns)
        ['employee_id', 'department', 'position', 'salary', 'hire_date', 'age', 'is_remote', 'performance_score']
        """
        return {
            "employee_id": {"method": "uuid4"},
            "department": {
                "method": "weighted_choice",
                "weights": {"Engineering": 50, "Product": 20, "Data": 15, "Operations": 15}
            },
            "position": {
                "method": "choice",
                "values": ["Software Engineer", "Data Analyst", "Product Manager",
                            "DevOps Engineer", "QA Engineer", "Designer"]
            },
            "salary": {"method": "normal", "mean": 50000.0, "std": 15000.0, "decimals": 2},
            "hire_date": {
                "method": "date_text",
                "start": "2018-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "age": {"method": "integer", "min": 22, "max": 65, "int_type": "int32"},
            "is_remote": {"method": "boolean", "true_rate": 0.30},
            "performance_score": {"method": "float", "min": 0.0, "max": 10.0, "decimals": 1}
        }

    @classmethod
    def sensors(cls) -> Dict[str, Any]:
        """
        Return the IoT sensor readings RandSpec (7 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 7 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.sensors(), seed=1).size(5).get_df().columns)
        ['sensor_id', 'device_name', 'temperature', 'humidity', 'battery_level', 'timestamp', 'is_online']
        """
        return {
            "sensor_id": {"method": "uuid4"},
            "device_name": {"method": "digit_string", "length": 6},
            "temperature": {"method": "normal", "mean": 25.0, "std": 5.0, "decimals": 1},
            "humidity": {"method": "float", "min": 30.0, "max": 90.0, "decimals": 1},
            "battery_level": {"method": "integer", "min": 0, "max": 100, "int_type": "int32"},
            "timestamp": {
                "method": "epoch_seconds",
                "start": "2025-10-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "is_online": {"method": "boolean", "true_rate": 0.95}
        }

    @classmethod
    def users(cls) -> Dict[str, Any]:
        """
        Return the application users RandSpec (7 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 7 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.users(), seed=1).size(5).get_df().columns)
        ['user_id', 'username', 'signup_date', 'login_count', 'subscription_plan', 'is_active', 'engagement_score']
        """
        return {
            "user_id": {"method": "uuid4"},
            "username": {"method": "digit_string", "length": 10},
            "signup_date": {
                "method": "date_text",
                "start": "2023-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "login_count": {"method": "integer", "min": 0, "max": 1000, "int_type": "int32"},
            "subscription_plan": {
                "method": "weighted_choice",
                "weights": {"free": 60, "basic": 25, "premium": 10, "enterprise": 5}
            },
            "is_active": {"method": "boolean", "true_rate": 0.80},
            "engagement_score": {"method": "float", "min": 0.0, "max": 100.0, "decimals": 1}
        }

    @classmethod
    def events(cls) -> Dict[str, Any]:
        """
        Return the system event logs RandSpec (6 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 6 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.events(), seed=1).size(5).get_df().columns)
        ['event_id', 'event_type', 'timestamp', 'duration_ms', 'is_error', 'severity']
        """
        return {
            "event_id": {"method": "uuid4"},
            "event_type": {
                "method": "choice",
                "values": ["user_login", "user_logout", "page_view",
                            "api_call", "database_query", "file_upload"]
            },
            "timestamp": {
                "method": "epoch_seconds",
                "start": "2025-10-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "duration_ms": {"method": "integer", "min": 0, "max": 5000, "int_type": "int32"},
            "is_error": {"method": "boolean", "true_rate": 0.10},
            "severity": {
                "method": "weighted_choice",
                "weights": {"info": 70, "warning": 20, "error": 8, "critical": 2}
            }
        }

    @classmethod
    def sales(cls) -> Dict[str, Any]:
        """
        Return the sales records RandSpec (8 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 8 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.sales(), seed=1).size(5).get_df().columns)
        ['transaction_id', 'sale_id', 'product_id', 'amount', 'quantity', 'sales_rep', 'sale_date', 'is_wholesale']
        """
        return {
            "transaction_id": {"method": "uuid4"},
            "sale_id": {"method": "digit_string", "length": 10},
            "product_id": {"method": "digit_string", "length": 8},
            "amount": {"method": "normal", "mean": 500.0, "std": 200.0, "decimals": 2},
            "quantity": {"method": "integer", "min": 1, "max": 50, "int_type": "int32"},
            "sales_rep": {
                "method": "choice",
                "values": ["Alice Smith", "Bob Johnson", "Carol Williams",
                            "David Brown", "Emma Davis", "Frank Miller"]
            },
            "sale_date": {
                "method": "date_text",
                "start": "2025-01-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            },
            "is_wholesale": {"method": "boolean", "true_rate": 0.20}
        }

    @classmethod
    def devices(cls) -> Dict[str, Any]:
        """
        Return the device inventory RandSpec (7 Fields).

        Returns
        -------
        dict
            RandSpec mapping each of the 7 fields to its method and parameters.

        Examples
        --------
        >>> from rand_engine import DataGenerator, RandSpecs
        >>> list(DataGenerator(RandSpecs.devices(), seed=1).size(5).get_df().columns)
        ['device_id', 'serial_number', 'firmware_version', 'uptime_hours', 'status', 'is_critical', 'last_seen']
        """
        return {
            "device_id": {"method": "uuid4"},
            "serial_number": {"method": "digit_string", "length": 12},
            "firmware_version": {
                "method": "choice",
                "values": ["v1.0.0", "v1.1.0", "v1.2.0", "v2.0.0", "v2.1.0"]
            },
            "uptime_hours": {"method": "normal", "mean": 500.0, "std": 200.0, "decimals": 1},
            "status": {
                "method": "weighted_choice",
                "weights": {"online": 80, "offline": 10, "maintenance": 7, "error": 3}
            },
            "is_critical": {"method": "boolean", "true_rate": 0.15},
            "last_seen": {
                "method": "epoch_seconds",
                "start": "2025-10-01", "end": "2025-10-30", "date_format": "%Y-%m-%d"
            }
        }
