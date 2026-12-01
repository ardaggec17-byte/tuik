import tuik
from tuik.errors import (
    ProvinceNotFoundError,
    TuikConnectionError,
    TuikDataWarning,
    TuikError,
    TuikResponseError,
)


def test_version():
    assert tuik.__version__ == "0.1.0"


def test_hierarchy():
    assert issubclass(TuikConnectionError, TuikError)
    assert issubclass(TuikResponseError, TuikError)
    assert issubclass(ProvinceNotFoundError, TuikError)
    assert issubclass(ProvinceNotFoundError, ValueError)
    assert issubclass(TuikDataWarning, UserWarning)
