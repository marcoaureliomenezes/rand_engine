import pytest
from rand_engine.examples import CommonRandSpecs


@pytest.fixture(scope="function")
def default_size():
    return 10**4


@pytest.fixture(scope="function")
def rand_spec_with_kwargs():
    """Simple spec with kwargs - Use CommonRandSpecs.customers() instead."""
    return CommonRandSpecs.customers()
 

@pytest.fixture(scope="function")
def rand_spec_lambda_with_kwargs():
    """Lambda spec with kwargs - Returns callable that generates customers spec."""
    return lambda: CommonRandSpecs.customers()


@pytest.fixture(scope="function")
def rand_spec_with_args():
    """Spec using args instead of kwargs - Use CommonRandSpecs.customers() instead."""
    return CommonRandSpecs.customers()


@pytest.fixture(scope="function")
def rand_spec_with_related_columns():
    """Spec with correlated columns - Combined from RandSpecs."""
    
    # Combine specs to include all correlation types
    return {
        "id":        dict(method="digit_string", length=8),
        "age":       dict(method="integer", min=0, max=100),
        # From simple_client_2 - choice_map
        "device_plat": dict(
                    method="choice_map", cols = ["device_type", "os_type"],
                    map={
                       "smartphone": ["android","IOS"], 
                       "desktop": ["linux", "windows"]
        }),
        # From simple_client_3 - weighted_choice_map
        "deriv_tip": dict(
                    method="weighted_choice_map", cols = ["op", "tip_op"],
                    map={
                       "OPC": [ ("C_OPC", 8), ("V_OPC", 2)], 
                       "SWP": [ ("C_SWP", 6), ("V_SWP", 4)]
        }),
        # From simple_client_4 - choice_levels
        "empresa": dict(
                    method="choice_levels", cols = ["setor", "sub_setor", "porte", "codigo_municipio"],
                    map={
                      "setor_1": [
                          ["agro", "mineração", "petróleo", "pecuária"], [None], ["01", "02"]], 
                      "setor_2": [
                          ["indústria", "construção"], ["micro", "pequena", "média"], ["03", "04", "05"]]
        }),
    }


@pytest.fixture(scope="function")
def rand_spec_case_1_transformer():
    """Spec with transformers - Use CommonRandSpecs.users() instead (has uppercase transformer)."""
    return CommonRandSpecs.users()



@pytest.fixture(scope="function")
def rand_engine_splitable_benchmark_baseline():
  return {
    "id":        dict(method="digit_string", length=8),
    "device": dict(method="choice", values=["mobile", "desktop"]),
    "platform": dict(method="choice", values=["IOS", "Android", "Windows", "MacOS", "Linux"]),
    "http_request": dict(method="choice", values=["GET /home", "GET /login", "POST /login", "GET /logout"]),
    "http_status": dict(method="choice", values=["200", "201", "400", "404", "500"]),
  }
