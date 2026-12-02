"""Turkish-aware text helpers (case folding, title casing, number parsing)."""

from __future__ import annotations

import re
import unicodedata

_INT_RE = re.compile(r"-?[0-9]{1,3}(\.[0-9]{3})*")
_FLOAT_RE = re.compile(r"-?[0-9]{1,3}(\.[0-9]{3})*(,[0-9]+)?")
_FOLD_TABLE = str.maketrans("ığüşöçâîû", "igusocaiu")


def _lower_tr(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def tr_fold(s: str) -> str:
    """Lowercase with Turkish rules, strip diacritics, collapse whitespace.

    For matching only; the result is not meant for display.
    """
    folded = _lower_tr(unicodedata.normalize("NFC", s)).translate(_FOLD_TABLE)
    return " ".join(folded.split())


def _title_word(word: str) -> str:
    if not word:
        return word
    first = word[0].replace("i", "İ").replace("ı", "I").upper()
    return first + _lower_tr(word[1:])


def title_tr(s: str) -> str:
    """Title-case each whitespace-separated word using Turkish rules."""
    return " ".join(_title_word(w) for w in s.split())


def parse_tr_int(s: str) -> int:
    """Parse an integer with Turkish thousands separators, e.g. ``"2.283.609"``.

    An optional leading ``-`` is accepted (``"-6.279"``).

    Raises ``ValueError`` for anything that is not such a number.
    """
    text = s.strip()
    if not _INT_RE.fullmatch(text):
        raise ValueError(f"not a Turkish-formatted integer: {s!r}")
    return int(text.replace(".", ""))


def parse_tr_float(s: str) -> float:
    """Parse a Turkish-formatted number, e.g. ``"1.234,5"``, ``"-2,7"``, ``"112"``.

    Thousands use ``.`` in groups of three, the decimal part uses ``,``.
    The value is converted exactly as given (no rounding).
    Raises ``ValueError`` for anything else.
    """
    text = s.strip()
    if not _FLOAT_RE.fullmatch(text):
        raise ValueError(f"not a Turkish-formatted number: {s!r}")
    return float(text.replace(".", "").replace(",", "."))
