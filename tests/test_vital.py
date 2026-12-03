import warnings
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik import _nip
from tuik.errors import TuikDataWarning

FIRST = ["year", "level", "province_code", "province"]
INT, FLT = "Int64", "Float64"

# function -> (columns with dtype, datasets, page, Türkiye 2025 values, İzmir 2025 values)
SPECS: dict[str, Any] = {
    "births": (
        [("births", INT), ("crude_birth_rate", FLT), ("total_fertility_rate", FLT)],
        ["CanliDogum", "KabaDogumHizi", "ToplamDoHizi"],
        "Dogum",
        [895374, 10.4, 1.4],
        [34413, 7.6, 1.1],
    ),
    "deaths": (
        [
            ("deaths", INT),
            ("crude_death_rate", FLT),
            ("infant_deaths", INT),
            ("infant_mortality_rate", FLT),
            ("under5_deaths", INT),
            ("under5_mortality_rate", FLT),
        ],
        [
            "Olum",
            "KabaOlumHizi",
            "BebekOlumu",
            "BebekOlumHizi",
            "BesYasAltiOlum",
            "BesYasAltiOlumHizi",
        ],
        "Olum",
        [491684, 5.7, 6988, 7.8, 8546, 9.5],
        [31494, 7.0, 224, 6.5, 270, 7.8],
    ),
    "marriages": (
        [
            ("marriages", INT),
            ("crude_marriage_rate", FLT),
            ("mean_age_first_marriage_male", FLT),
            ("mean_age_first_marriage_female", FLT),
        ],
        ["Evlenme", "KabaEvlenmeHizi", "OrtaIlkEvlenYasi"],
        "Evlenme",
        [552237, 6.4, 28.5, 26.0],
        [27951, 6.2, 29.3, 26.9],
    ),
    "divorces": (
        [("divorces", INT), ("crude_divorce_rate", FLT)],
        ["Bosanma", "KabaBosanmaHizi"],
        "Bosanma",
        [193793, 2.26],
        [14762, 3.28],
    ),
}
NAMES = list(SPECS)


@pytest.mark.parametrize("fn", NAMES)
def test_country(fn: str, fake_nip: Any) -> None:
    cols, datasets, page, country, _ = SPECS[fn]
    df = getattr(tuik, fn)()
    assert list(df.columns) == [*FIRST, *(c for c, _ in cols)]
    assert str(df["year"].dtype) == "int64"
    assert str(df["province_code"].dtype) == INT
    for c, t in cols:
        assert str(df[c].dtype) == t, c
    assert set(df.level) == {"country"} and set(df.province) == {"Türkiye"}
    assert df.province_code.isna().all()
    assert df.year.is_monotonic_increasing and df.index.tolist() == list(range(len(df)))
    row = df[df.year == 2025]
    assert [row[c].iloc[0] for c, _ in cols] == country
    assert df.attrs["datasets"] == datasets
    assert df.attrs["source_url"] == f"https://nip.tuik.gov.tr/?value={page}"
    assert pd.Timestamp(df.attrs["retrieved_at"]).tzinfo is not None
    assert [c[2] for c in fake_nip.calls] == datasets
    assert {c[1] for c in fake_nip.calls} == {""}


@pytest.mark.parametrize("fn", NAMES)
def test_all_provinces(fn: str, fake_nip: Any) -> None:
    cols, _, _, _, izmir = SPECS[fn]
    df = getattr(tuik, fn)("all")
    assert set(df.level) == {"province"}
    assert len(df) == 81 * df.year.nunique()
    assert df.province_code.notna().all()
    assert df.equals(
        df.sort_values(["year", "province_code"], kind="stable").reset_index(drop=True)
    )
    row = df[(df.year == 2025) & (df.province_code == 35)]
    assert row.province.tolist() == ["İzmir"]
    assert [row[c].iloc[0] for c, _ in cols] == izmir


