from rand_engine import DataGenerator  # noqa: F401

spec = {
    "id": {"method": "pk", "start": 1},
    "name": {"method": "choice", "values": ["ana", "bia", "caio"]},
    "amount": {"method": "integers", "min": 1, "max": 500},
    "status": {"method": "choice", "values": ["new", "paid"]},
}
