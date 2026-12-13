import datetime
import warnings

import pandas as pd
import pytest

from tuik import TuikDataWarning
from tuik._range import apply_range, check_range


def _annual() -> pd.DataFrame:
    df = pd.DataFrame({"year": list(range(2018, 2025)), "v": range(7)})
    df.attrs = {"source": "TÜİK", "source_url": "u"}
    return df


def _monthly() -> pd.DataFrame:
    df = pd.DataFrame({"date": pd.date_range("2024-01-01", "2026-12-01", freq="MS"), "v": 1.0})
    df.attrs = {"source": "TÜİK"}
    return df


def _run(df: pd.DataFrame, start: object, end: object, freq: str) -> pd.DataFrame:
    lo, hi = check_range(start, end, freq)  # type: ignore[arg-type]
    return apply_range(df, lo, hi, freq, "cov")  # type: ignore[arg-type]


def test_annual_inclusive() -> None:
    assert _run(_annual(), 2020, 2022, "annual")["year"].tolist() == [2020, 2021, 2022]


def test_monthly_strings() -> None:
    out = _run(_monthly(), "2024-07", "2026-08", "monthly")
    assert out["date"].iloc[0] == pd.Timestamp("2024-07-01")
    assert out["date"].iloc[-1] == pd.Timestamp("2026-08-01")


def test_monthly_whole_years() -> None:
    out = _run(_monthly(), 2024, 2025, "monthly")
    assert out["date"].iloc[0] == pd.Timestamp("2024-01-01")
    assert out["date"].iloc[-1] == pd.Timestamp("2025-12-01")


def test_only_start() -> None:
    assert _run(_annual(), 2023, None, "annual")["year"].tolist() == [2023, 2024]


def test_only_end() -> None:
    assert _run(_annual(), None, 2019, "annual")["year"].tolist() == [2018, 2019]


def test_start_after_end_raises() -> None:
    with pytest.raises(ValueError, match="start .* after end"):
        check_range(2024, 2020, "annual")
    with pytest.raises(ValueError, match="start .* after end"):
        check_range("2024-08", "2024-07", "monthly")


@pytest.mark.parametrize(
    ("start", "freq", "exc"),
    [
        ("20x4", "annual", ValueError),
        ("2024-07", "annual", ValueError),
        ("2024-13", "monthly", ValueError),
        (True, "annual", TypeError),
        (2.5, "monthly", TypeError),
    ],
)
def test_bad_types(start: object, freq: str, exc: type[Exception]) -> None:
    with pytest.raises(exc):
        check_range(start, None, freq)  # type: ignore[arg-type]


def test_empty_warns() -> None:
    with pytest.warns(TuikDataWarning, match="cov"):
        out = _run(_annual(), 2030, 2031, "annual")
    assert out.empty
    assert list(out.columns) == ["year", "v"]


def test_no_range_no_warning() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = _run(_annual(), None, None, "annual")
    assert len(out) == 7


def test_attrs_kept() -> None:
    df = _annual()
    assert _run(df, 2020, 2021, "annual").attrs == df.attrs


def test_annual_year_as_text() -> None:
    # students type start="2020" as often as start=2020
    assert _run(_annual(), "2020", " 2022 ", "annual")["year"].tolist() == [2020, 2021, 2022]


def test_annual_dates_use_their_year() -> None:
    out = _run(_annual(), pd.Timestamp("2020-06-30"), datetime.date(2021, 1, 1), "annual")
    assert out["year"].tolist() == [2020, 2021]


def test_monthly_year_as_text_is_whole_year() -> None:
    out = _run(_monthly(), "2025", "2025", "monthly")
    assert out["date"].iloc[0] == pd.Timestamp("2025-01-01")
    assert out["date"].iloc[-1] == pd.Timestamp("2025-12-01")


def test_monthly_dates_mean_their_month() -> None:
    # e.g. start=df["date"].max() from an earlier call, or datetime.date.today()
    out = _run(
        _monthly(), pd.Timestamp("2026-08-15"), datetime.datetime(2026, 10, 3, 12), "monthly"
    )
    assert out["date"].tolist() == list(pd.date_range("2026-08-01", "2026-10-01", freq="MS"))
