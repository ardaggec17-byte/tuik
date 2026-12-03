import re
from pathlib import Path

import tuik
from tuik.errors import (
    ProvinceNotFoundError,
    TuikConnectionError,
    TuikDataWarning,
    TuikError,
    TuikResponseError,
)


def test_version():
    text = (Path(__file__).parents[1] / "src" / "tuik" / "_version.py").read_text(encoding="utf-8")
    match = re.search(r'__version__ = "([^"]+)"', text)
    assert match is not None
    assert tuik.__version__ == match.group(1)


def test_hierarchy():
    assert issubclass(TuikConnectionError, TuikError)
    assert issubclass(TuikResponseError, TuikError)
    assert issubclass(ProvinceNotFoundError, TuikError)
    assert issubclass(ProvinceNotFoundError, ValueError)
    assert issubclass(TuikDataWarning, UserWarning)
