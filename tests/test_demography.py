import re
import warnings
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik import _nip
from tuik.errors import TuikDataWarning

FIRST = ["year", "level", "province_code", "province"]
INT, FLT = "Int64", "Float64"

AGE_COLS = [
    ("total", INT),
    ("age_0_14", INT),
    ("age_15_64", INT),
    ("age_65_plus", INT),
    ("male", INT),
    ("age_0_14_male", INT),
    ("age_15_64_male", INT),
    ("age_65_plus_male", INT),
    ("female", INT),
    ("age_0_14_female", INT),
    ("age_15_64_female", INT),
    ("age_65_plus_female", INT),
    ("unknown", INT),
    ("unknown_male", INT),
    ("unknown_female", INT),
    ("age_0_14_pct", FLT),
    ("age_15_64_pct", FLT),
    ("age_65_plus_pct", FLT),
    ("total_dependency_ratio", FLT),
    ("child_dependency_ratio", FLT),
    ("old_age_dependency_ratio", FLT),
]

# function -> (columns, datasets, page, Türkiye year, Türkiye values, İzmir year, İzmir values)
SPECS: dict[str, Any] = {
    "population_indicators": (
        [
            ("growth_rate", FLT),
            ("density", FLT),
            ("median_age", FLT),
            ("median_age_male", FLT),
            ("median_age_female", FLT),
        ],
        ["NufusArtisHizi", "NufusYogunlugu", "OrtancaYas"],
        "NufusArtisHizi",
        2025,
        [5.0, 112.0, 34.9, 34.2, 35.7],
        2025,
        [2.4, 376.0, 39.5, 38.3, 40.6],
    ),
    "age_dependency": (
        AGE_COLS,
        ["YasBagimlilikOrani"],
        "YasBagimlilikOrani",
        2025,
        [86092168, 17530723, 58978386, 9583059]
        + [43059434, 8992538, 29781806, 4285090]
        + [43032734, 8538185, 29196580, 5297969]
        + [0, 0, 0, 20.4, 68.5, 11.1, 46.0, 29.7, 16.2],
        2025,
        [4504185, 740000, 3138211, 625974]
        + [2227738, 379813, 1571472, 276453]
        + [2276447, 360187, 1566739, 349521]
        + [0, 0, 0, 16.4, 69.7, 13.9, 43.5, 23.6, 19.9],
    ),
    "households": (
        [
            ("households", INT),
            ("mean_household_size", FLT),
            ("one_person", INT),
            ("nuclear_family_plus_others", INT),
            ("single_nuclear_family", INT),
            ("multi_person_no_nuclear", INT),
        ],
        ["HanehalkiSayisi", "OrtalamaHanehalkiBuyuklugu", "HanehalkiTipi"],
        "HanehalkiSayisi",
        2025,
        [26977795, 3.1, 5523321, 3640617, 16928026, 885831],
        2025,
        [1585873, 2.7, 375380, 208377, 951143, 50973],
    ),
    "foreign_population": (
        [("total", INT), ("male", INT), ("female", INT)],
        ["YabanciNufusBuyuklugu"],
        "YabanciNufusBuyuklugu",
        2025,
        [1519515, 748935, 770580],
        2025,
        [42962, 18350, 24612],
    ),
}
NAMES = list(SPECS)


@pytest.mark.parametrize("fn", NAMES)
def test_country(fn: str, fake_nip: Any) -> None:
    cols, datasets, page, ycountry, country, _, _ = SPECS[fn]
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # real data is consistent
        df = getattr(tuik, fn)()
    assert list(df.columns) == [*FIRST, *(c for c, _ in cols)]
    assert str(df["year"].dtype) == "int64"
    assert str(df["province_code"].dtype) == INT
    for c, t in cols:
        assert str(df[c].dtype) == t, c
    assert set(df.level) == {"country"} and set(df.province) == {"Türkiye"}
    assert df.province_code.isna().all()
    assert df.year.is_monotonic_increasing and df.index.tolist() == list(range(len(df)))
    row = df[df.year == ycountry]
    assert [row[c].iloc[0] for c, _ in cols] == country
    assert df.attrs["datasets"] == datasets
    assert df.attrs["source_url"] == f"https://nip.tuik.gov.tr/?value={page}"
    assert pd.Timestamp(df.attrs["retrieved_at"]).tzinfo is not None
    assert [c[2] for c in fake_nip.calls] == datasets
    assert {c[1] for c in fake_nip.calls} == {""}


@pytest.mark.parametrize("fn", NAMES)
def test_province_filter(fn: str, fake_nip: Any) -> None:
    cols, _, _, _, _, yizmir, izmir = SPECS[fn]
    df = getattr(tuik, fn)(province="izmir", year=yizmir)
    assert df.province_code.tolist() == [35]
    assert df.province.tolist() == ["İzmir"]
    assert [df[c].iloc[0] for c, _ in cols] == izmir
    assert {c[1] for c in fake_nip.calls} == {"Hepsi"}