@pytest.mark.parametrize("fn", NAMES)
def test_province_filter(fn: str, fake_nip: Any) -> None:
    cols, _, _, _, izmir = SPECS[fn]
    df = getattr(tuik, fn)(province="izmir", year=2025)
    assert df.province_code.tolist() == [35]
    assert [df[c].iloc[0] for c, _ in cols] == izmir
    assert {c[1] for c in fake_nip.calls} == {"Hepsi"}


@pytest.mark.parametrize("fn", NAMES)
def test_unavailable_year(fn: str, fake_nip: Any) -> None:
    with pytest.raises(ValueError, match="Available years"):
        getattr(tuik, fn)(year=2005 if fn != "divorces" else 1990)


@pytest.mark.parametrize("fn", NAMES)
def test_registry_headers_match_column_count(fn: str) -> None:
    cols, datasets, *_ = SPECS[fn]
    assert sum(len(_nip.DATASETS[d].header["province"]) - 2 for d in datasets) == len(cols)


def _doctor(fake_nip: Any, dataset: str, old: str, new: str) -> None:
    key = (dataset, "")
    assert old in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace(old, new, 1)


# (function, dataset, column, a country cell as printed in the 2025 row)
DOCTORED = [
    ("births", "CanliDogum", "births", "895.374", "895.375"),
    ("deaths", "BebekOlumu", "infant_deaths", "6.988", "6.989"),
    ("marriages", "Evlenme", "marriages", "552.237", "552.238"),
    ("divorces", "Bosanma", "divorces", "193.793", "193.794"),
]


@pytest.mark.parametrize(("fn", "dataset", "column", "old", "new"), DOCTORED)
def test_country_total_check(
    fn: str, dataset: str, column: str, old: str, new: str, fake_nip: Any
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        getattr(tuik, fn)()  # caches the real country tables
        getattr(tuik, fn)("all")  # real data: silent
    tuik.clear_cache()
    _doctor(fake_nip, dataset, old, new)
    getattr(tuik, fn)()
    with pytest.warns(TuikDataWarning, match=rf"\({column}_provinces_total\).*2025 Türkiye"):
        getattr(tuik, fn)("all")


def test_check_skipped_without_cached_country(fake_nip: Any) -> None:
    _doctor(fake_nip, "CanliDogum", "895.374", "895.375")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = tuik.births("all")
    assert isinstance(df, pd.DataFrame)


def test_expired_country_skips_total_check(fake_nip: Any) -> None:
    from datetime import datetime, timedelta, timezone

    from tuik import _cache

    tuik.births()
    key = _nip.cache_key("CanliDogum", "country")
    entry = _cache.read(key)
    assert entry is not None
    doctored = entry.payload.replace("895.374", "895.375", 1)
    assert doctored != entry.payload
    _cache.write(key, doctored, datetime.now(timezone.utc) - timedelta(days=30))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.births("all")  # stale country table is not used as reference
    _cache.write(key, doctored, datetime.now(timezone.utc))
    with pytest.warns(TuikDataWarning, match=r"\(births_provinces_total\)"):
        tuik.births("all")


def test_public_call_emits_one_stale_warning(
    fake_nip: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import datetime, timedelta, timezone

    from tuik import _cache
    from tuik.errors import TuikConnectionError

    tuik.births()
    old = datetime.now(timezone.utc) - timedelta(days=30)
    for name in ("CanliDogum", "KabaDogumHizi", "ToplamDoHizi"):
        key = _nip.cache_key(name, "country")
        entry = _cache.read(key)
        assert entry is not None
        _cache.write(key, entry.payload, old)

    def boom(*args: Any, **kwargs: Any) -> str:
        raise TuikConnectionError("offline")

    monkeypatch.setattr(fake_nip, "fetch_table", boom)
    with pytest.warns(UserWarning) as rec:
        tuik.births()
    stale = [w for w in rec if "using cached data" in str(w.message)]
    assert len(stale) == 1
    msg = str(stale[0].message)
    assert all(f"nip-{n}" in msg for n in ("canlidogum", "kabadogumhizi", "toplamdohizi"))
