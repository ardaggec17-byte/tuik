import dataclasses
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik import _nip
from tuik.errors import ProvinceNotFoundError, TuikResponseError

FIRST = ["year", "level", "province_code", "province"]
DTYPE = {"int": "Int64", "float": "Float64", "str": "string"}

# Appendix A of the v0.2 spec: dataset name -> cookie page.
PAGES = {
    "CanliDogum": "Dogum",
    "KabaDogumHizi": "Dogum",
    "ToplamDoHizi": "Dogum",
    "Olum": "Olum",
    "KabaOlumHizi": "Olum",
    "BebekOlumu": "Olum",
    "BebekOlumHizi": "Olum",
    "BesYasAltiOlum": "Olum",
    "BesYasAltiOlumHizi": "Olum",
    "Evlenme": "Evlenme",
    "KabaEvlenmeHizi": "Evlenme",
    "OrtaIlkEvlenYasi": "Evlenme",
    "Bosanma": "Bosanma",
    "KabaBosanmaHizi": "Bosanma",
    "UlkeIciGoc": "UlkeIciGoc",
    "NufusArtisHizi": "NufusArtisHizi",
    "NufusYogunlugu": "NufusYogunlugu",
    "OrtancaYas": "OrtancaYas",
    "YasBagimlilikOrani": "YasBagimlilikOrani",
    "HanehalkiSayisi": "HanehalkiSayisi",
    "OrtalamaHanehalkiBuyuklugu": "OrtalamaHanehalkiBuyuklugu",
    "HanehalkiTipi": "HanehalkiTipi",
    "MedeniDurum": "MedeniDurum",
    "YabanciNufusBuyuklugu": "YabanciNufusBuyuklugu",
    "UluslarArasiIl": "UluslararasiGoc",
    "IllerArasiGocNeden": "GocEtmeNedenleri",
    "CinsiyeteGoreNufus": "CinsiyeteGoreNufus",
}


def _value_columns(df: pd.DataFrame) -> list[str]:
    return list(df.columns[4:])


def test_registry_matches_appendix_a() -> None:
    assert {n: d.page for n, d in _nip.DATASETS.items()} == PAGES
    for name, ds in _nip.DATASETS.items():
        assert ds.name == name
        for level in ("country", "province"):
            assert ds.header[level][:2] == ("Yıl", "Düzey")
            assert set(ds.header[level][2:]) <= set(ds.kinds)
        assert ds.blank_ok <= set(ds.kinds)


def test_load_country_and_province(fake_nip: Any) -> None:
    df, retrieved = _nip.load("CanliDogum", "country")
    assert list(df.columns) == [*FIRST, "Canlı Dogum Sayısı"]
    assert str(df["year"].dtype) == "int64"
    assert str(df["province_code"].dtype) == "Int64"
    assert str(df["Canlı Dogum Sayısı"].dtype) == "Int64"
    assert set(df.level) == {"country"} and set(df.province) == {"Türkiye"}
    assert df.province_code.isna().all()
    assert df.loc[df.year == 2025, "Canlı Dogum Sayısı"].tolist() == [895374]
    assert retrieved.tzinfo is not None
    assert fake_nip.calls == [("Dogum", "", "CanliDogum")]

    prov, _ = _nip.load("CanliDogum", "province")
    assert set(prov.level) == {"province"}
    assert prov.province_code.notna().all() and prov.province_code.between(1, 81).all()
    assert (prov.year == 2025).sum() == 81
    adana = prov[(prov.year == 2025) & (prov.province_code == 1)]
    assert adana.province.tolist() == ["Adana"]
    assert adana["Canlı Dogum Sayısı"].tolist() == [24587]
    assert fake_nip.calls[-1] == ("Dogum", "Hepsi", "CanliDogum")


def test_load_float_columns(fake_nip: Any) -> None:
    col = "Kaba Doğum Hızı (Binde)"
    df, _ = _nip.load("KabaDogumHizi", "country")
    assert str(df[col].dtype) == "Float64"
    assert df.loc[df.year == 2025, col].tolist() == [10.4]  # fixture: "10,4"
    prov, _ = _nip.load("KabaDogumHizi", "province")
    assert prov.loc[(prov.year == 2025) & (prov.province == "Adana"), col].tolist() == [10.7]