@pytest.mark.parametrize("fn", NAMES)
def test_all_provinces_sorted(fn: str, fake_nip: Any) -> None:
    df = getattr(tuik, fn)("all")
    assert set(df.level) == {"province"}
    assert df.province_code.notna().all()
    assert df.equals(
        df.sort_values(["year", "province_code"], kind="stable").reset_index(drop=True)
    )


@pytest.mark.parametrize("fn", NAMES)
def test_unavailable_year(fn: str, fake_nip: Any) -> None:
    with pytest.raises(ValueError, match="Available years"):
        getattr(tuik, fn)(year=1900)


@pytest.mark.parametrize("fn", NAMES)
def test_registry_headers_match_column_count(fn: str) -> None:
    cols, datasets, *_ = SPECS[fn]
    extra = 1 if fn == "households" else 0  # HanehalkiTipi "Toplam" is dropped
    assert sum(len(_nip.DATASETS[d].header["province"]) - 2 for d in datasets) == len(cols) + extra


def test_age_dependency_header_mapping() -> None:
    """Each English name sits at the TÜİK header it means (positional mapping)."""
    headers = _nip.DATASETS["YasBagimlilikOrani"].header["province"][2:]
    expected = {
        "total": "Toplam",
        "age_0_14": "Toplam (0-14)",
        "age_65_plus": "Toplam (65+)",
        "male": "Erkek",
        "age_15_64_male": "Erkek (15-64)",
        "female": "Kadın",
        "age_65_plus_female": "Kadın (65+)",
        "unknown": "Bilinmeyen Toplam",
        "unknown_male": "Bilinmeyen Erkek",
        "unknown_female": "Bilinmeyen Kadın",
        "age_0_14_pct": "Oran (0-14) (%)",
        "age_65_plus_pct": "Oran (65+) (%)",
        "total_dependency_ratio": "Toplam Bağımlılık Oranı (%)",
        "child_dependency_ratio": "Çocuk Bağımlılık Oranı (%)",
        "old_age_dependency_ratio": "Yaşlı Bağımlılık Oranı (%)",
    }
    names = [c for c, _ in AGE_COLS]
    assert len(names) == len(headers) == 21
    for english, turkish in expected.items():
        assert headers[names.index(english)] == turkish


def test_population_indicators_keeps_rows_with_missing_sources(fake_nip: Any) -> None:
    df = tuik.population_indicators("all", year=1935)
    assert len(df) == 57  # only NufusYogunlugu has 1935
    assert df.density.notna().all()
    missing = ["growth_rate", "median_age", "median_age_male", "median_age_female"]
    assert df[missing].isna().all().all()
    assert str(df.growth_rate.dtype) == FLT
    adana = df[df.province == "Adana"].iloc[0]
    assert adana.density == 19.0 and adana.province_code == 1
    full = tuik.population_indicators("all")
    assert full.year.unique().tolist() == [1935, 1985, 2008, 2010, 2015, 2017, 2025]


def test_population_indicators_density_is_float(fake_nip: Any) -> None:
    df = tuik.population_indicators()
    assert df.density.tolist() == [21.0, 95.0, 112.0]
    assert str(df.density.dtype) == FLT


def test_households_toplam_dropped_and_partial_years(fake_nip: Any) -> None:
    df = tuik.households()
    assert "household_types_total" not in df.columns and "Toplam" not in df.columns
    assert df.year.tolist() == [2008, 2012, 2014, 2017, 2019, 2020, 2025]
    row = df[df.year == 2014].iloc[0]
    assert pd.isna(row.households) and row.one_person == 2931085


def test_marital_status_long_format(fake_nip: Any) -> None:
    df = tuik.marital_status()
    assert list(df.columns) == [*FIRST, "status", "sex", "count"]
    assert str(df["count"].dtype) == INT
    assert len(df) == 3 * 6 * 3
    first = df[df.year == 1935]
    statuses = ("total", "never_married", "married", "divorced", "widowed", "unknown")
    assert first.status.tolist() == [s for s in statuses for _ in range(3)]
    assert first.sex.tolist() == ["total", "male", "female"] * 6
    assert first["count"].tolist()[:6] == [16157450, 7936512, 8220938, 8397292, 4611363, 3785929]
    row = df[(df.year == 2025) & (df.status == "widowed") & (df.sex == "female")]
    assert row["count"].tolist() == [3286697]
    assert df.attrs["datasets"] == ["MedeniDurum"]
    assert df.attrs["source_url"] == "https://nip.tuik.gov.tr/?value=MedeniDurum"


def test_marital_status_provinces_shape_and_values(fake_nip: Any) -> None:
    df = tuik.marital_status("all")
    assert len(df) == 81 * 3 * 18
    izmir = df[(df.province_code == 35) & (df.year == 2025)]
    assert izmir.iloc[0][["status", "sex", "count"]].tolist() == ["total", "total", 3764185]
    divorced_female = izmir[(izmir.status == "divorced") & (izmir.sex == "female")]
    assert divorced_female["count"].tolist() == [177994]


def _doctor(fake_nip: Any, dataset: str, old: str, new: str) -> None:
    key = (dataset, "")
    assert old in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace(old, new, 1)


