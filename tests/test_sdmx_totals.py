"""Tests for the SDMX totals check (``tuik._sdmx_tidy.check_totals``)."""

from __future__ import annotations

import math
import warnings

import pytest

from tuik._sdmx import Obs
from tuik._sdmx_struct import Dimension, Structure
from tuik._sdmx_tidy import check_totals, tidy
from tuik.errors import TuikDataWarning

YEARS = [str(y) for y in range(2015, 2025)]
SEX = Dimension("SEX", "Cinsiyet", {"_T": "Toplam", "M": "Erkek", "F": "Kadın"})


def _table(
    values: dict[str, list[float]],
    dim: Dimension = SEX,
    other: dict[str, str] | None = None,
) -> list[tuple[dict[str, str], list[Obs]]]:
    return [
        ({dim.id: code, **(other or {})}, [(p, v, {}) for p, v in zip(YEARS, vals)])
        for code, vals in values.items()
    ]


def _check(series: list[tuple[dict[str, str], list[Obs]]], *dims: Dimension) -> list[str]:
    struct = Structure(list(dims) or [SEX], {}, "X")
    return check_totals(tidy(series, struct), struct)


def _counts() -> dict[str, list[float]]:
    male = [float(10 + i) for i in range(10)]
    female = [float(20 + i) for i in range(10)]
    return {"_T": [m + f for m, f in zip(male, female)], "M": male, "F": female}


def test_consistent_totals_are_silent() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(_counts())) == []


def test_wrong_total_in_an_additive_table_warns() -> None:
    values = _counts()
    values["_T"][9] += 5  # 2024
    with pytest.warns(TuikDataWarning, match=r"cinsiyet.*2024 Toplam"):
        found = _check(_table(values))
    assert found == ["2024 Toplam"]


def test_rounding_differences_are_tolerated() -> None:
    values = _counts()
    values["_T"][3] += 1  # one unit off: rounding in TÜİK's published figures
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_index_tables_are_not_checked() -> None:
    values = {"_T": [100.0 + i for i in range(10)], "M": [99.0] * 10, "F": [101.0] * 10}
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_single_part_groups_do_not_count() -> None:
    # Index tables where a total has one part look additive by accident.
    values = {"_T": [100.0 + i for i in range(10)], "M": [100.0 + i for i in range(10)]}
    values["_T"][9] = 200.0
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_missing_part_skips_the_period() -> None:
    values = _counts()
    values["F"][9] = math.nan
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_parent_codes_are_checked() -> None:
    age = Dimension(
        "AGE",
        "Yaş",
        {"Y0_14": "0-14", "Y0_4": "0-4", "Y5_14": "5-14", "Y15": "15+"},
        {"Y0_4": "Y0_14", "Y5_14": "Y0_14"},
    )
    values = {
        "Y0_14": [30.0] * 10,
        "Y0_4": [10.0] * 10,
        "Y5_14": [20.0] * 10,
        "Y15": [50.0] * 10,
    }
    values["Y0_14"][0] = 40.0
    with pytest.warns(TuikDataWarning, match="2015 0-14"):
        assert _check(_table(values, age), age) == ["2015 0-14"]


def test_country_against_regions() -> None:
    area = Dimension("REF_AREA", "Bölge", {"TR": "Türkiye", "TR1": "İstanbul", "TR2": "Batı"})
    values = {"TR": [30.0] * 10, "TR1": [10.0] * 10, "TR2": [20.0] * 10}
    values["TR"][5] = 31.5
    with pytest.warns(TuikDataWarning, match="2020 Türkiye"):
        assert _check(_table(values, area), area) == ["2020 Türkiye"]


def test_checked_within_each_breakdown() -> None:
    unit = Dimension("UNIT", "Birim", {"N": "Sayı", "P": "Yüzde"})
    counts = _table(_counts(), other={"UNIT": "N"})
    shares = _table({"_T": [100.0] * 10, "M": [40.0] * 10, "F": [55.0] * 10}, other={"UNIT": "P"})
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(counts + shares, SEX, unit) == []


def test_all_zero_periods_do_not_make_a_rate_table_additive() -> None:
    # A rate table whose early years are all zero must not look additive.
    values = {"_T": [0.0] * 9 + [2.5], "M": [0.0] * 9 + [2.7], "F": [0.0] * 9 + [2.4]}
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_period_with_a_part_row_absent_is_skipped() -> None:
    labels = {"TR": "Türkiye", "TR1": "İstanbul", "TR2": "Batı", "TR3": "Ege"}
    area = Dimension("REF_AREA", "Bölge", labels)
    series = _table(
        {"TR": [60.0] * 10, "TR1": [10.0] * 10, "TR2": [20.0] * 10, "TR3": [30.0] * 10}, area
    )
    series[3] = (series[3][0], series[3][1][:9])  # TR3 has no 2024 row at all
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(series, area) == []


