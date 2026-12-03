import warnings
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError

FIRST = ["year", "level", "province_code", "province"]
REASONS = [
    "total",
    "job_transfer",
    "new_job",
    "education",
    "family",
    "better_housing",
    "family_dependent",
    "return",
    "health_care",
    "home_purchase",
    "retirement",
    "other",
    "unknown",
]


def test_summary_country(fake_nip: Any) -> None:
    df = tuik.migration_summary()
    assert list(df.columns) == [*FIRST, "inflow", "outflow", "net", "net_migration_rate"]
    assert [str(df[c].dtype) for c in df.columns[4:]] == ["Int64", "Int64", "Int64", "Float64"]
    assert str(df["year"].dtype) == "int64" and df.province_code.isna().all()
    assert set(df.province) == {"Türkiye"}
    assert (df["net"] == 0).all() and (df["net_migration_rate"] == 0.0).all()
    assert (df["inflow"] == df["outflow"]).all()
    row = df[df.year == 2025].iloc[0]
    assert row["inflow"] == row["outflow"] == 2475019
    assert df.attrs["datasets"] == ["UlkeIciGoc"]
    assert df.attrs["source_url"] == "https://nip.tuik.gov.tr/?value=UlkeIciGoc"
    assert [c[1] for c in fake_nip.calls] == [""]


