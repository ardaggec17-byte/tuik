import ast
import inspect
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik import registry as reg
from tuik.catalog import datasets

pytestmark = pytest.mark.filterwarnings("ignore:tuik.dataset:FutureWarning")


def _data_functions() -> dict[str, Any]:
    return {
        name: getattr(tuik, name)
        for name in tuik.__all__
        # sdmx_table is the loader behind every "DF_…" id, not a catalog dataset
        if hasattr(getattr(tuik, name), "__tuik_entry__") and name != "sdmx_table"
    }


def test_every_data_function_has_row() -> None:
    assert set(reg.registry()["id"]) >= set(_data_functions())


def test_ids_unique_and_loaders_resolve() -> None:
    table = reg.registry()
    assert table["id"].is_unique
    for row in table.itertuples():
        assert callable(reg.resolve(row.id))


def test_coverage_and_frequency_match_entry() -> None:
    table = reg.registry().set_index("id")
    for name, func in _data_functions().items():
        entry = func.__tuik_entry__
        assert table.loc[name, "coverage"] == entry["coverage"], name
        assert (table.loc[name, "frequency"] or None) == entry["frequency"], name


def test_examples_are_valid_calls() -> None:
    table = reg.registry()
    for row in table.itertuples():
        call = ast.parse(row.example, mode="eval").body
        assert isinstance(call, ast.Call)
        assert ast.unparse(call.func) == "tuik.get"
        first = call.args[0]
        assert isinstance(first, ast.Constant)
        assert first.value == row.id
        params = inspect.signature(reg.resolve(row.id)).parameters
        for kw in call.keywords:
            assert kw.arg in params, (row.id, kw.arg)


def test_levels_and_frequency_values() -> None:
    table = reg.registry()
    assert set(table["frequency"]) <= {"annual", "monthly", ""}
    for levels in table["levels"]:
        assert set(levels.split(";")) <= {"country", "province"}


def test_old_catalog_maps_to_ids() -> None:
    old = datasets()["function"].dropna()
    assert set(old) <= set(reg.registry()["id"])


def test_get_dispatches(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def loader(province: Any = None, year: Any = None, start: Any = None) -> pd.DataFrame:
        seen.update(province=province, start=start)
        return pd.DataFrame()

    monkeypatch.setattr(reg, "resolve", lambda name: loader)
    tuik.get("population", start=2020, province="all")
    assert seen == {"province": "all", "start": 2020}


def test_get_unknown_no_download(monkeypatch: pytest.MonkeyPatch) -> None:
    called = []
    monkeypatch.setattr(tuik, "population", lambda **kw: called.append(kw))
    with pytest.raises(ValueError, match="Unknown dataset 'nufus_xyz'"):
        tuik.get("nufus_xyz")
    assert called == []


def test_get_typo_suggests() -> None:
    with pytest.raises(ValueError, match="Did you mean: unemployment"):
        tuik.get("unemploymnt")


def test_get_nothing_close() -> None:
    with pytest.raises(ValueError, match=r"See tuik\.search\(\)\."):
        tuik.get("qqqqqqq")


def test_get_case_and_turkish_folding() -> None:
    assert reg.resolve("Population") is tuik.population


def test_get_bad_kwarg() -> None:
    with pytest.raises(TypeError, match="'colour'.*'population'"):
        tuik.get("population", colour="red")


def test_get_province_level_check() -> None:
    with pytest.raises(ValueError, match="'inflation' has no province level"):
        tuik.get("inflation", province="all")


def test_get_matches_shortcut(fake_population: Any) -> None:
    a = tuik.get("population", province="all", start=2020)
    b = tuik.population(province="all", start=2020)
    pd.testing.assert_frame_equal(a, b)
    assert a.attrs["source"] == b.attrs["source"]


def test_get_routes_df_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    from tuik import sdmx_tables

    seen: list[tuple[str, dict[str, Any]]] = []

    def fake(dataflow: str, **kw: Any) -> pd.DataFrame:
        seen.append((dataflow, kw))
        return pd.DataFrame()

    monkeypatch.setattr(sdmx_tables, "sdmx_table", fake)
    tuik.get("df_kumes_hayvancilik_kuluckahane", start=2020, save="x.csv")
    assert seen == [("DF_KUMES_HAYVANCILIK_KULUCKAHANE", {"start": 2020, "save": "x.csv"})]


def test_get_df_unknown_suggests() -> None:
    with pytest.raises(ValueError, match="Did you mean: DF_KUMES_HAYVANCILIK_KULUCKAHANE"):
        tuik.get("DF_KUMES_HAYVANCILIK_KULUCKAHAN")


def test_get_df_rejects_province_and_bad_kwarg() -> None:
    with pytest.raises(ValueError, match="no province level"):
        tuik.get("DF_KUMES_HAYVANCILIK_KULUCKAHANE", province="Ankara")
    with pytest.raises(TypeError, match="unexpected argument 'year'"):
        tuik.get("DF_KUMES_HAYVANCILIK_KULUCKAHANE", year=2020)
