"""Migration statistics: internal summary, international flows and reasons."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from tuik import _nip, _validate
from tuik._http import BASE
from tuik._text import tr_fold
from tuik.errors import TuikResponseError

__all__ = ["international_migration", "migration_reasons", "migration_summary"]

ProvinceArg = None | str | int | Iterable[str | int]
YearArg = None | int | Iterable[int]

_REASON_CODES = {
    "Toplam": "total",
    "Tayin/ İş Değişikliği": "job_transfer",
    "İşe Başlamak/ İş Bulmak": "new_job",
    "Eğitim": "education",
    "Ailevi Neden": "family",
    "Daha İyi Konut ve Yaşam Koşulları": "better_housing",
    "Aile Bağımlı": "family_dependent",
    "Geri Dönme": "return",
    "Sağlık/ Bakım": "health_care",
    "Ev Alınması": "home_purchase",
    "Emeklilik": "retirement",
    "Diğer": "other",
    "Bilinmeyen": "unknown",
}
_DIRECTIONS = {"aldigi goc": "in", "verdigi goc": "out"}


def migration_summary(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Internal migration: inflow, outflow, net migration and net migration rate (per mille).

    TÜİK's Türkiye table has a single "Toplam İç Göç" column. Internal migrants
    leave one province and arrive in another, so Türkiye rows carry
    ``inflow = outflow = total``, ``net = 0`` and ``net_migration_rate = 0.0``.
    """
    level, codes = _nip.select(province)
    df, when = _nip.load("UlkeIciGoc", level, refresh)
    if level == "country":
        total = df["Toplam İç Göç"]
        df = df[_nip.FIRST_COLUMNS].copy()
        df["inflow"] = total
        df["outflow"] = total
        df["net"] = pd.array([0] * len(df), dtype="Int64")
        df["net_migration_rate"] = pd.array([0.0] * len(df), dtype="Float64")
    else:
        headers = _nip.DATASETS["UlkeIciGoc"].header["province"][2:]
        df = df.rename(
            columns=dict(
                zip(headers, ("inflow", "outflow", "net", "net_migration_rate"), strict=True)
            )
        )
        _validate.check_difference(df, "inflow", "outflow", "net", "inflow_minus_outflow_net")
    return _nip.finalize(df, codes, year, f"{BASE}/?value=UlkeIciGoc", ["UlkeIciGoc"], [when])


def international_migration(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """International migration: inflow and outflow, total and by sex."""
    level, codes = _nip.select(province)
    df, when = _nip.load("UluslarArasiIl", level, refresh)
    headers = _nip.DATASETS["UluslarArasiIl"].header["province"][2:]
    english = (
        "inflow",
        "inflow_male",
        "inflow_female",
        "outflow",
        "outflow_male",
        "outflow_female",
    )
    df = df.rename(columns=dict(zip(headers, english, strict=True)))
    _validate.check_parts_sum(
        df, ["inflow_male", "inflow_female"], "inflow", "inflow_male_female_total"
    )
    _validate.check_parts_sum(
        df, ["outflow_male", "outflow_female"], "outflow", "outflow_male_female_total"
    )
    return _nip.finalize(
        df, codes, year, f"{BASE}/?value=UluslararasiGoc", ["UluslarArasiIl"], [when]
    )


def migration_reasons(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Internal migration by reason, in long format (``direction``, ``reason``, ``count``).

    ``direction`` is ``"in"`` (ALDIĞI GÖÇ) or ``"out"`` (VERDİĞİ GÖÇ). The
    ``total`` reason is included as rows of its own.
    """
    level, codes = _nip.select(province)
    df, when = _nip.load("IllerArasiGocNeden", level, refresh)
    df = df.rename(columns=_REASON_CODES)
    directions: list[str] = []
    for value in df["Göç Durumu"]:
        direction = _DIRECTIONS.get(tr_fold(str(value)))
        if direction is None:
            raise TuikResponseError(f"IllerArasiGocNeden has an unknown Göç Durumu {value!r}")
        directions.append(direction)
    df["direction"] = directions
    reasons = list(_REASON_CODES.values())
    _validate.check_parts_sum(df, reasons[1:], "total", "migration_reasons_total")

    # Stable sorting in ``finalize`` keeps this (direction, reason) order per place.
    parts = []
    for direction in ("in", "out"):
        sub = df[df["direction"] == direction]
        for reason in reasons:
            part = sub[_nip.FIRST_COLUMNS].copy()
            part["direction"] = direction
            part["reason"] = reason
            part["count"] = sub[reason].astype("Int64")
            parts.append(part)
    long = pd.concat(parts, ignore_index=True)
    return _nip.finalize(
        long, codes, year, f"{BASE}/?value=GocEtmeNedenleri", ["IllerArasiGocNeden"], [when]
    )
