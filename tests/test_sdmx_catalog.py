import pytest

from tuik._sdmx_catalog import flow, sdmx_catalog

NO_DATA = {
    "DF_UGOC_T1",
    "DF_UGOC_T2",
    "DF_UGOC_T3",
    "DF_UGOC_T4",
    "DF_UGOC_T5",
    "DF_UGOC_T6",
    "DF_UGOC_T8",
    "DF_ISGUCU_MALIYET_T1",
    "DF_ISGUCU_MALIYET_T1_V2",
    "DF_KBS",
}


def test_catalog_shape():
    cat = sdmx_catalog()
    assert len(cat) == 539 and cat["id"].is_unique
    assert set(cat["version"]) <= {"1.0", "1.1", "1.2"}
    assert list(cat.columns) == [
        "id",
        "version",
        "dsd",
        "dsd_version",
        "title_tr",
        "title_en",
        "topic_tr",
        "frequency",
        "no_data",
        "large",
    ]
    assert cat["dsd"].nunique() == 65
    assert cat["topic_tr"].nunique() == 64
    assert cat["no_data"].dtype == bool and cat["large"].dtype == bool


def test_known_rows():
    assert flow("DF_TARMSAL_ALET")["version"] == "1.1"
    cat = sdmx_catalog()
    assert set(cat[cat["no_data"]]["id"]) == NO_DATA
    assert set(cat["frequency"]) <= {"annual", "quarterly", "monthly", "mixed", ""}
    assert not cat["topic_tr"].str.contains("Veri Yap", case=False).any()
    assert not cat["topic_tr"].str.match(r"^\d").any()


def test_flow_is_case_insensitive():
    assert flow("df_tarmsal_alet")["id"] == "DF_TARMSAL_ALET"


def test_unknown_flow_suggests():
    with pytest.raises(ValueError, match="Did you mean: DF_TUFE"):
        flow("DF_TUFE_SDMX_TT0")


def test_unknown_flow_without_match():
    with pytest.raises(ValueError, match="Unknown SDMX table 'DF_ZZZZZZZZZZZZ'"):
        flow("DF_ZZZZZZZZZZZZ")


def test_catalog_is_a_copy():
    cat = sdmx_catalog()
    cat.loc[0, "id"] = "CHANGED"
    assert sdmx_catalog().loc[0, "id"] != "CHANGED"