def test_rounding_tolerance_grows_with_the_number_of_parts() -> None:
    ages = {f"A{i}": f"Yaş {i}" for i in range(7)}
    age = Dimension("AGE", "Yaş", {"_T": "Toplam", **ages})
    values = {code: [10.0] * 10 for code in ages}
    values["_T"] = [70.0] * 10
    values["_T"][4] = 72.0  # seven rounded parts: off by 2 is rounding
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values, age), age) == []


def test_same_period_and_total_listed_once() -> None:
    unit = Dimension("UNIT", "Birim", {"N": "Kişi", "K": "Bin kişi"})
    a, b = _counts(), _counts()
    a["_T"][9] += 5
    b["_T"][9] += 5
    series = _table(a, other={"UNIT": "N"}) + _table(b, other={"UNIT": "K"})
    with pytest.warns(TuikDataWarning) as record:
        found = _check(series, SEX, unit)
    assert found == ["2024 Toplam", "2024 Toplam"]
    assert str(record[0].message).endswith("cinsiyet): 2024 Toplam (2 series)")


def test_small_rates_are_not_taken_for_rounded_counts() -> None:
    # Death rates near 1: parts and total differ by less than one unit, but the
    # values are not rounded whole numbers, so that is no evidence of a sum.
    values = {
        "_T": [1.1 + 0.001 * i for i in range(10)],
        "M": [1.24] * 10,
        "F": [0.81] * 10,
    }
    values["_T"][9] = 3.5
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values)) == []


def test_rounding_tolerance_follows_the_published_decimals() -> None:
    # Shares to one decimal: four rounded parts may add up to 100.2.
    sector = Dimension(
        "S", "Sektör", {"_T": "Toplam", "A": "Tarım", "B": "Sanayi", "C": "İnşaat", "D": "Hizmet"}
    )
    values = {
        "_T": [100.0] * 10,
        "A": [17.2] * 10,
        "B": [20.1] * 10,
        "C": [5.4] * 10,
        "D": [57.3] * 10,
    }
    values["D"][4] = 57.4
    values["B"][4] = 20.2
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values, sector), sector) == []


def test_parts_marked_minus_are_subtracted() -> None:
    # Balance sheets publish contra accounts such as "Reeskontu (-)" as positive
    # figures that the total subtracts.
    item = Dimension(
        "HESAP",
        "Bilanço Hesap",
        {
            "B": "B-Ticari Borçlar",
            "B1": "1-Satıcılar",
            "B2": "2-Borç Senetleri",
            "B3": "3-Borç Senetleri Reeskontu (-)",
        },
        {"B1": "B", "B2": "B", "B3": "B"},
    )
    values = {"B": [1000.0] * 10, "B1": [700.0] * 10, "B2": [350.0] * 10, "B3": [50.0] * 10}
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        assert _check(_table(values, item), item) == []
    values["B"][9] = 1100.0  # as if the contra account were added: an error
    with pytest.warns(TuikDataWarning, match="2024 B-Ticari Borçlar"):
        assert _check(_table(values, item), item) == ["2024 B-Ticari Borçlar"]


def test_contra_rule_reads_turkish_label_in_english_tables() -> None:
    # TÜİK's English label of some contra accounts has no "(-)", e.g.
    # AKTIF_II_A_6 "6-Doubtful Trade Receivables".
    item = Dimension(
        "HESAP",
        "Bilanço Hesap",
        {"A": "A-Ticari Alacaklar", "A1": "1-Alıcılar", "A6": "6-Şüpheli Alacaklar Karşılığı (-)"},
        {"A1": "A", "A6": "A"},
        name_en="Balance Sheet Account",
        labels_en={"A": "A-Trade Receivables", "A1": "1-Buyers", "A6": "6-Doubtful Receivables"},
    )
    values = {"A": [900.0] * 10, "A1": [1000.0] * 10, "A6": [100.0] * 10}
    values["A"][9] = 950.0  # one wrong year: found only if A6 is subtracted
    struct = Structure([item], {}, "X")
    df = tidy(_table(values, item), struct, lang="en")
    assert "6-Doubtful Receivables" in set(df["balance_sheet_account"])
    with pytest.warns(TuikDataWarning, match="2024 A-Trade Receivables"):
        assert check_totals(df, struct, lang="en") == ["2024 A-Trade Receivables"]
