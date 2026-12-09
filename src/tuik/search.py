"""``tuik.search()``: find a dataset in the catalog by your own words, get code to run."""

from __future__ import annotations

import difflib
import re

import pandas as pd

from tuik._text import tr_fold
from tuik.registry import registry

ISSUES_URL = "https://github.com/ardaggec17-byte/tuik/issues"
_COLUMNS = ["id", "title_tr", "frequency", "levels", "coverage", "example"]
_FREQUENCY = {"annual": "yıllık", "monthly": "aylık", "": "zaman serisi değil"}
_LEVELS = {
    "country": "Türkiye",
    "province": "il düzeyi",
    "country;province": "Türkiye ve il düzeyi",
}
_WORD = re.compile(r"\w+")


def _keywords(row: pd.Series) -> list[str]:
    return [k for k in str(row["keywords"]).split(";") if k]


def _rank(table: pd.DataFrame, text: str) -> pd.DataFrame:
    query = tr_fold(text)
    tokens = _WORD.findall(query)
    scores: list[int] = []
    for _, row in table.iterrows():
        whole = {tr_fold(row["id"]), tr_fold(row["id"].replace("_", " "))}
        whole |= {tr_fold(row["title_tr"]), tr_fold(row["title_en"])}
        whole |= {tr_fold(k) for k in _keywords(row)}
        titles = tr_fold(f"{row['title_tr']} {row['title_en']}")
        hay = " ".join(
            [tr_fold(row["id"].replace("_", " ")), titles, *map(tr_fold, _keywords(row))]
        )
        if query in whole:
            scores.append(0)
        elif all(t in titles for t in tokens):
            scores.append(1)
        elif all(t in hay for t in tokens):
            scores.append(2)
        else:
            scores.append(-1)
    out = table.assign(_score=scores, _order=range(len(table)))
    out = out[out["_score"] >= 0].sort_values(["_score", "_order"])
    ranked: pd.DataFrame = out.drop(columns=["_score", "_order"])
    return ranked


def _closest(text: str, table: pd.DataFrame) -> str | None:
    vocab: dict[str, str] = {}
    for _, row in table.iterrows():
        for phrase in [row["id"], *_keywords(row), *str(row["title_tr"]).split()]:
            vocab.setdefault(tr_fold(phrase), phrase)
    match = difflib.get_close_matches(tr_fold(text), list(vocab), n=1, cutoff=0.75)
    return vocab[match[0]] if match else None


def _entry(i: int, row: pd.Series) -> str:
    head = f"{i}. {row['title_tr']} ({_FREQUENCY[row['frequency']]}, {_LEVELS[row['levels']]})"
    if row["coverage"]:
        head += f", {row['coverage']}"
    return f"{head}\n   {row['example']}\n"


def search(text: str = "", *, as_frame: bool = False) -> pd.DataFrame | None:
    """Search the catalog in Turkish or English and print ready-to-run code.

    Case and Turkish letters are ignored ("issizlik" finds "işsizlik"); a misspelled
    word is redirected to the closest one, and the redirect is shown. An empty
    ``text`` lists every dataset by topic. By default the results are printed and
    ``None`` is returned; ``as_frame=True`` returns them as a table instead
    (columns ``id``, ``title_tr``, ``frequency``, ``levels``, ``coverage``,
    ``example``) and prints nothing.
    """
    if not isinstance(text, str):
        raise TypeError(f"search text must be a str, not {type(text).__name__}")
    table = registry()
    lines: list[str] = []
    if not text.strip():
        found = table
        for topic in dict.fromkeys(table["topic_tr"]):
            lines.append(f"## {topic}\n")
            for i, (_, row) in enumerate(table[table["topic_tr"] == topic].iterrows(), 1):
                lines.append(_entry(i, row))
    else:
        found = _rank(table, text)
        if found.empty:
            close = _closest(text, table)
            if close is not None:
                found = _rank(table, close)
                lines.append(f'"{text}" için sonuç yok, en yakın eşleşme "{close}" gösteriliyor:')
        if found.empty:
            lines.append(
                f'"{text}" için sonuç bulunamadı. Aradığınız veri katalogda yoksa '
                f"istek açabilirsiniz: {ISSUES_URL}"
            )
        else:
            lines.append(f"{len(found)} sonuç:\n")
            lines.extend(_entry(i, row) for i, (_, row) in enumerate(found.iterrows(), 1))
    if as_frame:
        out: pd.DataFrame = found[_COLUMNS].reset_index(drop=True)
        return out
    print("\n".join(lines).rstrip("\n"))
    return None
