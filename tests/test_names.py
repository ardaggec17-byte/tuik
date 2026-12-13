import json
import warnings
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik import _cache, names
from tuik._text import title_tr
from tuik.errors import TuikDataWarning, TuikResponseError

pytestmark = pytest.mark.filterwarnings("ignore:tuik.dataset:FutureWarning")

_DIR = Path(__file__).parent / "fixtures" / "names"
_URLS = {
    "/Home/IlYilBebekIsimForTable": "baby",
    "/Home/IlYilToplamIsimForTable": "common",
    "/Home/IlYilToplamSoyIsimForTable": "surname",
}
_PAGES = {
    "YeniDoganIsimleri": "baby",
    "EnCokKullanilanIsimler": "common",
    "EnCokKullanilanSoyIsimler": "surname",
}


def _rows(name: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = json.loads((_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return out


class FakeNames:
    """Fake ``NipClient`` for the names services, serving 2024 fixtures."""

    def __init__(self) -> None:
        self.tables: list[tuple[str, str, str, str]] = []
        self.years_calls: list[tuple[str, int]] = []
        self.override: dict[tuple[str, str, str], list[dict[str, Any]]] = {}

    def fetch_years(self, page: str, sex: int) -> list[int]:
        self.years_calls.append((page, sex))
        years: list[int] = json.loads(
            (_DIR / f"{_PAGES[page]}_years.json").read_text(encoding="utf-8")
        )["data"]
        return sorted(years)

    def fetch_json_table(
        self,
        url: str,
        page: str,
        form: dict[str, str],
        progress: bool = True,
        desc: str = "",
    ) -> list[dict[str, Any]]:
        kind = _URLS[url.removeprefix("https://nip.tuik.gov.tr")]
        assert _PAGES[page] == kind
        sex = form.get("cinsiyet", "0")
        self.tables.append((kind, form["ilAdi"], sex, form["yil"]))
        if form["yil"] != "2024":
            raise AssertionError("only 2024 is recorded")
        lvl = "hepsi" if form["ilAdi"] == "Hepsi" else "turkiye"
        key = (kind, lvl, sex)
        if key in self.override:
            return [dict(r) for r in self.override[key]]
        return _rows(f"{kind}_{lvl}_{sex}")


@pytest.fixture
def fake_names(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeNames:
    client = FakeNames()
    monkeypatch.setattr("tuik._fetch._client", lambda: client)
    return client


BABY_COLS = [
    "year",
    "level",
    "province_code",
    "province",
    "sex",
    "rank",
    "name",
    "count",
    "name_upper",
]


def test_baby_names_schema_and_values(fake_names: FakeNames) -> None:
    df = tuik.baby_names(year=2024)
    assert list(df.columns) == BABY_COLS
    assert df.dtypes["year"] == "int64"
    for c in ("province_code", "rank", "count"):
        assert df.dtypes[c] == "Int64"
    assert len(df) == 60
    assert set(df["level"]) == {"country"} and set(df["province"]) == {"Türkiye"}
    assert df["province_code"].isna().all()
    first = df.iloc[0]
    assert (first["sex"], first["rank"], first["name"], first["count"]) == (
        "male",
        1,
        "Alparslan",
        8070,
    )
    assert first["name_upper"] == "ALPARSLAN"
    female = df[df["sex"] == "female"].iloc[0]
    assert (female["name"], female["count"]) == ("Defne", 7447)
    # male rows first, then female; ranks ascending within sex
    assert df["sex"].tolist() == ["male"] * 30 + ["female"] * 30
    assert "Göktuğ" in df["name"].tolist()
    assert df.attrs["source_url"] == "https://nip.tuik.gov.tr/?value=YeniDoganIsimleri"
    assert df.attrs["datasets"] == ["YeniDoganIsimleri"]
    assert "retrieved_at" in df.attrs and "tuik_version" in df.attrs


def test_common_names_values(fake_names: FakeNames) -> None:
    df = tuik.common_names(sex="female", year=2024)
    assert list(df.columns) == BABY_COLS
    top = df.iloc[0]
    assert (top["name"], top["count"], top["sex"]) == ("Fatma", 1164268, "female")
    male = tuik.common_names(sex="male", year=2024).iloc[0]
    assert (male["name"], male["count"]) == ("Mehmet", 1285141)


def test_surnames_values(fake_names: FakeNames) -> None:
    df = tuik.common_surnames(year=2024)
    assert list(df.columns) == [
        "year",
        "level",
        "province_code",
        "province",
        "rank",
        "surname",
        "count",
        "surname_upper",
    ]
    assert len(df) == 30
    assert df.iloc[0]["surname"] == "Yılmaz" and df.iloc[0]["count"] == 1174516
    assert "Demir" in df["surname"].tolist()
    assert fake_names.tables == [("surname", "", "0", "2024")]
    assert fake_names.years_calls == [("EnCokKullanilanSoyIsimler", 0)]


def test_province_all_sorted_and_ties(fake_names: FakeNames) -> None:
    df = tuik.baby_names(sex="male", province="all", year=2024)
    assert set(df["level"]) == {"province"}
    counts = df.groupby("province").size().to_dict()
    assert counts["Ardahan"] == 23  # fewer than 30
    assert counts["Eskişehir"] == 226  # many ties at the lowest rank
    assert counts["Ankara"] == 31
    codes = df["province_code"].drop_duplicates().tolist()
    assert codes == sorted(codes) == [2, 6, 15, 26, 34, 69, 75]
    ard = df[df["province"] == "Ardahan"]
    assert ard["rank"].tolist() == sorted(ard["rank"].tolist())
    assert ard.iloc[0]["name"] == "Alparslan"
    assert (ard["rank"] == 3).sum() == 7  # tie kept


def test_province_filter(fake_names: FakeNames) -> None:
    df = tuik.common_names(sex="male", province=["ankara", 34], year=2024)
    assert set(df["province"]) == {"Ankara", "İstanbul"}
    assert df["province_code"].drop_duplicates().tolist() == [6, 34]
    assert len(df) == 60
    assert fake_names.tables == [("common", "Hepsi", "1", "2024")]


def test_sex_parsing(fake_names: FakeNames) -> None:
    for value in ("male", "MALE", "Erkek", " erkek "):
        assert set(tuik.baby_names(sex=value, year=2024)["sex"]) == {"male"}
    for value in ("female", "Kadın", "KADIN", "kadin"):
        assert set(tuik.baby_names(sex=value, year=2024)["sex"]) == {"female"}


@pytest.mark.parametrize("bad", ["x", "", "both", 1, b"male"])
def test_invalid_sex(fake_names: FakeNames, bad: Any) -> None:
    with pytest.raises(ValueError, match="sex must be"):
        tuik.baby_names(sex=bad, year=2024)
    assert fake_names.tables == [] and fake_names.years_calls == []


def test_year_none_uses_cached_years(fake_names: FakeNames) -> None:
    with pytest.raises(AssertionError, match="only 2024"):
        tuik.baby_names(year=None)
    # years were looked up, then the first unit (2018) was requested
    assert fake_names.years_calls == [("YeniDoganIsimleri", 1)]
    assert fake_names.tables[0][3] == "2018"
    assert _cache.read("names-years-baby-1") is not None


def test_unavailable_year_raises_without_unit_download(fake_names: FakeNames) -> None:
    with pytest.raises(ValueError, match="Available years: \\[2018, 2019"):
        tuik.baby_names(year=1999)
    assert fake_names.tables == []
    assert fake_names.years_calls == [("YeniDoganIsimleri", 1)]
    with pytest.raises(ValueError, match="Available years"):
        tuik.common_surnames(year=[1999, 2000])
    assert fake_names.tables == []


def test_bad_year_type(fake_names: FakeNames, tmp_cache: Path) -> None:
    with pytest.raises(TypeError):
        tuik.baby_names(year="2024")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        tuik.common_surnames(year=2024.0)  # type: ignore[arg-type]
    assert fake_names.years_calls == [] and fake_names.tables == []
    assert list(tmp_cache.glob("*.json")) == []


def test_unavailable_year_hints_refresh(fake_names: FakeNames) -> None:
    with pytest.raises(ValueError, match="No data for year.*refresh=True"):
        tuik.baby_names(year=2099)


def test_tied_names_sorted_in_turkish_alphabet(fake_names: FakeNames) -> None:
    rows = _rows("baby_turkiye_1")
    cinar = next(r for r in rows if r["Isim"] == "ÇINAR")
    mert = next(r for r in rows if r["Isim"] == "MERT")
    mert.update(Isim="ZEYNEP", Sira=cinar["Sira"], Sayi=cinar["Sayi"])
    rows.remove(mert)
    rows.insert(rows.index(cinar), mert)  # Zeynep before Çınar in the payload
    fake_names.override[("baby", "turkiye", "1")] = rows
    df = tuik.baby_names(sex="male", year=2024)
    tied = df[df["rank"] == cinar["Sira"]]["name"].tolist()
    assert tied == ["Çınar", "Zeynep"]


def test_cache_keys_one_per_unit(fake_names: FakeNames, tmp_cache: Path) -> None:
    tuik.baby_names(year=2024)
    tuik.common_surnames(province="all", year=2024)
    keys = {p.stem for p in tmp_cache.glob("*.json")}
    assert keys == {
        "names-years-baby-1",
        "names-baby-turkiye-1-2024",
        "names-baby-turkiye-2-2024",
        "names-years-surname-0",
        "names-surname-hepsi-0-2024",
    }
    n = len(fake_names.tables)
    tuik.baby_names(sex="male", year=2024)  # served from cache
    assert len(fake_names.tables) == n
    assert fake_names.years_calls.count(("YeniDoganIsimleri", 1)) == 1


def test_refresh_redownloads(fake_names: FakeNames) -> None:
    tuik.baby_names(sex="male", year=2024)
    tuik.baby_names(sex="male", year=2024, refresh=True)
    assert len(fake_names.tables) == 2
    assert len(fake_names.years_calls) == 2


def test_sex_none_downloads_only_needed_units(fake_names: FakeNames) -> None:
    tuik.common_names(sex="female", year=2024)
    assert fake_names.tables == [("common", "", "2", "2024")]


def test_datasets_and_dataset_point_to_functions() -> None:
    df = tuik.datasets().set_index("name")
    assert df.loc["YeniDoganIsimleri", "function"] == "baby_names"
    assert df.loc["EnCokKullanilanIsimler", "function"] == "common_names"
    assert df.loc["EnCokKullanilanSoyIsimler", "function"] == "common_surnames"
    assert not df.loc["YeniDoganIsimleri", "supported"]
    with pytest.raises(ValueError, match=r"available through tuik\.baby_names\(\)"):
        tuik.dataset("YeniDoganIsimleri")


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("ALPARSLAN", "Alparslan"),
        ("İLAYDA", "İlayda"),
        ("IŞIL", "Işıl"),
        ("AYŞE NUR", "Ayşe Nur"),
        ("ÇİĞDEM", "Çiğdem"),
    ],
)
def test_title_case(raw: str, shown: str) -> None:
    assert title_tr(raw) == shown
    assert names._display(raw) == shown


def test_title_case_in_output(fake_names: FakeNames) -> None:
    rows = _rows("baby_turkiye_1")
    rows[0]["Isim"] = "İLAYDA"
    rows[1]["Isim"] = "AYŞE NUR"
    rows[2]["Isim"] = "IŞIL"
    fake_names.override[("baby", "turkiye", "1")] = rows
    df = tuik.baby_names(sex="male", year=2024)
    assert df["name"].tolist()[:3] == ["İlayda", "Ayşe Nur", "Işıl"]
    assert df["name_upper"].tolist()[:3] == ["İLAYDA", "AYŞE NUR", "IŞIL"]


# --- validation -------------------------------------------------------------


def _bad(fake_names: FakeNames, mutate: Any, sex: str = "male") -> None:
    rows = _rows("baby_turkiye_1")
    mutate(rows)
    fake_names.override[("baby", "turkiye", "1")] = rows
    with pytest.raises(TuikResponseError):
        tuik.baby_names(sex=sex, year=2024)


def test_missing_key(fake_names: FakeNames, tmp_cache: Path) -> None:
    _bad(fake_names, lambda r: r[0].pop("Sayi"))
    assert not (tmp_cache / "names-baby-turkiye-1-2024.json").exists()


def test_non_int_field(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[0].update(Sayi="8070"))
    _bad(fake_names, lambda r: r[0].update(Sira=True))


def test_rank_out_of_range(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[-1].update(Sira=31))
    _bad(fake_names, lambda r: r[-1].update(Sira=0))


def test_duplicate_name(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[1].update(Isim=r[0]["Isim"]))


def test_missing_rank_one(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r.pop(0))


def test_wrong_sex_or_year(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[3].update(Cinsiyet=2))
    _bad(fake_names, lambda r: r[3].update(DogumYil=2023))


def test_empty_and_non_list(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r.clear())


def test_country_place_mismatch(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[0].update(IlKodu=34))
    _bad(fake_names, lambda r: r[0].update(IlAdi="ANKARA"))


def test_province_name_code_mismatch(fake_names: FakeNames) -> None:
    rows = _rows("common_hepsi_1")
    for r in rows:
        if r["IlKodu"] == 6:
            r["IlKodu"] = 7
    fake_names.override[("common", "hepsi", "1")] = rows
    with pytest.raises(TuikResponseError, match="does not match"):
        tuik.common_names(sex="male", province="all", year=2024)


def test_unknown_province_name(fake_names: FakeNames) -> None:
    rows = _rows("common_hepsi_1")
    rows[0]["IlAdi"] = "ATLANTIS"
    fake_names.override[("common", "hepsi", "1")] = rows
    with pytest.raises(TuikResponseError, match="Unrecognised province"):
        tuik.common_names(sex="male", province="all", year=2024)


def test_count_order_warns_not_alters(fake_names: FakeNames) -> None:
    rows = _rows("baby_turkiye_1")
    rows[5]["Sayi"] = rows[0]["Sayi"] + 1  # rank 6 more common than rank 1
    fake_names.override[("baby", "turkiye", "1")] = rows
    with pytest.warns(TuikDataWarning, match="names_count_by_rank.*2024 Türkiye male"):
        df = tuik.baby_names(sex="male", year=2024)
    assert df.iloc[5]["count"] == rows[5]["Sayi"]


def test_clean_data_does_not_warn(fake_names: FakeNames) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.baby_names(province="all", year=2024)
        tuik.common_names(province="all", year=2024)
        tuik.common_surnames(province="all", year=2024)


def test_bad_years_payload(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Bad(FakeNames):
        def fetch_years(self, page: str, sex: int) -> list[int]:
            return []

    monkeypatch.setattr("tuik._fetch._client", lambda: Bad())
    with pytest.raises(TuikResponseError):
        tuik.baby_names(year=2024)
    assert not (tmp_cache / "names-years-baby-1.json").exists()


def test_result_is_dataframe(fake_names: FakeNames) -> None:
    assert isinstance(tuik.baby_names(year=2024), pd.DataFrame)


def test_province_code_checked_on_every_row(fake_names: FakeNames) -> None:
    rows = _rows("common_hepsi_1")
    last = [r for r in rows if r["IlKodu"] == 6 and r["Sira"] > 1][-1]
    last["IlKodu"] = 7
    fake_names.override[("common", "hepsi", "1")] = rows
    with pytest.raises(TuikResponseError, match="code 7 does not match name 'ANKARA'"):
        tuik.common_names(sex="male", province="all", year=2024)


def test_country_code_checked_on_every_row(fake_names: FakeNames) -> None:
    _bad(fake_names, lambda r: r[7].update(IlKodu=6))


def test_partial_year_downloads_only_available(fake_names: FakeNames) -> None:
    df = tuik.baby_names(sex="male", year=[2024, 1999])
    assert set(df["year"]) == {2024}
    assert fake_names.tables == [("baby", "", "1", "2024")]
