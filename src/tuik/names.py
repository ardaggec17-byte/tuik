"""Name statistics: baby names, most common names and most common surnames.

Backed by the JSON services of the TÜİK population portal. Each service returns the
top 30 ranks per place (and sex) for one year; rank ties can yield more or fewer rows.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd

from tuik import _fetch, _nip
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._http import BASE
from tuik._text import _lower_tr, title_tr, tr_fold
from tuik._validate import _report
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik

__all__ = ["baby_names", "common_names", "common_surnames"]

_MAX_RANK = 30
_SEX_LABEL = {0: "", 1: "male", 2: "female"}
_SEX_WORDS = {"male": 1, "erkek": 1, "female": 2, "kadin": 2}
_LEVEL_KEY = {"country": "turkiye", "province": "hepsi"}
_LEVEL_FORM = {"country": "", "province": "Hepsi"}
_TR_ALPHABET = {c: chr(0x1000 + i) for i, c in enumerate("abcçdefgğhıijklmnoöprsştuüvyz")}
_REFRESH_HINT = " (use refresh=True if a newer year was just published)"


@dataclass(frozen=True)
class _Kind:
    key: str  # cache key part
    url: str
    page: str  # portal page (cookie page and source_url)
    word_field: str  # name field in a row
    year_field: str
    sexed: bool
    column: str  # output column for the name


_KINDS = {
    "baby": _Kind(
        "baby",
        BASE + "/Home/IlYilBebekIsimForTable",
        "YeniDoganIsimleri",
        "Isim",
        "DogumYil",
        True,
        "name",
    ),
    "common": _Kind(
        "common",
        BASE + "/Home/IlYilToplamIsimForTable",
        "EnCokKullanilanIsimler",
        "Isim",
        "Yil",
        True,
        "name",
    ),
    "surname": _Kind(
        "surname",
        BASE + "/Home/IlYilToplamSoyIsimForTable",
        "EnCokKullanilanSoyIsimler",
        "SoyIsim",
        "Yil",
        False,
        "surname",
    ),
}


def _is_int(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _display(name: str) -> str:
    """TÜİK's upper-case spelling in Turkish title case, per word."""
    return title_tr(name)


def _parse_sex(sex: str | None, sexed: bool) -> list[int]:
    if not sexed:
        return [0]
    if sex is None:
        return [1, 2]
    code = _SEX_WORDS.get(tr_fold(sex)) if isinstance(sex, str) else None
    if code is None:
        raise ValueError(f"sex must be None, 'male' or 'female' (or 'erkek'/'kadın'), not {sex!r}")
    return [code]


def _parse_years(payload: str) -> list[int]:
    try:
        years = json.loads(payload)
    except ValueError:
        raise TuikResponseError("Year list is not valid JSON") from None
    if not isinstance(years, list) or not years or not all(_is_int(y) for y in years):
        raise TuikResponseError("Year list is not a non-empty list of integers")
    return sorted(years)


def _available_years(kind: _Kind, refresh: bool) -> list[int]:
    sex = 1 if kind.sexed else 0
    years, _ = _fetch.get_parsed(
        f"names-years-{kind.key}-{sex}",
        lambda: json.dumps(_fetch._client().fetch_years(kind.page, sex)),
        _parse_years,
        refresh=refresh,
    )
    return years


def _tr_sort_key(s: str) -> str:
    """Sort key following the Turkish alphabet (Ç after C, İ after I, Ş after S, ...)."""
    return "".join(_TR_ALPHABET.get(c, c) for c in _lower_tr(s))


def _check_year_type(year: object) -> None:
    """Reject a bad ``year`` before any network or cache lookup."""
    if year is None or _fetch.is_int(year):
        return
    if isinstance(year, (bool, str, bytes)) or not isinstance(year, Iterable):
        raise TypeError("year must be an int, an iterable of ints, or None")


