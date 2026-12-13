import pandas as pd
import pytest

pytestmark = pytest.mark.filterwarnings("ignore:tuik.dataset:FutureWarning")

import tuik
from tuik import _nip
from tuik._http import BASE

NEW_FUNCTIONS = {
    "births",
    "deaths",
    "marriages",
    "divorces",
    "migration_summary",
    "population_indicators",
    "age_dependency",
    "households",
    "marital_status",
    "foreign_population",
    "international_migration",
    "migration_reasons",
}
EXPECTED_FUNCTIONS = NEW_FUNCTIONS | {
    "population",
    "population_by_age",
    "migration",
    "baby_names",
    "common_names",
    "common_surnames",
}


def test_fifty_rows_twenty_seven_supported() -> None:
    df = tuik.datasets()
    assert list(df.columns) == ["name", "title_tr", "topic", "function", "supported", "page"]
    assert len(df) == 50
    assert df["name"].is_unique
    assert df["supported"].dtype == bool
    assert int(df["supported"].sum()) == 27


def test_supported_matches_registry() -> None:
    df = tuik.datasets()
    supported = df[df["supported"]]
    assert set(supported["name"]) == set(_nip.DATASETS)
    for name, page in zip(supported["name"], supported["page"], strict=True):
        assert _nip.DATASETS[name].page == page


def test_function_names() -> None:
    df = tuik.datasets()
    assert df["function"].dtype == "string"
    assert set(df["function"].dropna()) == EXPECTED_FUNCTIONS
    assert df.loc[df["name"] == "EgitimDurumu", "function"].isna().all()
    assert df.loc[df["name"] == "CanliDogum", "function"].item() == "births"


def test_title_tr_and_no_blank_cells() -> None:
    df = tuik.datasets()
    row = df[df["name"] == "NufusYogunlugu"].iloc[0]
    assert row["title_tr"] == "Nüfus Yoğunluğu"
    for col in ("name", "title_tr", "topic", "page"):
        assert (df[col].str.strip() != "").all()


def test_datasets_returns_copy() -> None:
    df = tuik.datasets()
    df.loc[0, "name"] = "X"
    assert tuik.datasets().loc[0, "name"] == "CanliDogum"


def test_dataset_all_equals_loader(fake_nip) -> None:  # type: ignore[no-untyped-def]
    out = tuik.dataset("CanliDogum", province="all")
    expected, _ = _nip.load("CanliDogum", "province")
    pd.testing.assert_frame_equal(
        out, expected.sort_values(["year", "province_code"]).reset_index(drop=True)
    )
    assert out.attrs["source_url"] == f"{BASE}/?value=Dogum"
    assert out.attrs["datasets"] == ["CanliDogum"]


def test_dataset_country_default(fake_nip) -> None:  # type: ignore[no-untyped-def]
    out = tuik.dataset("CanliDogum")
    assert set(out["level"]) == {"country"}
    assert fake_nip.calls == [("Dogum", "", "CanliDogum")]


def test_dataset_province_and_year(fake_nip) -> None:  # type: ignore[no-untyped-def]
    out = tuik.dataset("CanliDogum", province="Ankara", year=2017)
    assert set(out["province"]) == {"Ankara"}
    assert set(out["year"]) == {2017}


@pytest.mark.parametrize("name", ["canlidogum", " CanliDogum ", "CANLI DOGUM", "canlıdoğum"])
def test_name_case_space_insensitive(fake_nip, name) -> None:  # type: ignore[no-untyped-def]
    assert tuik.dataset(name).attrs["datasets"] == ["CanliDogum"]


def test_typo_suggests(fake_nip) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match="Did you mean.*CanliDogum"):
        tuik.dataset("CanliDogm")
    assert fake_nip.calls == []


def test_unknown_name_without_close_match() -> None:
    with pytest.raises(ValueError, match="Unknown dataset"):
        tuik.dataset("zzzzzzzz")


def test_unsupported_explains(fake_nip) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match=r"not supported by tuik\.dataset\(\)") as exc:
        tuik.dataset("EgitimDurumu")
    assert "extra filters" in str(exc.value)
    assert fake_nip.calls == []


def test_unsupported_name_typo_suggests_over_all_50() -> None:
    with pytest.raises(ValueError, match="Did you mean.*EgitimDurumu"):
        tuik.dataset("EgitimDurumuu")


def test_non_str_name() -> None:
    with pytest.raises(TypeError):
        tuik.dataset(5)  # type: ignore[arg-type]


def test_shares_cache_with_population(fake_nip) -> None:  # type: ignore[no-untyped-def]
    tuik.population()
    tuik.dataset("CinsiyeteGoreNufus")
    assert len(fake_nip.calls) == 1


@pytest.mark.parametrize(
    ("name", "function"),
    [
        ("YasGrubunaGoreNufus", "population_by_age"),
        ("IllerArasiGoc", "migration"),
        ("YeniDoganIsimleri", "baby_names"),
        ("EnCokKullanilanIsimler", "common_names"),
        ("EnCokKullanilanSoyIsimler", "common_surnames"),
    ],
)
def test_unsupported_with_function_points_to_it(fake_nip, name, function) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match="is available through") as exc:
        tuik.dataset(name)
    assert f"tuik.{function}()" in str(exc.value)
    assert "extra filters" not in str(exc.value)
    assert fake_nip.calls == []


@pytest.mark.filterwarnings("default")
def test_datasets_warns_and_points_to_search() -> None:
    with pytest.warns(FutureWarning, match=r"tuik\.datasets\(\) is deprecated.*tuik\.search\(\)"):
        tuik.datasets()


@pytest.mark.filterwarnings("default")
def test_dataset_warns_and_points_to_get(fake_nip) -> None:  # type: ignore[no-untyped-def]
    with pytest.warns(FutureWarning, match=r"tuik\.dataset\(\) is deprecated.*tuik\.get\(id\)"):
        tuik.dataset("CanliDogum")
