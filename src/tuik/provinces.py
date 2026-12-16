"""Province reference data (81 provinces) and name/code resolution."""

from __future__ import annotations

import difflib
import numbers
from collections.abc import Iterable
from importlib import resources
from io import StringIO

import pandas as pd

from tuik._entry import data_function
from tuik._text import tr_fold
from tuik.errors import ProvinceNotFoundError, TuikResponseError

__all__ = ["provinces"]


def _read_csv(name: str, **kwargs: object) -> pd.DataFrame:
    text = resources.files("tuik").joinpath("data").joinpath(name).read_text(encoding="utf-8")
    return pd.read_csv(StringIO(text), keep_default_na=False, **kwargs)  # type: ignore[call-overload,no-any-return]


def _key(s: str) -> str:
    """Matching key: folded and with all whitespace removed."""
    return tr_fold(s).replace(" ", "")


_TABLE: pd.DataFrame = _read_csv("provinces.csv", dtype={"nuts1": str, "nuts2": str, "nuts3": str})
_BY_KEY: dict[str, int] = {_key(n): int(c) for c, n in zip(_TABLE["code"], _TABLE["name"])}
_BY_KEY.update({_key(n): int(c) for c, n in zip(_TABLE["code"], _TABLE["name_upper"])})
_NAME_BY_CODE: dict[int, str] = {int(c): n for c, n in zip(_TABLE["code"], _TABLE["name"])}
_ALIAS_TABLE = _read_csv("aliases.csv", dtype=str)
_ALIASES: dict[str, int] = {
    _key(a): int(c) for a, c in zip(_ALIAS_TABLE["alias"], _ALIAS_TABLE["code"])
}
_HIST = _read_csv("historical.csv", dtype=str)
_HISTORICAL: dict[str, tuple[int | None, str]] = {
    _key(raw): (int(code) if code else None, name)
    for raw, code, name in zip(_HIST["raw"], _HIST["code"], _HIST["name"])
}


@data_function(None, "")
def provinces() -> pd.DataFrame:
    """Return the 81 provinces with plate code, names and NUTS (İBBS) codes.

    Columns: ``province_code`` (plate code), ``province``, ``province_upper``
    (TÜİK's uppercase spelling), ``nuts1``, ``nuts2``, ``nuts3``. The first two are
    named as in every other table, so it merges with them directly.
    """
    table: pd.DataFrame = _TABLE.rename(
        columns={"code": "province_code", "name": "province", "name_upper": "province_upper"}
    )
    return table


def _not_found(value: object) -> ProvinceNotFoundError:
    msg = f"Unknown province {value!r}."
    if isinstance(value, str):
        key = _key(value)
        names = {_key(n): n for n in _NAME_BY_CODE.values()}
        names.update({k: _NAME_BY_CODE[c] for k, c in _ALIASES.items()})
        close = difflib.get_close_matches(key, list(names), n=6, cutoff=0.6)
        shown = list(dict.fromkeys(names[k] for k in close))[:3]
        if shown:
            msg += " Did you mean: " + ", ".join(shown) + "?"
    else:
        msg += " Plate codes run from 1 to 81."
    return ProvinceNotFoundError(msg)


def resolve_province(value: str | int) -> int:
    """Resolve a province name (any case, with or without diacritics) or plate code.

    Plate codes may be Python or NumPy integers; ``bool`` is rejected.
    """
    if isinstance(value, bool):
        raise _not_found(value)
    if isinstance(value, numbers.Integral):
        code = int(value)
        if code in _NAME_BY_CODE:
            return code
        raise _not_found(code)
    if not isinstance(value, str):
        raise TypeError(
            "province must be a name (str) or a plate code (int), "
            f"not {type(value).__name__} {value!r}"
        )
    text = value.strip()
    if text.isascii() and text.isdigit():
        return resolve_province(int(text))
    key = _key(text)
    code = _BY_KEY.get(key)
    if code is None:
        code = _ALIASES.get(key)
    if code is None:
        raise _not_found(value)
    return code


def resolve_provinces(value: None | str | int | Iterable[str | int]) -> list[int] | None:
    """Resolve a single province or an iterable of provinces; ``None`` passes through."""
    if value is None:
        return None
    if isinstance(value, (str, bytes, numbers.Integral)) or not isinstance(value, Iterable):
        return [resolve_province(value)]  # type: ignore[arg-type]
    return [resolve_province(v) for v in value]


def canonical_from_tuik(raw: str) -> tuple[int | None, str]:
    """Map a TÜİK province spelling to ``(plate code, display name)``.

    Historical spellings map to their current province; abolished units yield
    ``(None, name)``. Unknown spellings raise ``TuikResponseError``.
    """
    key = _key(raw)
    if key in _HISTORICAL:
        return _HISTORICAL[key]
    code = _BY_KEY.get(key)
    if code is None:
        raise TuikResponseError(f"Unrecognised province name in TÜİK response: {raw!r}")
    return code, _NAME_BY_CODE[code]
