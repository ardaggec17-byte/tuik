"""household_size and the 2021 dwelling/building survey tables."""

import warnings
from typing import Any

import pandas as pd
import pytest
from tests.conftest import _PORTAL, FakePortalClient

import tuik
from tuik.errors import TuikDataWarning

FIRST = ["year", "level", "province_code", "province"]
SIZES = [f"size_{i}" for i in range(1, 10)] + ["size_10_plus"]
HS = "HanehalkiBuyukluguneGoreHs"


def _strict(name: str, **kwargs: Any) -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        return tuik.get(name, **kwargs)


def _edit(fake: FakePortalClient, table: str, level: str, old: str, new: str) -> None:
    html = (_PORTAL / f"{table}-{level}.html").read_text(encoding="utf-8")
    assert old in html, old
    fake.override[(table, level)] = html.replace(old, new, 1)


# household_size -------------------------------------------------------------


def test_household_size_country(fake_portal: FakePortalClient) -> None:
    df = _strict("household_size")
    assert list(df.columns) == [*FIRST, *SIZES]
    assert all(df.dtypes[c] == "Int64" for c in SIZES)
    assert list(df["year"]) == list(range(2012, 2026))
    last = df.iloc[-1]
    assert (last["size_1"], last["size_10_plus"]) == (5523321, 174185)
    assert set(df["province"]) == {"Türkiye"}
    assert fake_portal.calls == [(HS, {"value": ""})]


def test_household_size_provinces(fake_portal: FakePortalClient) -> None:
    df = _strict("household_size", province="all")
    assert len(df) == 162 and df["province_code"].nunique() == 81
    assert set(df["level"]) == {"province"}
    assert fake_portal.calls == [(HS, {"value": "Hepsi"})]


def test_household_size_provinces_checked_against_cached_country(
    fake_portal: FakePortalClient,
) -> None:
    tuik.get("household_size")
    _strict("household_size", province="all")
    _edit(fake_portal, HS, "hepsi", "<td>2025</td>", "<td>2025</td>")
    html = fake_portal.override[(HS, "hepsi")]
    first_cell = html.index("<td>2025</td>")
    number = html.index("<td>", first_cell + 20)
    number = html.index("<td>", number + 4)
    end = html.index("</td>", number)
    fake_portal.override[(HS, "hepsi")] = html[: number + 4] + "1.000.000" + html[end:]
    with pytest.warns(TuikDataWarning, match="household_size_provinces_total"):
        tuik.get("household_size", province="all", refresh=True)


# dwellings ------------------------------------------------------------------

DWELLINGS = [
    "households",
    "tenure_owner",
    "tenure_tenant",
    "tenure_other",
    "tenure_unknown",
    "rooms_2_or_fewer",
    "rooms_3",
    "rooms_4",
    "rooms_5_or_more",
    "rooms_per_person",
    "mean_rooms",
    "heating_stove",
    "heating_individual",
    "heating_central",
    "heating_other",
    "heating_unknown",
    "fuel_solid",
    "fuel_natural_gas",
    "fuel_other",
    "fuel_unknown",
]


def test_dwellings_country(fake_portal: FakePortalClient) -> None:
    df = _strict("dwellings")
    assert list(df.columns) == [*FIRST, *DWELLINGS]
    assert df.dtypes["rooms_per_person"] == "Float64" and df.dtypes["mean_rooms"] == "Float64"
    assert df.dtypes["households"] == "Int64"
    assert len(df) == 1
    row = df.iloc[0]
    assert (row["year"], row["province"]) == (2021, "Türkiye")
    assert (row["households"], row["tenure_owner"]) == (25329833, 15384812)
    assert (row["rooms_per_person"], row["mean_rooms"]) == (1.1, 3.5)
    assert (row["heating_stove"], row["heating_unknown"]) == (8861943, 1669)
    assert [c[0] for c in fake_portal.calls] == ["Mulkiyet", "OdaSayisi", "Isitma", "YakitTuru"]
    assert df.attrs["source_url"].endswith("/?value=KonutIstatistikleri")