def _fired(rec: Any) -> set[str]:
    names = set()
    for w in rec:
        assert issubclass(w.category, TuikDataWarning)
        match = re.search(r"inconsistency \((\w+)\)", str(w.message))
        assert match, str(w.message)
        names.add(match.group(1))
    return names


# (function, dataset, cell as printed, doctored cell, exact set of checks that fire)
DOCTORED = [
    (
        "age_dependency",
        "YasBagimlilikOrani",
        "86.092.168",
        "86.092.169",
        {"age_groups_total_total"},
    ),
    ("age_dependency", "YasBagimlilikOrani", "43.059.434", "43.059.435", {"age_groups_total_male"}),
    (
        "age_dependency",
        "YasBagimlilikOrani",
        "43.032.734",
        "43.032.735",
        {"age_groups_total_female"},
    ),
    ("households", "HanehalkiTipi", "26.977.795", "26.977.796", {"household_types_total"}),
    ("households", "HanehalkiTipi", "5.523.321", "5.523.322", {"household_types_sum"}),
    (
        "foreign_population",
        "YabanciNufusBuyuklugu",
        "1.519.515",
        "1.519.516",
        {"foreign_male_female_total"},
    ),
    (
        "marital_status",
        "MedeniDurum",
        "20.678.781",
        "20.678.782",
        {"marital_married_male_female_total", "marital_statuses_total_male"},
    ),
    (
        "marital_status",
        "MedeniDurum",
        "68.561.445",
        "68.561.446",
        {"marital_total_male_female_total", "marital_statuses_total_total"},
    ),
    (
        "marital_status",
        "MedeniDurum",
        "574.057",
        "574.058",
        {"marital_widowed_male_female_total", "marital_statuses_total_male"},
    ),
]


@pytest.mark.parametrize(("fn", "dataset", "old", "new", "checks"), DOCTORED)
def test_checks_fire_on_doctored_data(
    fn: str, dataset: str, old: str, new: str, checks: set[str], fake_nip: Any
) -> None:
    _doctor(fake_nip, dataset, old, new)
    with pytest.warns(TuikDataWarning) as rec:
        getattr(tuik, fn)()
    assert _fired(rec) == checks
    assert all("2025 Türkiye" in str(w.message) for w in rec)


# (function, dataset, country cell as printed in 2025, doctored cell, checks that fire)
PROVINCE_TOTALS = [
    ("households", "HanehalkiSayisi", "26.977.795", "26.977.796", {"households_provinces_total"}),
    (
        "foreign_population",
        "YabanciNufusBuyuklugu",
        "1.519.515",
        "1.519.516",
        {"total_provinces_total"},
    ),
    ("foreign_population", "YabanciNufusBuyuklugu", "748.935", "748.936", {"male_provinces_total"}),
    (
        "foreign_population",
        "YabanciNufusBuyuklugu",
        "770.580",
        "770.581",
        {"female_provinces_total"},
    ),
]


@pytest.mark.parametrize(("fn", "dataset", "old", "new", "checks"), PROVINCE_TOTALS)
def test_province_total_check(
    fn: str, dataset: str, old: str, new: str, checks: set[str], fake_nip: Any
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        getattr(tuik, fn)()  # caches the real country tables
        getattr(tuik, fn)("all")  # real data: silent
    tuik.clear_cache()
    _doctor(fake_nip, dataset, old, new)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the doctored country row also trips its own checks
        getattr(tuik, fn)()
    with pytest.warns(TuikDataWarning) as rec:
        getattr(tuik, fn)("all")
    assert _fired(rec) == checks
    assert all("2025 Türkiye" in str(w.message) for w in rec)


@pytest.mark.parametrize("fn", ["households", "foreign_population"])
def test_province_total_skipped_without_cached_country(fn: str, fake_nip: Any) -> None:
    dataset = "HanehalkiSayisi" if fn == "households" else "YabanciNufusBuyuklugu"
    old = "26.977.795" if fn == "households" else "1.519.515"
    _doctor(fake_nip, dataset, old, old[:-1] + "6")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = getattr(tuik, fn)("all")
    assert isinstance(df, pd.DataFrame)


def test_age_dependency_1935_is_known_exception(fake_nip: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = tuik.age_dependency(year=1935)
    assert df.total.tolist() == [16157450]


@pytest.mark.parametrize(
    ("status", "sex"), [("married", "male"), ("total", "total"), ("widowed", "female")]
)
def test_marital_province_total_check(status: str, sex: str, fake_nip: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        country = tuik.marital_status(year=2025)  # caches the real country table
        tuik.marital_status("all")  # recorded fixtures: silent
    value = int(country[(country.status == status) & (country.sex == sex)]["count"].iloc[0])
    old, new = f"{value:,}".replace(",", "."), f"{value + 1:,}".replace(",", ".")
    tuik.clear_cache()
    _doctor(fake_nip, "MedeniDurum", old, new)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tuik.marital_status()
    with pytest.warns(TuikDataWarning, match=rf"\({status}_{sex}_provinces_total\)"):
        tuik.marital_status("all")
