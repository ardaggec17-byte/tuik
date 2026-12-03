"""Registry and generic loader for "Yıl | Düzey" tables of the population portal.

Every supported dataset is a table posted by ``Home/GetInformation`` whose first
two columns are ``Yıl`` (year) and ``Düzey`` (Türkiye or a province), followed by
value columns. Headers and value kinds below were recorded verbatim from the live
service on 2026-12-02 (see ``tests/fixtures/nip``), TÜİK typos included.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from typing import Any, Literal

import pandas as pd

from tuik import _cache, _fetch
from tuik._text import parse_tr_float, parse_tr_int, tr_fold
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_provinces

Level = Literal["country", "province"]
Kind = Literal["int", "float", "str"]

FIRST_COLUMNS = ["year", "level", "province_code", "province"]
_KEY = ["year", "level", "province"]
_DTYPES: dict[str, str] = {"int": "Int64", "float": "Float64", "str": "string"}
_VALUES: dict[Level, str] = {"country": "", "province": "Hepsi"}
_SUFFIX: dict[Level, str] = {"country": "turkiye", "province": "hepsi"}
_UNGROUPED_INT = re.compile(r"-?[0-9]+")
_UNGROUPED_FLOAT = re.compile(r"-?[0-9]+(,[0-9]+)?")


@dataclass(frozen=True)
class Dataset:
    """One supported portal dataset."""

    name: str  # TÜİK name posted as ``name``, e.g. "CanliDogum"
    page: str  # cookie page, e.g. "Dogum"
    header: dict[Level, tuple[str, ...]]  # exact expected header per level
    kinds: dict[str, Kind]  # value column (Turkish header) -> kind
    blank_ok: frozenset[str] = frozenset()  # value columns allowed to be blank
    # Numeric columns in which TÜİK prints negative values.
    signed: frozenset[str] = frozenset()
    # Numeric columns in which TÜİK omits the thousands separator.
    ungrouped: frozenset[str] = frozenset()


def _ds(
    name: str,
    page: str,
    columns: tuple[str, ...],
    *,
    floats: Iterable[str] = (),
    strings: Iterable[str] = (),
    country: tuple[str, ...] | None = None,
    signed: Iterable[str] = (),
    ungrouped: Iterable[str] = (),
    blank_ok: Iterable[str] = (),
) -> Dataset:
    """Build a dataset; value columns are ``int`` unless listed as float/string."""
    country = columns if country is None else country
    floats, strings = set(floats), set(strings)
    kinds: dict[str, Kind] = {}
    for col in dict.fromkeys((*country, *columns)):
        kinds[col] = "str" if col in strings else "float" if col in floats else "int"
    return Dataset(
        name=name,
        page=page,
        header={"country": ("Yıl", "Düzey", *country), "province": ("Yıl", "Düzey", *columns)},
        kinds=kinds,
        blank_ok=frozenset(blank_ok),
        signed=frozenset(signed),
        ungrouped=frozenset(ungrouped),
    )


_SEX = ("Toplam", "Erkek", "Kadın")
_AGE_DEP_RATIOS = (
    "Oran (0-14) (%)",
    "Oran (15-64) (%)",
    "Oran (65+) (%)",
    "Toplam Bağımlılık Oranı (%)",
    "Çocuk Bağımlılık Oranı (%)",
    "Yaşlı Bağımlılık Oranı (%)",
)
_MARITAL = tuple(
    f"{s} {x}" for s in ("Hiç Evlenmedi", "Evli", "Boşandı", "Eşi Öldü", "Bilinmeyen") for x in _SEX
)
_REASONS = (
    "Toplam",
    "Tayin/ İş Değişikliği",
    "İşe Başlamak/ İş Bulmak",
    "Eğitim",
    "Ailevi Neden",
    "Daha İyi Konut ve Yaşam Koşulları",
    "Aile Bağımlı",
    "Geri Dönme",
    "Sağlık/ Bakım",
    "Ev Alınması",
    "Emeklilik",
    "Diğer",
    "Bilinmeyen",
)
_HOUSEHOLD_TYPES = (
    "Toplam",
    "Tek Kişilik Hanehalkı",
    "En Az Bir Çekirdek Aile ve Diğer Kişilerden Oluşan Hanehalkı",
    "Tek Çekirdek Aileden Oluşan Hanehalkı",
    "Çekirdek Aile Bulunmayan Birden Fazla Kişiden Oluşan Hanehalkı",
)


def _rate(
    name: str,
    page: str,
    column: str,
    *,
    signed: Iterable[str] = (),
    ungrouped: Iterable[str] = (),
) -> Dataset:
    """A dataset with a single Float64 value column."""
    return _ds(name, page, (column,), floats=(column,), signed=signed, ungrouped=ungrouped)


_ALL: tuple[Dataset, ...] = (
    # births
    _ds("CanliDogum", "Dogum", ("Canlı Dogum Sayısı",)),
    _rate("KabaDogumHizi", "Dogum", "Kaba Doğum Hızı (Binde)"),
    _rate("ToplamDoHizi", "Dogum", "Toplam Doğurganlık Hızı (Çocuk Sayısı)"),
    # deaths
    _ds("Olum", "Olum", ("Ölüm Sayısı",)),
    _rate("KabaOlumHizi", "Olum", "Kaba Ölüm Hızı (Binde)"),
    _ds("BebekOlumu", "Olum", ("Bebek Ölüm Sayısı",)),
    _rate("BebekOlumHizi", "Olum", "Bebek Ölüm Hızı (Binde)"),
    # A count of deaths under age five: Int64 although the header contains "Yaş".
    _ds("BesYasAltiOlum", "Olum", ("Beş Yaş Altı Ölüm Sayısı",)),
    _rate("BesYasAltiOlumHizi", "Olum", "Beş Yaş Altı Ölüm Hızı (Binde)"),
    # marriages and divorces
    _ds("Evlenme", "Evlenme", ("Evlenme Sayısı",)),
    _rate("KabaEvlenmeHizi", "Evlenme", "Kaba Evlenme Hızı (Binde)"),
    _ds(
        "OrtaIlkEvlenYasi",
        "Evlenme",
        ("İlk Evlenme Yaşı Erkek", "İlk Evlenme Yaşı Kadın"),
        floats=("İlk Evlenme Yaşı Erkek", "İlk Evlenme Yaşı Kadın"),
    ),
    _ds("Bosanma", "Bosanma", ("Boşanma Sayısı",)),
    _rate("KabaBosanmaHizi", "Bosanma", "Kaba Boşanma Hızı (Binde)"),
    # internal migration: one column for Türkiye, four for provinces
    _ds(
        "UlkeIciGoc",
        "UlkeIciGoc",
        ("Aldığı Göç", "Verdiği Göç", "Net Göç", "Net Göç Hızı"),
        floats=("Net Göç Hızı",),
        country=("Toplam İç Göç",),
        signed=("Net Göç", "Net Göç Hızı"),
    ),
    # population indicators
    _rate(
        "NufusArtisHizi",
        "NufusArtisHizi",
        "Nüfus Artış Hızı(Binde)",
        signed=("Nüfus Artış Hızı(Binde)",),
    ),
    # Recorded 2026-12-02: values are integers, and İstanbul's (≥ 1000) are printed
    # without a thousands separator, e.g. 2025 İSTANBUL "2943", 1985 İSTANBUL "1023".
    _rate(
        "NufusYogunlugu",
        "NufusYogunlugu",
        "Nüfus Yoğunluğu(Kişi/km2)",
        ungrouped=("Nüfus Yoğunluğu(Kişi/km2)",),
    ),
    _ds("OrtancaYas", "OrtancaYas", _SEX, floats=_SEX),
    _ds(
        "YasBagimlilikOrani",
        "YasBagimlilikOrani",
        (
            *(f"{s}{g}" for s in _SEX for g in ("", " (0-14)", " (15-64)", " (65+)")),
            "Bilinmeyen Toplam",
            "Bilinmeyen Erkek",
            "Bilinmeyen Kadın",
            *_AGE_DEP_RATIOS,
        ),
        floats=_AGE_DEP_RATIOS,
    ),
    # households
    _ds("HanehalkiSayisi", "HanehalkiSayisi", ("Hanehalkı Sayısı",)),
    _rate(
        "OrtalamaHanehalkiBuyuklugu",
        "OrtalamaHanehalkiBuyuklugu",
        "Ortalama Hanehalkı Büyüklüğü(Kişi Sayısı)",
    ),
    _ds("HanehalkiTipi", "HanehalkiTipi", _HOUSEHOLD_TYPES),
    # marital status, foreign population, international migration
    _ds("MedeniDurum", "MedeniDurum", (*_SEX, *_MARITAL)),
    _ds("YabanciNufusBuyuklugu", "YabanciNufusBuyuklugu", _SEX),
    _ds(
        "UluslarArasiIl",
        "UluslararasiGoc",
        ("Gelen", "Erkek Gelen", "Kadın Gelen", "Giden", "Erkek Giden", "Kadın Giden"),
    ),
    # Reasons for migration: two rows (ALDIĞI GÖÇ / VERDİĞİ GÖÇ) per year and
    # Düzey, so the string column "Göç Durumu" is part of the row key. All
    # reason columns, including "...Yaşam Koşulları", are counts.
    _ds(
        "IllerArasiGocNeden",
        "GocEtmeNedenleri",
        ("Göç Durumu", *_REASONS),
        strings=("Göç Durumu",),
    ),
    # v0.1 population by sex (shares the v0.1 cache keys)
    _ds("CinsiyeteGoreNufus", "CinsiyeteGoreNufus", ("Toplam Nüfus", "Erkek Nüfus", "Kadın Nüfus")),
)

DATASETS: dict[str, Dataset] = {ds.name: ds for ds in _ALL}
_BY_KEY: dict[str, Dataset] = {ds.name.casefold(): ds for ds in _ALL}
_LEGACY_KEYS: dict[str, dict[Level, str]] = {
    "CinsiyeteGoreNufus": {"country": "population-turkiye", "province": "population-hepsi"}
}


def lookup(name: str) -> Dataset:
    """Return the dataset called ``name`` (case- and whitespace-insensitive)."""
    if not isinstance(name, str):
        raise TypeError(f"dataset name must be a str, not {type(name).__name__}")
    key = "".join(name.split()).casefold()
    if key in _BY_KEY:
        return _BY_KEY[key]
    msg = f"Unknown dataset {name!r}."
    close = difflib.get_close_matches(key, list(_BY_KEY), n=3, cutoff=0.6)
    if close:
        msg += " Did you mean: " + ", ".join(_BY_KEY[k].name for k in close) + "?"
    raise ValueError(msg)


def cache_key(name: str, level: Level) -> str:
    """Cache key for a dataset at a level (``nip-<name>-turkiye`` / ``-hepsi``)."""
    ds = lookup(name)
    if ds.name in _LEGACY_KEYS:
        return _LEGACY_KEYS[ds.name][level]
    return f"nip-{ds.name.lower()}-{_SUFFIX[level]}"


def read_table(html: str, header: list[str], what: str) -> pd.DataFrame:
    """Read the first HTML table as strings and check its exact header.

    ``thousands=None`` matters: pandas' default (``","``) silently deletes the
    decimal comma ("10,4" -> "104") even when every column is read as ``str``.
    """
    try:
        tables = pd.read_html(
            StringIO(html),
            keep_default_na=False,
            thousands=None,  # type: ignore[arg-type]  # pandas accepts None
            converters={i: str for i in range(len(header))},
        )
    except ValueError:
        raise TuikResponseError(f"{what} response contains no table") from None
    raw = tables[0]
    if list(raw.columns) != header:
        raise TuikResponseError(
            f"Unexpected {what.lower()} table header {list(raw.columns)!r}, expected {header!r}"
        )
    if raw.empty:
        raise TuikResponseError(f"{what} table has no rows")
    return raw


def _year(cell: str, what: str) -> int:
    text = cell.strip()
    if not (text.isascii() and text.isdigit()):
        raise TuikResponseError(f"{what} table contains an invalid year: {cell!r}")
    return int(text)


def _number_parser(ds: Dataset, col: str) -> Callable[[str], float | int]:
    kind = ds.kinds[col]
    parse: Callable[[str], float | int] = parse_tr_float if kind == "float" else parse_tr_int

    def convert(cell: str) -> float | int:
        text = cell.strip()
        try:
            value = parse(text)
        except ValueError:
            pattern = _UNGROUPED_FLOAT if kind == "float" else _UNGROUPED_INT
            if col not in ds.ungrouped or not pattern.fullmatch(text):
                raise TuikResponseError(
                    f"{ds.name} column {col!r} contains an invalid number: {cell!r}"
                ) from None
            value = float(text.replace(",", ".")) if kind == "float" else int(text)
        if value < 0 and col not in ds.signed:
            raise TuikResponseError(
                f"{ds.name} column {col!r} contains an unexpected negative value: {cell!r}"
            )
        return value

    return convert


def _parse(ds: Dataset, level: Level, html: str) -> pd.DataFrame:
    header = list(ds.header[level])
    raw = read_table(html, header, ds.name)
    names: dict[str, tuple[int | None, str]] = {}
    for name in raw["Düzey"].unique():
        if level == "country":
            if tr_fold(name) != "turkiye":
                raise TuikResponseError(
                    f"{ds.name} country table has Düzey {name!r}, expected 'Türkiye'"
                )
            names[name] = (None, "Türkiye")
        else:
            names[name] = canonical_from_tuik(name)

    years = [_year(y, ds.name) for y in raw["Yıl"]]
    places = [names[n] for n in raw["Düzey"]]
    columns = header[2:]
    blank: dict[str, list[bool]] = {}
    for col in columns:
        flags = [cell.strip() == "" for cell in raw[col]]
        if any(flags) and col not in ds.blank_ok:
            i = flags.index(True)
            raise TuikResponseError(
                f"{ds.name} has a blank cell in column {col!r} "
                f"for {years[i]} {raw['Düzey'].iloc[i]!r}"
            )
        blank[col] = flags

    strings = [c for c in columns if ds.kinds[c] == "str"]
    keys = zip(years, (p[1] for p in places), *(raw[c].str.strip() for c in strings))
    seen: set[tuple[object, ...]] = set()
    for key in keys:
        if key in seen:
            raise TuikResponseError(f"{ds.name} table has duplicate rows for {key!r}")
        seen.add(key)

    df: pd.DataFrame = pd.DataFrame(
        {
            "year": pd.array(years, dtype="int64"),
            "level": [level] * len(raw),
            "province_code": pd.array([p[0] for p in places], dtype="Int64"),
            "province": [p[1] for p in places],
        }
    )
    for col in columns:
        kind = ds.kinds[col]
        if kind == "str":
            values: list[Any] = [None if b else c.strip() for c, b in zip(raw[col], blank[col])]
        else:
            convert = _number_parser(ds, col)
            values = [None if b else convert(c) for c, b in zip(raw[col], blank[col])]
        df[col] = pd.array(values, dtype=_DTYPES[kind])  # type: ignore[call-overload]
    return df


def load(name: str, level: Level, refresh: bool = False) -> tuple[pd.DataFrame, datetime]:
    """Download (or read from cache) and parse one dataset at one level."""
    ds = lookup(name)
    value = _VALUES[level]
    return _fetch.get_parsed(
        cache_key(ds.name, level),
        lambda: _fetch._client().fetch_table(ds.page, value, ds.name),
        lambda html: _parse(ds, level, html),
        refresh=refresh,
    )


def cached(name: str, level: Level) -> pd.DataFrame | None:
    """Parse the cached payload of a dataset, if any (never touches the network)."""
    ds = lookup(name)
    entry = _cache.read(cache_key(ds.name, level))
    if entry is None:
        return None
    return _parse(ds, level, entry.payload)


def fresh_country(name: str) -> pd.DataFrame | None:
    """The cached Türkiye table of a dataset, only if its cache entry is still fresh.

    Used as the reference for province-total checks; never touches the network.
    """
    entry = _cache.read(cache_key(lookup(name).name, "country"))
    if entry is None or not _cache.is_fresh(entry):
        return None
    return _parse(lookup(name), "country", entry.payload)


def select(province: None | str | int | Iterable[str | int]) -> tuple[Level, list[int] | None]:
    """Map a ``province`` argument to ``(level, plate codes)`` like ``population()``.

    ``None`` -> Türkiye; ``"all"`` (any case) -> every province; anything else is
    resolved to plate codes, filtered locally from the province table.
    """
    if province is None:
        return "country", None
    if isinstance(province, str) and province.strip().lower() == "all":
        return "province", None
    return "province", resolve_provinces(province)


def _check_unique(df: pd.DataFrame) -> None:
    dup = df.duplicated(_KEY, keep=False)
    if dup.any():
        row = df.loc[dup, _KEY].iloc[0]
        raise TuikResponseError(
            f"Duplicate rows for {int(row['year'])} {row['province']!r} before merging"
        )


def merge(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Outer-join frames on ``(year, level, province)``.

    ``province_code`` is the first non-missing code across the inputs; value
    columns must not overlap. Row order is unspecified (see :func:`finalize`).
    """
    if not frames:
        raise ValueError("merge() needs at least one frame")
    for df in frames:
        _check_unique(df)
    values = [c for df in frames for c in df.columns[4:]]
    if len(values) != len(set(values)):
        raise ValueError(f"Overlapping value columns: {values!r}")
    if len(frames) == 1:
        return frames[0]
    out = frames[0].rename(columns={"province_code": "_code0"})
    for i, df in enumerate(frames[1:], start=1):
        out = out.merge(
            df.rename(columns={"province_code": f"_code{i}"}), on=_KEY, how="outer", sort=False
        )
    code = out["_code0"]
    for i in range(1, len(frames)):
        code = code.combine_first(out[f"_code{i}"])
    out["province_code"] = code.astype("Int64")
    result: pd.DataFrame = out[[*FIRST_COLUMNS, *values]].reset_index(drop=True)
    return result


def finalize(
    df: pd.DataFrame,
    codes: list[int] | None,
    year: None | int | Iterable[int],
    source_url: str,
    names: list[str],
    retrieved: list[datetime],
) -> pd.DataFrame:
    """Filter by plate codes and years, sort, reset the index and attach attrs.

    Rows are sorted by ``year``, then ``province_code`` (missing last), then
    ``province``. ``retrieved_at`` is the oldest of ``retrieved``.
    """
    if codes is not None:
        df = df[df["province_code"].isin(codes)]
    df = _fetch.filter_years(df, year)
    df = df.sort_values(["year", "province_code", "province"], na_position="last", kind="stable")
    out = _fetch.attach_attrs(df.reset_index(drop=True), source_url, min(retrieved))
    out.attrs["datasets"] = list(names)
    return out