def test_summary_provinces_signed(fake_nip: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = tuik.migration_summary("all")
    assert len(df) == 81 * df.year.nunique()
    adana = df[(df.year == 2025) & (df.province_code == 1)].iloc[0]
    assert (adana["inflow"], adana["outflow"], adana["net"]) == (49680, 55959, -6279)
    assert adana["net_migration_rate"] == -2.7
    adiyaman = df[(df.year == 2025) & (df.province_code == 2)].iloc[0]
    assert (adiyaman["net"], adiyaman["net_migration_rate"]) == (621, 1.0)
    assert df.equals(
        df.sort_values(["year", "province_code"], kind="stable").reset_index(drop=True)
    )


def test_summary_net_check(fake_nip: Any) -> None:
    key = ("UlkeIciGoc", "Hepsi")
    assert "-6.279" in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace("-6.279", "-6.278", 1)
    with pytest.warns(TuikDataWarning, match=r"\(inflow_minus_outflow_net\).*Adana"):
        tuik.migration_summary("all")


def test_international(fake_nip: Any) -> None:
    cols = ["inflow", "inflow_male", "inflow_female", "outflow", "outflow_male", "outflow_female"]
    df = tuik.international_migration()
    assert list(df.columns) == [*FIRST, *cols]
    assert all(str(df[c].dtype) == "Int64" for c in cols)
    row = df[df.year == 2024].iloc[0]
    assert [row[c] for c in cols] == [314588, 171336, 143252, 424345, 236396, 187949]
    assert df.attrs["source_url"] == "https://nip.tuik.gov.tr/?value=UluslararasiGoc"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        prov = tuik.international_migration("izmir", year=2024)
    assert prov.province_code.tolist() == [35]
    assert [prov[c].iloc[0] for c in cols] == [11738, 5623, 6115, 14176, 7634, 6542]


@pytest.mark.parametrize(
    ("old", "new", "check"),
    [("171.336", "171.337", "inflow_male_female_total"), ("187.949", "187.950", "outflow")],
)
def test_international_checks(fake_nip: Any, old: str, new: str, check: str) -> None:
    key = ("UluslarArasiIl", "")
    assert old in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace(old, new, 1)
    with pytest.warns(TuikDataWarning, match=rf"\({check}.*2024 Türkiye"):
        tuik.international_migration()


def test_reasons_country(fake_nip: Any) -> None:
    df = tuik.migration_reasons(year=2025)
    assert list(df.columns) == [*FIRST, "direction", "reason", "count"]
    assert str(df["count"].dtype) == "Int64"
    assert len(df) == 26
    assert df.direction.tolist() == ["in"] * 13 + ["out"] * 13
    assert df.reason.tolist() == REASONS * 2
    assert df["count"].tolist()[:13] == [
        2475019, 269153, 219490, 406144, 131755, 510226, 564114,
        86189, 14355, 60022, 11885, 43388, 158298,
    ]  # fmt: skip
    assert df.attrs["datasets"] == ["IllerArasiGocNeden"]
    assert df.attrs["source_url"] == "https://nip.tuik.gov.tr/?value=GocEtmeNedenleri"


def test_reasons_provinces(fake_nip: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = tuik.migration_reasons("all")
    assert len(df) == 81 * 26 * df.year.nunique()
    assert df.index.tolist() == list(range(len(df)))
    keys = df.groupby(["year", "province_code"], sort=False).ngroups
    assert keys == 81 * df.year.nunique()
    assert df.year.is_monotonic_increasing
    izmir = tuik.migration_reasons("izmir", year=2025)
    assert izmir["count"].iloc[0] == 106083 and izmir["count"].iloc[13] == 98728
    assert izmir.direction.tolist() == ["in"] * 13 + ["out"] * 13


def test_reasons_unknown_direction(fake_nip: Any) -> None:
    key = ("IllerArasiGocNeden", "")
    fake_nip.tables[key] = fake_nip.tables[key].replace(
        "VERD&#x130;&#x11E;&#x130; G&#xD6;&#xC7;", "BASKA", 1
    )
    with pytest.raises(TuikResponseError, match="Göç Durumu"):
        tuik.migration_reasons()


def test_reasons_total_check(fake_nip: Any) -> None:
    key = ("IllerArasiGocNeden", "")
    assert "269.153" in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace("269.153", "269.154", 1)
    with pytest.warns(TuikDataWarning, match=r"\(migration_reasons_total\).*2025 Türkiye"):
        df = tuik.migration_reasons()
    assert isinstance(df, pd.DataFrame)


@pytest.mark.parametrize(
    ("name", "fn"),
    [
        ("UlkeIciGoc", "migration_summary"),
        ("UluslarArasiIl", "international_migration"),
    ],
)
def test_header_english_length_mismatch_raises(
    monkeypatch: pytest.MonkeyPatch, name: str, fn: str
) -> None:
    import dataclasses

    from tuik import _nip

    ds = _nip.DATASETS[name]
    longer = {**ds.header, "province": (*ds.header["province"], "Extra")}
    patched = dataclasses.replace(ds, header=longer)
    monkeypatch.setitem(_nip.DATASETS, name, patched)
    monkeypatch.setattr(_nip, "load", lambda *a, **k: (pd.DataFrame(), None))
    with pytest.raises(ValueError):
        getattr(tuik, fn)("all")


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _province_total_case(
    fake_nip: Any, fn: str, dataset: str, old: str, new: str, kwargs: dict[str, Any]
) -> None:
    fn_ = getattr(tuik, fn)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fn_()  # caches the real country table
        fn_("all", **kwargs)  # recorded fixtures: silent
    tuik.clear_cache()
    key = (dataset, "")
    assert old in fake_nip.tables[key]
    fake_nip.tables[key] = fake_nip.tables[key].replace(old, new, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the doctored country row may trip its own checks
        fn_()


def test_summary_province_total_check(fake_nip: Any) -> None:
    _province_total_case(fake_nip, "migration_summary", "UlkeIciGoc", "2.475.019", "2.475.020", {})
    with pytest.warns(TuikDataWarning) as rec:
        tuik.migration_summary("all")
    names = {str(w.message).split("(")[1].split(")")[0] for w in rec}
    assert names == {"inflow_provinces_total", "outflow_provinces_total"}


@pytest.mark.parametrize(
    ("old", "col"),
    [("314.588", "inflow"), ("171.336", "inflow_male"), ("187.949", "outflow_female")],
)
def test_international_province_total_check(fake_nip: Any, old: str, col: str) -> None:
    new = _fmt(int(old.replace(".", "")) + 1)
    _province_total_case(fake_nip, "international_migration", "UluslarArasiIl", old, new, {})
    with pytest.warns(TuikDataWarning, match=rf"\({col}_provinces_total\).*2024 Türkiye"):
        tuik.international_migration("all")


@pytest.mark.parametrize(
    ("direction", "reason", "index"), [("in", "education", 3), ("in", "unknown", 12)]
)
def test_reasons_province_total_check(
    fake_nip: Any, direction: str, reason: str, index: int
) -> None:
    value = int(tuik.migration_reasons(year=2025)["count"].iloc[index])
    old = _fmt(value)
    _province_total_case(
        fake_nip, "migration_reasons", "IllerArasiGocNeden", old, _fmt(value + 1), {}
    )
    with pytest.warns(TuikDataWarning, match=rf"\({direction}_{reason}_provinces_total\)"):
        tuik.migration_reasons("all")


def test_reasons_out_province_total_check(fake_nip: Any) -> None:
    value = int(tuik.migration_reasons(year=2025)["count"].iloc[13 + 3])  # out, education
    old = _fmt(value)
    tuik.migration_reasons()  # caches the country table
    tuik.clear_cache()
    key = ("IllerArasiGocNeden", "")
    table = fake_nip.tables[key]
    first = table.index(old)
    second = table.index(old, first + 1)  # in == out for Türkiye; the second cell is "out"
    fake_nip.tables[key] = table[:second] + _fmt(value + 1) + table[second + len(old) :]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tuik.migration_reasons()
    with pytest.warns(TuikDataWarning, match=r"\(out_education_provinces_total\)"):
        tuik.migration_reasons("all")


def test_province_totals_skipped_when_country_expired(fake_nip: Any) -> None:
    from datetime import datetime, timedelta, timezone

    from tuik import _cache, _nip

    tuik.migration_summary()
    key = _nip.cache_key("UlkeIciGoc", "country")
    entry = _cache.read(key)
    assert entry is not None
    _cache.write(
        key,
        entry.payload.replace("2.475.019", "2.475.020", 1),
        datetime.now(timezone.utc) - timedelta(days=30),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.migration_summary("all")
