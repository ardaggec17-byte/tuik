import warnings
from typing import Any

import numpy as np
import pytest

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError


def test_long_schema(fake_migration: Any) -> None:
    df = tuik.migration()
    assert list(df.columns) == [
        "year",
        "origin_code",
        "origin",
        "destination_code",
        "destination",
        "migrants",
    ]
    assert df.dtypes["migrants"] == "int64" and len(df) == 12
    assert df.index.tolist() == list(range(len(df)))
    keys = list(zip(df.year, df.origin_code, df.destination_code))
    assert keys == sorted(keys)
    row = df[(df.year == 2024) & (df.origin == "Ankara") & (df.destination == "İstanbul")].iloc[0]
    assert row.migrants == 2452
    assert row.origin_code == 6 and row.destination_code == 34


def test_filters(fake_migration: Any) -> None:
    assert set(tuik.migration(destination="ankara").destination) == {"Ankara"}
    assert set(tuik.migration(origin=[34, "izmir"]).origin) == {"İstanbul", "İzmir"}
    assert tuik.migration(year=2024).year.unique().tolist() == [2024]
    both = tuik.migration(origin="Ankara", destination="İzmir")
    assert len(both) == 2


def test_matrix(fake_migration: Any) -> None:
    m = tuik.migration(year=2024, format="matrix")
    assert m.shape == (3, 3) and (np.diag(m.values) == 0).all()
    assert list(m.index) == list(m.columns) == ["Ankara", "İstanbul", "İzmir"]
    assert m.index.name == "origin" and m.columns.name == "destination"
    assert all(t == "int64" for t in m.dtypes)
    assert m.loc["Ankara", "İstanbul"] == 2452
    assert m.attrs["source_url"].endswith("IllerArasiGoc")


def test_matrix_filter(fake_migration: Any) -> None:
    m = tuik.migration(year=2024, format="matrix", origin="Ankara")
    assert list(m.index) == ["Ankara"] and list(m.columns) == ["Ankara", "İstanbul", "İzmir"]


@pytest.mark.parametrize("year", [None, [2024], [2023, 2024], range(2023, 2025)])
def test_matrix_needs_single_year(fake_migration: Any, year: Any) -> None:
    with pytest.raises(ValueError, match="single year"):
        tuik.migration(year=year, format="matrix")


def test_bad_format(fake_migration: Any) -> None:
    with pytest.raises(ValueError, match="format"):
        tuik.migration(format="wide")  # type: ignore[arg-type]


def test_missing_year(fake_migration: Any) -> None:
    with pytest.raises(ValueError, match="Available years"):
        tuik.migration(year=2030)


def test_attrs(fake_migration: Any) -> None:
    assert tuik.migration().attrs["source_url"].endswith("IllerArasiGoc")


def test_cached(fake_migration: Any) -> None:
    tuik.migration()
    tuik.migration()
    assert fake_migration.calls == 1
    tuik.migration(refresh=True)
    assert fake_migration.calls == 2


def test_unknown_province_name_from_tuik(fake_migration: Any) -> None:
    fake_migration.rows[0]["AlanIlAdi"] = "ATLANTIS"
    with pytest.raises(TuikResponseError):
        tuik.migration()


def test_code_name_mismatch(fake_migration: Any) -> None:
    fake_migration.rows[0]["AlanIlKodu"] = 35
    with pytest.raises(TuikResponseError, match="does not match"):
        tuik.migration()


def test_missing_key(fake_migration: Any) -> None:
    del fake_migration.rows[3]["AldigiGoc"]
    with pytest.raises(TuikResponseError, match="AldigiGoc"):
        tuik.migration()


def test_non_integer(fake_migration: Any) -> None:
    fake_migration.rows[2]["AldigiGoc"] = "12"
    with pytest.raises(TuikResponseError):
        tuik.migration()


def test_empty(fake_migration: Any) -> None:
    fake_migration.rows.clear()
    with pytest.raises(TuikResponseError):
        tuik.migration()


def test_asymmetry_warns_data_unchanged(fake_migration: Any) -> None:
    fake_migration.rows[0]["VerdigiGoc"] += 1
    with pytest.warns(TuikDataWarning):
        df = tuik.migration()
    assert len(df) == 12


def test_no_warning_on_clean_data(fake_migration: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.migration()


def test_duplicate_rows_raise(fake_migration: Any) -> None:
    fake_migration.rows.append(dict(fake_migration.rows[0]))
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        tuik.migration()


def test_partly_duplicated_page_raises(fake_migration: Any) -> None:
    year = fake_migration.rows[0]["Yil"]
    fake_migration.rows.extend([dict(r) for r in fake_migration.rows if r["Yil"] == year])
    with pytest.raises(TuikResponseError):
        tuik.migration(year=year, format="matrix")


def test_missing_pair_raises(fake_migration: Any) -> None:
    del fake_migration.rows[0]
    with pytest.raises(TuikResponseError, match="expected 6"):
        tuik.migration()


def test_self_pair_raises(fake_migration: Any) -> None:
    r = fake_migration.rows[0]
    r["AlanIlKodu"], r["AlanIlAdi"] = r["VerenIlKodu"], r["VerenIlAdi"]
    with pytest.raises(TuikResponseError, match="same province"):
        tuik.migration()


def test_fixture_is_complete(migration_rows: Any) -> None:
    from tuik.migration import _parse

    df = _parse(migration_rows)
    assert df.groupby("year").size().tolist() == [6, 6]


def test_bad_payload_not_cached(fake_migration: Any) -> None:
    from tuik import _cache

    fake_migration.rows.append(dict(fake_migration.rows[0]))
    with pytest.raises(TuikResponseError):
        tuik.migration()
    assert _cache.read("migration") is None


def test_numpy_integers(fake_migration: Any) -> None:
    m = tuik.migration(year=np.int64(2024), format="matrix")
    assert m.loc["Ankara", "İstanbul"] == 2452
    assert tuik.migration(year=np.array([2023, 2024])).year.unique().tolist() == [2023, 2024]
    assert set(tuik.migration(origin=np.int64(6)).origin) == {"Ankara"}
    assert set(tuik.migration(origin=np.array([6, 34])).origin) == {"Ankara", "İstanbul"}


def test_matrix_rejects_float_year(fake_migration: Any) -> None:
    with pytest.raises(ValueError, match="single year"):
        tuik.migration(year=2024.0, format="matrix")  # type: ignore[arg-type]


def test_asymmetry_label_uses_display_names(fake_migration: Any) -> None:
    fake_migration.rows[0]["VerdigiGoc"] += 1
    with pytest.warns(TuikDataWarning, match="2023 Ankara→İstanbul$"):
        tuik.migration()


def test_data_warning_points_at_caller(fake_migration: Any) -> None:
    fake_migration.rows[0]["VerdigiGoc"] += 1
    with pytest.warns(TuikDataWarning) as rec:
        tuik.migration()
    assert rec[0].filename == __file__


def test_offline_warning_points_at_caller(fake_migration: Any) -> None:
    from datetime import datetime, timedelta, timezone

    from tuik import _cache
    from tuik.errors import TuikConnectionError

    tuik.migration()
    entry = _cache.read("migration")
    assert entry is not None
    _cache.write("migration", entry.payload, datetime.now(timezone.utc) - timedelta(days=30))

    def offline(progress: bool = True) -> list[dict[str, Any]]:
        raise TuikConnectionError("down")

    fake_migration.fetch_migration = offline
    with pytest.warns(UserWarning, match="using cached data") as rec:
        tuik.migration()
    assert rec[0].filename == __file__
