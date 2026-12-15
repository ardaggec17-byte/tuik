import pytest

import tuik
from tuik import registry as reg


def _ids(text: str) -> list[str]:
    out = tuik.search(text, as_frame=True)
    assert out is not None
    return list(out["id"])


@pytest.mark.parametrize("text", ["işsizlik", "İŞSİZLİK", "issizlik", "ışsizlik", "  İşsizlik  "])
def test_turkish_folding(text: str) -> None:
    assert _ids(text)[0] == "unemployment"


def test_english_keyword() -> None:
    assert _ids("unemployment")[0] == "unemployment"


def test_multi_word() -> None:
    assert _ids("net göç")[0] == "migration_summary"


def test_ranking_exact_id_first() -> None:
    ids = _ids("population")
    assert ids[0] == "population"
    assert "population_by_age" in ids


def test_typo_redirect_message(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("isizlk")
    out = capsys.readouterr().out.splitlines()
    assert out[0] == 'No results for "isizlk"; showing the closest match "işsizlik":'
    assert any('tuik.get("unemployment"' in line for line in out)


def test_not_found_message(capsys: pytest.CaptureFixture[str]) -> None:
    assert tuik.search("zzqqxx") is None
    assert capsys.readouterr().out.strip() == (
        'No results for "zzqqxx". If the data you need is not in the catalog, you can ask '
        "for it at https://github.com/ardaggec17-byte/tuik/issues"
    )


def test_not_found_as_frame_empty() -> None:
    out = tuik.search("zzqqxx", as_frame=True)
    assert out is not None
    assert out.empty


def test_listing_format(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("enflasyon")
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "1 result:"
    assert lines[1] == ""
    assert lines[2] == (
        "1. Monthly inflation (CPI) / Aylık enflasyon (TÜFE) (monthly, Türkiye), 2005-01 – 2026-11"
    )
    assert lines[3] == '   tuik.get("inflation", start="2025-01", end="2026-11")'


def test_timeless_and_both_levels(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("plaka kodu")
    out = capsys.readouterr().out
    assert "/ İl listesi (plaka kodu, ad) (not a time series, provinces)\n" in out
    tuik.search("boşanma")
    assert "/ Boşanma (annual, Türkiye and provinces), 2001 – 2025" in capsys.readouterr().out


def test_empty_lists_all_topics(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search()
    out = capsys.readouterr().out
    for topic in reg.registry()["topic_tr"].unique():
        assert f"/ {topic}\n" in out
    for example in reg.registry()["example"]:
        assert example in out


def test_as_frame_returns_rows_and_prints_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    out = tuik.search("göç", as_frame=True)
    assert out is not None
    assert list(out.columns) == [
        "id",
        "title_tr",
        "frequency",
        "levels",
        "coverage",
        "example",
        "source",
    ]
    assert capsys.readouterr().out == ""


def test_default_returns_none(capsys: pytest.CaptureFixture[str]) -> None:
    assert tuik.search("göç") is None
    assert "results:" in capsys.readouterr().out


def test_every_row_findable_by_own_title() -> None:
    for row in reg.registry().itertuples():
        assert row.id in _ids(row.title_tr), row.id


def test_bad_type() -> None:
    with pytest.raises(TypeError):
        tuik.search(5)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("il nüfusu", "population"),
        ("Ankara nüfusu", "population"),
        ("kadın nüfusu", "population"),
        ("il bazında nüfus", "population"),
        ("enflasyon verileri", "inflation"),
        ("population by province", "population"),
    ],
)
def test_everyday_phrasings_find_dataset(text: str, expected: str) -> None:
    # suffixes ("nüfusu"), filler words ("il", "verileri", "by") and province names
    # must not make a query come back empty
    assert expected in _ids(text)[:3]


def test_province_name_hint(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("Ankara nüfusu")
    out = capsys.readouterr().out
    assert 'For Ankara only, add province="Ankara"' in out
    assert 'tuik.get("population", province="Ankara")' in out


def test_exact_queries_unchanged() -> None:
    assert _ids("net göç")[0] == "migration_summary"
    assert _ids("population")[0] == "population"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("fiyat artışı", "inflation"),
        ("çalışan sayısı", "unemployment"),
        ("işsiz sayısı", "unemployment"),
        ("boşanma oranı", "divorces"),
        ("mülteci", "citizenship"),
        ("Suriyeli", "citizenship"),
        ("refugees", "citizenship"),
        ("yaşlı nüfus", "age_dependency"),
    ],
)
def test_synonyms_and_rare_words_rank_first(text: str, expected: str) -> None:
    # a word that only one dataset has ("yaşlı", "işsiz") outranks a common one ("nüfus")
    assert _ids(text)[0] == expected


def test_typo_fallback_keeps_first_letter() -> None:
    # "wages" is not in the catalog; it must not be "corrected" to "ages"
    assert [i for i in _ids("wages") if not i.startswith("DF_")] == []


def test_as_frame_has_source_column() -> None:
    out = tuik.search("göç", as_frame=True)
    assert out is not None
    assert out.columns[-1] == "source"
    assert set(out["source"]) == {"catalog", "sdmx"}
    sources = list(out["source"])
    assert sources == sorted(sources)  # catalog rows first


def test_search_finds_sdmx() -> None:
    out = tuik.search("üretici fiyat", as_frame=True)
    assert out is not None
    sdmx = out[out["source"] == "sdmx"]
    assert any(i.startswith("DF_UFE") for i in sdmx["id"])
    assert sdmx["example"].iloc[0] == f'tuik.get("{sdmx["id"].iloc[0]}")'


def test_search_sdmx_line_format(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("kuluçkahane")
    out = capsys.readouterr().out
    assert (
        "1. DF_KUMES_HAYVANCILIK_KULUCKAHANE — Total Installed Capacity of Incubators / "
        "Kuluçkahane Gelişim Makinelerinin Toplam Kurulu Kapasitesi "
        "(annual, SDMX, needs TUIK_API_KEY)\n"
        '   tuik.get("DF_KUMES_HAYVANCILIK_KULUCKAHANE")'
    ) in out
    assert "SDMX table" in out


def test_search_sdmx_no_data_marked(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("DF_UGOC_T8")
    assert "DF_UGOC_T8 — " in (out := capsys.readouterr().out)
    assert "(no data published)" in out


def test_search_caps_sdmx_hits(capsys: pytest.CaptureFixture[str]) -> None:
    frame = tuik.search("fiyat", as_frame=True)
    assert frame is not None
    n = int((frame["source"] == "sdmx").sum())
    assert n > 10
    tuik.search("fiyat")
    out = capsys.readouterr().out
    assert (
        sum(
            line.startswith(("1", "2", "3", "4", "5", "6", "7", "8", "9")) and " — " in line
            for line in out.splitlines()
        )
        == 10
    )
    assert f"… and {n - 10} more; use as_frame=True" in out


def test_empty_search_lists_sdmx_topics(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search()
    out = capsys.readouterr().out
    assert "## SDMX tables (need TUIK_API_KEY)" in out
    assert "Tüketici Fiyat Endeksi (TÜFE): " in out
    frame = tuik.search(as_frame=True)
    assert frame is not None
    assert (frame["source"] == "sdmx").sum() == 587


def test_sdmx_only_results_no_not_found(capsys: pytest.CaptureFixture[str]) -> None:
    tuik.search("kümes hayvancılığı")
    out = capsys.readouterr().out
    assert "No results" not in out
    assert "DF_KUMES_HAYVANCILIK" in out