def _resolve_years(available: list[int], year: None | int | Iterable[int]) -> list[int]:
    """Years to download; raises before any unit is fetched."""
    if year is None:
        return available
    probe = pd.DataFrame({"year": available})
    try:
        kept = _fetch.filter_years(probe, year)
    except ValueError as exc:
        raise ValueError(f"{exc}{_REFRESH_HINT}") from None
    return [int(y) for y in kept["year"]]


def _parse_unit(kind: _Kind, level: str, sex: int, year: int, payload: str) -> pd.DataFrame:
    what = f"{kind.page} {level} sex={sex} year={year}"
    try:
        rows = json.loads(payload)
    except ValueError:
        raise TuikResponseError(f"{what}: payload is not valid JSON") from None
    if not isinstance(rows, list) or not rows:
        raise TuikResponseError(f"{what}: response contains no rows")
    ints = ("IlKodu", "Cinsiyet", kind.year_field, "Sayi", "Sira")
    places: dict[str, tuple[int | None, str]] = {}
    records: list[tuple[Any, ...]] = []
    seen: set[tuple[object, ...]] = set()
    ones: set[int] = set()
    groups: set[int] = set()
    for r in rows:
        for k in (*ints, "IlAdi", kind.word_field):
            if not isinstance(r, dict) or k not in r:
                raise TuikResponseError(f"{what}: row is missing field {k!r}")
        for k in ints:
            if not _is_int(r[k]):
                raise TuikResponseError(f"{what}: field {k!r} is not an integer: {r[k]!r}")
        for k in ("IlAdi", kind.word_field):
            if not isinstance(r[k], str) or not r[k].strip():
                raise TuikResponseError(f"{what}: field {k!r} is not a non-empty string")
        if not 1 <= r["Sira"] <= _MAX_RANK:
            raise TuikResponseError(f"{what}: rank {r['Sira']} is outside 1-{_MAX_RANK}")
        if r["Cinsiyet"] != sex or r[kind.year_field] != year:
            raise TuikResponseError(
                f"{what}: row has Cinsiyet={r['Cinsiyet']} and year {r[kind.year_field]}"
            )
        code, province = _place(level, r["IlAdi"], r["IlKodu"], places, what)
        key = (province, r[kind.word_field])
        if key in seen:
            raise TuikResponseError(f"{what}: duplicate row for {key!r}")
        seen.add(key)
        groups.add(r["IlKodu"])
        if r["Sira"] == 1:
            ones.add(r["IlKodu"])
        records.append((code, province, r["Sira"], r[kind.word_field], r["Sayi"]))
    if groups != ones:
        raise TuikResponseError(f"{what}: some places have no rank-1 row")
    n = len(records)
    df: pd.DataFrame = pd.DataFrame(
        {
            "year": pd.array([year] * n, dtype="int64"),
            "level": [level] * n,
            "province_code": pd.array([x[0] for x in records], dtype="Int64"),
            "province": [x[1] for x in records],
        }
    )
    if kind.sexed:
        df["sex"] = [_SEX_LABEL[sex]] * n
    df["rank"] = pd.array([x[2] for x in records], dtype="Int64")
    df[kind.column] = [_display(x[3]) for x in records]
    df["count"] = pd.array([x[4] for x in records], dtype="Int64")
    df[f"{kind.column}_upper"] = [x[3] for x in records]
    return df


def _place(
    level: str, raw: str, code: int, cache: dict[str, tuple[int | None, str]], what: str
) -> tuple[int | None, str]:
    """Resolve a place name (cached) and check ``code`` against it on every row."""
    if raw not in cache:
        if level == "country":
            if tr_fold(raw) != "turkiye":
                raise TuikResponseError(f"{what}: country row has place {raw!r} (code {code})")
            cache[raw] = (None, "Türkiye")
        else:
            cache[raw] = canonical_from_tuik(raw)
    canon, display = cache[raw]
    expected = 0 if level == "country" else canon
    if canon is None and level == "province" or code != expected:
        raise TuikResponseError(f"{what}: province code {code} does not match name {raw!r}")
    return canon, display


