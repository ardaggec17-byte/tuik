from datetime import datetime, timezone

import pandas as pd
import pytest

import tuik
from tuik._fetch import attach_attrs

REPO = "https://github.com/ardaggec17-byte/tuik"


def test_cite_package() -> None:
    text = tuik.cite()
    assert "Canpolat, A. E." in text
    assert "tuik" in text
    assert tuik.__version__ in text
    assert "0.2.0" in text
    assert REPO in text
    assert (
        "Unofficial Python client for TÜİK population, migration and vital statistics data" in text
    )


def test_cite_with_df() -> None:
    df = attach_attrs(
        pd.DataFrame({"a": [1]}),
        "https://nip.tuik.gov.tr/Home/IllerArasiGoc",
        datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
    )
    text = tuik.cite(df)
    assert df.attrs["source"] in text
    assert df.attrs["source_url"] in text
    assert "2026-12-02" in text
    assert "Canpolat, A. E." in text
    first, blank, _rest = text.split("\n", 2)
    assert first.startswith(df.attrs["source"])
    assert blank == ""


def test_cite_df_without_source() -> None:
    with pytest.raises(ValueError, match="source"):
        tuik.cite(pd.DataFrame({"a": [1]}))