def test_load_negative(fake_nip: Any) -> None:
    df, _ = _nip.load("UlkeIciGoc", "province")
    assert _value_columns(df) == ["Aldığı Göç", "Verdiği Göç", "Net Göç", "Net Göç Hızı"]
    adana = df[(df.year == 2025) & (df.province == "Adana")]
    assert adana["Net Göç"].tolist() == [-6279]  # fixture: "-6.279"
    assert adana["Net Göç Hızı"].tolist() == [-2.7]  # fixture: "-2,7"
    assert str(df["Net Göç"].dtype) == "Int64" and str(df["Net Göç Hızı"].dtype) == "Float64"
    assert (df["Net Göç"] < 0).any()
    country, _ = _nip.load("UlkeIciGoc", "country")
    assert _value_columns(country) == ["Toplam İç Göç"]
    assert country.loc[country.year == 2025, "Toplam İç Göç"].tolist() == [2475019]


def test_mixed_case_duzey(fake_nip: Any) -> None:
    births, _ = _nip.load("CanliDogum", "province")  # fixture spells "Adana"
    households, _ = _nip.load("HanehalkiSayisi", "province")  # fixture spells "ADANA"
    for df in (births, households):
        assert df.loc[df.province_code == 1, "province"].unique().tolist() == ["Adana"]
    country, _ = _nip.load("HanehalkiSayisi", "country")  # fixture spells "TÜRKİYE"
    assert set(country.province) == {"Türkiye"}


def test_ungrouped_density_values(fake_nip: Any) -> None:
    col = "Nüfus Yoğunluğu(Kişi/km2)"
    df, _ = _nip.load("NufusYogunlugu", "province")
    # İstanbul's density is printed without a thousands separator ("2943").
    assert df.loc[(df.year == 2025) & (df.province_code == 34), col].tolist() == [2943.0]
    assert str(df[col].dtype) == "Float64"