def _load_unit(
    kind: str, level: str, sex: int, year: int, refresh: bool = False
) -> tuple[pd.DataFrame, datetime]:
    """Download (or read from cache) one (data set, level, sex, year) unit."""
    k = _KINDS[kind]
    form = {"ilAdi": _LEVEL_FORM[level], "yil": str(year)}
    if k.sexed:
        form["cinsiyet"] = str(sex)

    def download() -> str:
        rows = _fetch._client().fetch_json_table(k.url, k.page, form, desc=f"TÜİK {kind} names")
        return json.dumps(rows, ensure_ascii=False)

    unit: tuple[pd.DataFrame, datetime] = _fetch.get_parsed(
        f"names-{kind}-{_LEVEL_KEY[level]}-{sex}-{year}",
        download,
        lambda payload: _parse_unit(k, level, sex, year, payload),
        refresh=refresh,
    )
    return unit


def _check_count_order(df: pd.DataFrame, sexed: bool) -> None:
    """Warn when counts increase as the rank gets worse within a group."""
    bad: list[tuple[int, str]] = []
    keys = ["year", "province", *(["sex"] if sexed else [])]
    for key, g in df.groupby(keys, sort=False):
        by_rank = g.groupby("rank")["count"].agg(["min", "max"]).sort_index()
        prev_min = by_rank["min"].shift(1)
        if (by_rank["max"] > prev_min).any():
            parts = key if isinstance(key, tuple) else (key,)
            bad.append((int(str(parts[0])), " ".join(str(p) for p in parts[1:])))
    _report("names_count_by_rank", bad)


def _names(
    kind: str,
    sex: str | None,
    province: None | str | int | Iterable[str | int],
    year: None | int | Iterable[int],
    refresh: bool,
) -> pd.DataFrame:
    k = _KINDS[kind]
    sexes = _parse_sex(sex, k.sexed)
    level, codes = _nip.select(province)
    _check_year_type(year)
    years = _resolve_years(_available_years(k, refresh), year)
    frames: list[pd.DataFrame] = []
    retrieved: list[datetime] = []
    for y in years:
        for s in sexes:
            df, at = _load_unit(kind, level, s, y, refresh)
            frames.append(df)
            retrieved.append(at)
    out = pd.concat(frames, ignore_index=True)
    if codes is not None:
        out = out[out["province_code"].isin(codes)]
    _check_count_order(out, k.sexed)
    out = out.assign(
        _s=out["sex"].map({"male": 0, "female": 1}) if k.sexed else 0,
        _n=out[k.column].map(_tr_sort_key),
    )
    out = out.sort_values(
        ["year", "province_code", "_s", "rank", "_n"], na_position="last", kind="stable"
    ).drop(columns=["_s", "_n"])
    out = _fetch.attach_attrs(out.reset_index(drop=True), f"{BASE}/?value={k.page}", min(retrieved))
    out.attrs["datasets"] = [k.page]
    return out


@data_function("annual", "2018 – 2025")
@collects_stale
def baby_names(
    sex: str | None = None,
    province: None | str | int | Iterable[str | int] = None,
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Most common names given to newborns (top 30 ranks, ties included).

    ``sex`` is ``None`` (both), ``"male"`` or ``"female"`` (``"erkek"``/``"kadın"``
    also work). ``province`` is ``None`` for Türkiye, ``"all"`` or province names and
    plate codes. ``year=None`` returns every available year (2018 onward).
    Columns: year, level, province_code, province, sex, rank, name, count, name_upper.
    """
    return _names("baby", sex, province, year, refresh)


@data_function("annual", "2018 – 2025")
@collects_stale
def common_names(
    sex: str | None = None,
    province: None | str | int | Iterable[str | int] = None,
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Most common first names of the whole population (top 30 ranks, ties included).

    Arguments and columns as in :func:`baby_names`.
    """
    return _names("common", sex, province, year, refresh)


@data_function("annual", "2018 – 2025")
@collects_stale
def common_surnames(
    province: None | str | int | Iterable[str | int] = None,
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Most common surnames (top 30 ranks, ties included).

    Columns: year, level, province_code, province, rank, surname, count, surname_upper.
    """
    return _names("surname", None, province, year, refresh)