def test_dwellings_provinces(fake_portal: FakePortalClient) -> None:
    df = _strict("dwellings", province="Adana")
    assert len(df) == 1 and df["households"].iloc[0] == 632875


def test_dwellings_parts_warn_beyond_rounding(fake_portal: FakePortalClient) -> None:
    _edit(fake_portal, "Mulkiyet", "turkiye", "<td>15.384.812</td>", "<td>15.385.812</td>")
    with pytest.warns(TuikDataWarning, match="dwellings_tenure_sum"):
        tuik.get("dwellings")


def test_dwellings_range(fake_portal: FakePortalClient) -> None:
    assert len(tuik.get("dwellings", start=2020, end=2022)) == 1


def test_dwellings_provinces_checked_against_cached_country(
    fake_portal: FakePortalClient,
) -> None:
    tuik.get("dwellings")
    _strict("dwellings", province="all")
    _edit(fake_portal, "Isitma", "hepsi", "<td>ADANA</td>", "<td>ADANA</td>")
    html = fake_portal.override[("Isitma", "hepsi")]
    start = html.index("<td>", html.index("<td>ADANA</td>") + 10)
    start = html.index("<td>", start + 4)  # Soba
    end = html.index("</td>", start)
    total_start = html.index("<td>", html.index("<td>ADANA</td>") + 10)
    total_end = html.index("</td>", total_start)
    old_soba = int(html[start + 4 : end].replace(".", ""))
    old_total = int(html[total_start + 4 : total_end].replace(".", ""))
    html = (
        html[: total_start + 4]
        + f"{old_total + 5000:,}".replace(",", ".")
        + html[total_end : start + 4]
        + f"{old_soba + 5000:,}".replace(",", ".")
        + html[end:]
    )
    fake_portal.override[("Isitma", "hepsi")] = html
    with pytest.warns(TuikDataWarning, match="dwellings_provinces_total"):
        tuik.get("dwellings", province="all", refresh=True)


# dwelling_facilities ----------------------------------------------------------


def test_facilities(fake_portal: FakePortalClient) -> None:
    df = _strict("dwelling_facilities")
    assert list(df.columns) == [*FIRST, "facility", "total", "inside", "outside", "none"]
    assert list(df["facility"]) == ["piped_water", "toilet", "bathroom"]
    row = df.iloc[0]
    assert (row["total"], row["inside"], row["outside"], row["none"]) == (
        25329832,
        25177411,
        140113,
        12308,
    )
    prov = _strict("dwelling_facilities", province="all")
    assert len(prov) == 243


# buildings --------------------------------------------------------------------

BUILDINGS = [
    "households",
    "built_1980_or_earlier",
    "built_1981_2000",
    "built_2001_or_later",
    "built_unknown",
    "floors_1",
    "floors_2",
    "floors_3",
    "floors_4",
    "floors_5",
    "floors_6_or_more",
    "mean_floors",
]


def test_buildings(fake_portal: FakePortalClient) -> None:
    df = _strict("buildings")
    assert list(df.columns) == [*FIRST, *BUILDINGS]
    row = df.iloc[0]
    assert (row["households"], row["built_2001_or_later"]) == (25329833, 12007355)
    assert row["floors_6_or_more"] == 8719286
    assert row["mean_floors"] == pytest.approx(4.97327492862422)
    assert [c[0] for c in fake_portal.calls] == ["InsaYili", "KatSayisi"]
    assert df.attrs["source_url"].endswith("/?value=BinaIstatistikleri")


def test_search_finds_housing() -> None:
    assert tuik.search("hanehalkı büyüklüğü", as_frame=True)["id"].iloc[0] == "household_size"
    assert tuik.search("kiracı", as_frame=True)["id"].iloc[0] == "dwellings"
    assert tuik.search("doğalgaz", as_frame=True)["id"].iloc[0] == "dwellings"
    assert tuik.search("banyo", as_frame=True)["id"].iloc[0] == "dwelling_facilities"
    assert tuik.search("kat sayısı", as_frame=True)["id"].iloc[0] == "buildings"