def test_ungrouped_number_rejected_elsewhere(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>895.374</td>", "<td>895374</td>")
    with pytest.raises(TuikResponseError, match="invalid number"):
        _nip.load("CanliDogum", "country")


def test_negative_rejected_in_unsigned_column(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>895.374</td>", "<td>-895.374</td>")
    with pytest.raises(TuikResponseError, match="negative"):
        _nip.load("CanliDogum", "country")


def test_decimal_rejected_in_count_column(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>895.374</td>", "<td>895,4</td>")
    with pytest.raises(TuikResponseError, match="invalid number"):
        _nip.load("CanliDogum", "country")


def test_string_key_column(fake_nip: Any) -> None:
    df, _ = _nip.load("IllerArasiGocNeden", "country")
    assert str(df["Göç Durumu"].dtype) == "string"
    assert set(df["Göç Durumu"]) == {"ALDIĞI GÖÇ", "VERDİĞİ GÖÇ"}
    assert (df.year == 2025).sum() == 2


@pytest.mark.parametrize("level", ["country", "province"])
@pytest.mark.parametrize("name", sorted(PAGES))
def test_all_fixture_names_resolve(fake_nip: Any, name: str, level: str) -> None:
    ds = _nip.DATASETS[name]
    df, _ = _nip.load(name, level)  # type: ignore[arg-type]
    assert not df.empty
    assert list(df.columns) == [*FIRST, *ds.header[level][2:]]  # type: ignore[index]
    assert str(df["year"].dtype) == "int64" and str(df["province_code"].dtype) == "Int64"
    assert set(df.level) == {level}
    for col in _value_columns(df):
        assert str(df[col].dtype) == DTYPE[ds.kinds[col]], col
        if col not in ds.blank_ok:
            assert df[col].notna().all(), col
    if level == "country":
        assert set(df.province) == {"Türkiye"} and df.province_code.isna().all()
    else:
        assert "Türkiye" not in set(df.province)


def test_wrong_header_raises(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    # TÜİK's own spelling is "Canlı Dogum Sayısı"; a corrected header must not pass silently.
    fake_nip.tables[key] = fake_nip.tables[key].replace("Canlı Dogum Sayısı", "Canlı Doğum Sayısı")
    with pytest.raises(TuikResponseError, match="header"):
        _nip.load("CanliDogum", "country")


def test_level_specific_header(fake_nip: Any) -> None:
    # UlkeIciGoc has a different header per level; the province header on the
    # country request is an error.
    fake_nip.tables[("UlkeIciGoc", "")] = fake_nip.tables[("UlkeIciGoc", "Hepsi")]
    with pytest.raises(TuikResponseError, match="header"):
        _nip.load("UlkeIciGoc", "country")


def test_duplicate_rows_raise(fake_nip: Any) -> None:
    key = ("CanliDogum", "Hepsi")
    html = fake_nip.tables[key]
    start = html.index("<tr>", html.index("<tbody>"))
    end = html.index("</tr>", start) + len("</tr>")
    fake_nip.tables[key] = html[:end] + html[start:end] + html[end:]
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        _nip.load("CanliDogum", "province")


def test_duplicate_includes_string_key_columns(fake_nip: Any) -> None:
    key = ("IllerArasiGocNeden", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace(
        "VERD&#x130;&#x11E;&#x130; G&#xD6;&#xC7;", "ALDI&#x11E;I G&#xD6;&#xC7;"
    )
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        _nip.load("IllerArasiGocNeden", "country")


def test_blank_cell_raises(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>895.374</td>", "<td> </td>")
    with pytest.raises(TuikResponseError, match="[Bb]lank"):
        _nip.load("CanliDogum", "country")


def test_blank_cell_allowlisted_becomes_na(fake_nip: Any) -> None:
    html = fake_nip.tables[("CanliDogum", "")].replace("<td>895.374</td>", "<td></td>")
    ds = dataclasses.replace(
        _nip.DATASETS["CanliDogum"], blank_ok=frozenset({"Canlı Dogum Sayısı"})
    )
    df = _nip._parse(ds, "country", html)
    assert df.loc[df.year == 2025, "Canlı Dogum Sayısı"].isna().all()
    assert str(df["Canlı Dogum Sayısı"].dtype) == "Int64"


def test_country_duzey_must_be_turkiye(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("T&#xFC;rkiye", "Adana", 1)
    with pytest.raises(TuikResponseError, match="Düzey"):
        _nip.load("CanliDogum", "country")


def test_unknown_province_name_raises(fake_nip: Any) -> None:
    key = ("CanliDogum", "Hepsi")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>Adana</td>", "<td>Atlantis</td>", 1)
    with pytest.raises(TuikResponseError, match="province name"):
        _nip.load("CanliDogum", "province")


def test_bad_year_raises(fake_nip: Any) -> None:
    key = ("CanliDogum", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace("<td>2025</td>", "<td>20x5</td>", 1)
    with pytest.raises(TuikResponseError, match="year"):
        _nip.load("CanliDogum", "country")


def test_cache_keys() -> None:
    assert _nip.cache_key("CanliDogum", "country") == "nip-canlidogum-turkiye"
    assert _nip.cache_key("CanliDogum", "province") == "nip-canlidogum-hepsi"
    assert _nip.cache_key("UluslarArasiIl", "province") == "nip-uluslararasiil-hepsi"
    assert _nip.cache_key("CinsiyeteGoreNufus", "country") == "population-turkiye"
    assert _nip.cache_key("CinsiyeteGoreNufus", "province") == "population-hepsi"


def test_load_uses_cache(fake_nip: Any) -> None:
    _nip.load("CanliDogum", "country")
    _nip.load("CanliDogum", "country")
    assert len(fake_nip.calls) == 1
    assert (fake_nip_cache := _nip.cached("CanliDogum", "country")) is not None
    assert fake_nip_cache.equals(_nip.load("CanliDogum", "country")[0])
    assert _nip.cached("CanliDogum", "province") is None
    assert len(fake_nip.calls) == 1


def test_population_shares_cache(fake_nip: Any) -> None:
    df, _ = _nip.load("CinsiyeteGoreNufus", "province")
    assert _value_columns(df) == ["Toplam Nüfus", "Erkek Nüfus", "Kadın Nüfus"]
    tuik.population(province="all")
    assert fake_nip.calls == [("CinsiyeteGoreNufus", "Hepsi", "CinsiyeteGoreNufus")]
    assert df[df.province == "Bayazıt"].province_code.isna().all()


def test_lookup_insensitive_and_suggests() -> None:
    ds = _nip.DATASETS["CanliDogum"]
    assert _nip.lookup("canlidogum") is ds
    assert _nip.lookup(" CanliDogum ") is ds
    assert _nip.lookup("CANLI DOGUM") is ds
    with pytest.raises(ValueError, match="CanliDogum"):
        _nip.lookup("CanliDogm")
    with pytest.raises(ValueError, match="Unknown dataset"):
        _nip.lookup("zzzzzz")


def test_load_accepts_insensitive_name(fake_nip: Any) -> None:
    df, _ = _nip.load(" canlidogum", "country")
    assert not df.empty


def test_select() -> None:
    assert _nip.select(None) == ("country", None)
    assert _nip.select("all") == ("province", None)
    assert _nip.select(" ALL ") == ("province", None)
    assert _nip.select("adana") == ("province", [1])
    assert _nip.select([6, "İzmir"]) == ("province", [6, 35])
    with pytest.raises(ProvinceNotFoundError):
        _nip.select("Atlantis")


def _frame(years: list[int], col: str, codes: list[int | None] | None = None) -> pd.DataFrame:
    codes = codes if codes is not None else [1] * len(years)
    df = pd.DataFrame(
        {
            "year": pd.array(years, dtype="int64"),
            "level": "province",
            "province_code": pd.array(codes, dtype="Int64"),
            "province": "Adana",
            col: pd.array(range(len(years)), dtype="Int64"),
        }
    )
    return df


def test_merge_outer_keeps_rows() -> None:
    a = _frame([2008, 2009], "a")
    b = _frame([2009, 2010], "b")
    out = _nip.merge([a, b]).sort_values("year").reset_index(drop=True)
    assert out.year.tolist() == [2008, 2009, 2010]
    assert list(out.columns) == [*FIRST, "a", "b"]
    assert out["a"].isna().tolist() == [False, False, True]
    assert out["b"].isna().tolist() == [True, False, False]
    assert str(out["a"].dtype) == "Int64" and str(out["year"].dtype) == "int64"
    assert out.province_code.tolist() == [1, 1, 1]
    assert not out.duplicated(["year", "level", "province"]).any()

    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        _nip.merge([_frame([2008, 2008], "a"), b])


def test_merge_province_code_first_non_null() -> None:
    a = _frame([2008], "a", codes=[None])
    b = _frame([2008], "b", codes=[1])
    out = _nip.merge([a, b])
    assert out.province_code.tolist() == [1]


def test_merge_single_frame_unchanged() -> None:
    a = _frame([2008, 2009], "a")
    pd.testing.assert_frame_equal(_nip.merge([a]), a)


def test_finalize() -> None:
    df = pd.DataFrame(
        {
            "year": pd.array([2009, 2008, 2008, 2008], dtype="int64"),
            "level": "province",
            "province_code": pd.array([1, None, 6, 1], dtype="Int64"),
            "province": ["Adana", "Bayazıt", "Ankara", "Adana"],
            "x": pd.array([1, 2, 3, 4], dtype="Int64"),
        },
        index=[7, 8, 9, 10],
    )
    early = datetime(2026, 1, 1, tzinfo=timezone.utc)
    late = datetime(2026, 2, 1, tzinfo=timezone.utc)
    url = "https://nip.tuik.gov.tr/?value=Dogum"
    out = _nip.finalize(df, None, None, url, ["A", "B"], [late, early])
    assert out.province.tolist() == ["Adana", "Ankara", "Bayazıt", "Adana"]
    assert out.index.tolist() == [0, 1, 2, 3]
    assert out.attrs["source_url"] == url
    assert out.attrs["datasets"] == ["A", "B"]
    assert out.attrs["retrieved_at"] == early.isoformat()

    sel = _nip.finalize(df, [6], 2008, url, ["A"], [late])
    assert sel.province.tolist() == ["Ankara"]
    with pytest.raises(ValueError, match="Available years"):
        _nip.finalize(df, None, 1999, url, ["A"], [late])
