"""``tuik.search()``: find a dataset in the catalog by your own words, get code to run."""

from __future__ import annotations

import difflib
import re

import pandas as pd

from tuik import _sdmx_catalog
from tuik._text import tr_fold
from tuik.provinces import _TABLE as _PROVINCE_TABLE
from tuik.registry import registry

ISSUES_URL = "https://github.com/ardaggec17-byte/tuik/issues"
_COLUMNS = ["id", "title_tr", "frequency", "levels", "coverage", "example"]
_SDMX_SHOWN = 10
_SDMX_NOTE = "needs TUIK_API_KEY"
_FREQUENCY = {"annual": "annual", "monthly": "monthly", "": "not a time series"}
_LEVELS = {
    "country": "Türkiye",
    "province": "provinces",
    "country;province": "Türkiye and provinces",
}
_TOPICS_EN = {
    "Nüfus": "Population",
    "Hanehalkı": "Households",
    "Doğum, ölüm, evlenme, boşanma": "Births, deaths, marriages, divorces",
    "Göç": "Migration",
    "İsimler": "Names",
    "Fiyatlar": "Prices",
    "İşgücü": "Labour",
    "Coğrafya": "Geography",
    "Eğitim": "Education",
    "Konut": "Housing",
}
_WORD = re.compile(r"\w+")
# words that describe how, not what: they must not make a query come back empty
_FILLER = frozenset(
    tr_fold(w)
    for w in [
        "il",
        "iller",
        "ile",
        "illere",
        "ilçe",
        "bazında",
        "bazlı",
        "düzeyi",
        "düzeyinde",
        "veri",
        "verileri",
        "verisi",
        "istatistik",
        "istatistikleri",
        "istatistiği",
        "türkiye",
        "tüik",
        "göre",
        "için",
        "ve",
        "yıllık",
        "by",
        "of",
        "the",
        "and",
        "in",
        "for",
        "per",
        "data",
        "statistics",
        "province",
        "provinces",
        "provincial",
    ]
)
_PROVINCES: dict[str, str] = {tr_fold(n): n for n in _PROVINCE_TABLE["name"]}


def _tokens(text: str) -> tuple[list[str], str | None]:
    """Query words without filler words and province names, plus the province found."""
    words = _WORD.findall(tr_fold(text))
    province = next((_PROVINCES[w] for w in words if w in _PROVINCES), None)
    kept = [w for w in words if w not in _FILLER and w not in _PROVINCES]
    return (kept or words), province


def _hit(token: str, hay: str) -> bool:
    """Substring match, or a shared stem of 4+ letters ("nufusu" finds "nufus")."""
    if token in hay:
        return True
    if len(token) < 4:
        return False
    return any(
        len(w) >= 4 and (token.startswith(w) or w.startswith(token)) for w in _WORD.findall(hay)
    )


def _keywords(row: pd.Series) -> list[str]:
    return [k for k in str(row["keywords"]).split(";") if k]


def _hay(row: pd.Series) -> tuple[set[str], str, str]:
    """Exact phrases, titles and all searchable text of one catalog row, folded."""
    whole = {tr_fold(row["id"]), tr_fold(row["id"].replace("_", " "))}
    whole |= {tr_fold(row["title_tr"]), tr_fold(row["title_en"])}
    whole |= {tr_fold(k) for k in _keywords(row)}
    titles = tr_fold(f"{row['title_tr']} {row['title_en']}")
    hay = " ".join([tr_fold(row["id"].replace("_", " ")), titles, *map(tr_fold, _keywords(row))])
    return whole, titles, hay


def _rank(table: pd.DataFrame, text: str, partial: bool = False) -> pd.DataFrame:
    """Rows matching every word (best first); with ``partial``, rows matching any word.

    Within a tier, rows matching rarer words come first: "yaşlı" (one dataset) counts
    for more than "nüfus" (many datasets).
    """
    query = tr_fold(text).strip()
    tokens, _ = _tokens(text)
    rows = [_hay(row) for _, row in table.iterrows()]
    spread = {t: sum(_hit(t, hay) for _, _, hay in rows) or 1 for t in tokens}
    tiers: list[int] = []
    weights: list[float] = []
    for whole, titles, hay in rows:
        matched = [t for t in tokens if _hit(t, hay)]
        weights.append(-sum(1 / spread[t] for t in matched))
        if query in whole:
            tiers.append(0)
        elif all(_hit(t, titles) for t in tokens):
            tiers.append(1)
        elif len(matched) == len(tokens):
            tiers.append(2)
        elif partial and matched:
            tiers.append(3)
        else:
            tiers.append(-1)
    out = table.assign(_tier=tiers, _weight=weights, _order=range(len(table)))
    out = out[out["_tier"] >= 0].sort_values(["_tier", "_weight", "_order"])
    ranked: pd.DataFrame = out.drop(columns=["_tier", "_weight", "_order"])
    return ranked


def _closest(text: str, table: pd.DataFrame) -> str | None:
    vocab: dict[str, str] = {}
    for _, row in table.iterrows():
        for phrase in [row["id"], *_keywords(row), *str(row["title_tr"]).split()]:
            vocab.setdefault(tr_fold(phrase), phrase)
    folded = tr_fold(text)
    # a typo rarely changes the first letter; without this "wages" becomes "ages"
    same_start = [w for w in vocab if w[:1] == folded[:1]]
    match = difflib.get_close_matches(folded, same_start, n=1, cutoff=0.75)
    return vocab[match[0]] if match else None


def _entry(i: int, row: pd.Series) -> str:
    title = f"{row['title_en']} / {row['title_tr']}"
    head = f"{i}. {title} ({_FREQUENCY[row['frequency']]}, {_LEVELS[row['levels']]})"
    if row["coverage"]:
        head += f", {row['coverage']}"
    return f"{head}\n   {row['example']}\n"


_SDMX: tuple[pd.DataFrame, pd.DataFrame] | None = None  # the list it was made from, and it


def _sdmx() -> pd.DataFrame:
    """The SDMX catalog shaped like the search catalog (its topic searchable as keywords)."""
    global _SDMX
    cat = _sdmx_catalog.current()
    if _SDMX is None or _SDMX[0] is not cat:
        shaped = cat.assign(
            keywords=cat["topic_tr"],
            levels="",
            coverage="",
            example=[f'tuik.get("{i}")' for i in cat["id"]],
        )
        _SDMX = (cat, shaped)
    return _SDMX[1]


def _sdmx_entry(i: int, row: pd.Series) -> str:
    kind = ", ".join(x for x in (row["frequency"], "SDMX", _SDMX_NOTE) if x)
    head = f"{i}. {row['id']} — {row['title_en']} / {row['title_tr'] or row['title_en']} ({kind})"
    if row["no_data"]:
        head += " (no data published)"
    return f"{head}\n   {row['example']}\n"


def _sdmx_lines(found: pd.DataFrame) -> list[str]:
    n = len(found)
    verb = "needs" if n == 1 else "need"
    lines = [f"{n} SDMX table{'' if n == 1 else 's'} ({verb} TUIK_API_KEY):\n"]
    lines += [
        _sdmx_entry(i, row) for i, (_, row) in enumerate(found.head(_SDMX_SHOWN).iterrows(), 1)
    ]
    if n > _SDMX_SHOWN:
        lines.append(f"… and {n - _SDMX_SHOWN} more; use as_frame=True\n")
    return lines


def search(text: str = "", *, as_frame: bool = False) -> pd.DataFrame | None:
    """Search the catalog in Turkish or English and print ready-to-run code.

    Case and Turkish letters are ignored ("issizlik" finds "işsizlik"); a misspelled
    word is redirected to the closest one, and the redirect is shown. An empty
    ``text`` lists every dataset by topic. By default the results are printed and
    ``None`` is returned; ``as_frame=True`` returns them as a table instead
    (columns ``id``, ``title_tr``, ``frequency``, ``levels``, ``coverage``,
    ``example``, ``source``) and prints nothing.

    TÜİK's SDMX tables (ids starting with ``DF_``) are searched too and listed after
    the catalog datasets; they need your own free API key in ``TUIK_API_KEY``.
    ``source`` is ``"catalog"`` or ``"sdmx"``.
    """
    if not isinstance(text, str):
        raise TypeError(f"search text must be a str, not {type(text).__name__}")
    table = registry()
    sdmx = _sdmx()
    lines: list[str] = []
    if not text.strip():
        found = table
        sdmx_found = sdmx
        for topic in dict.fromkeys(table["topic_tr"]):
            lines.append(f"## {_TOPICS_EN.get(topic, topic)} / {topic}\n")
            for i, (_, row) in enumerate(table[table["topic_tr"] == topic].iterrows(), 1):
                lines.append(_entry(i, row))
        lines.append("## SDMX tables (need TUIK_API_KEY)\n")
        counts = sdmx.groupby("topic_tr", sort=False).size()
        for topic in sorted(counts.index, key=tr_fold):
            lines.append(f"- {topic}: {counts[topic]} table{'' if counts[topic] == 1 else 's'}")
        lines.append('\nFind them with words, e.g. tuik.search("üretici fiyat").')
    else:
        found = _rank(table, text)
        sdmx_found = _rank(sdmx, text)
        if found.empty:
            close = _closest(text, table)
            if close is None:
                # typo fallback word by word: "nufus artis hizi" -> closest catalog words
                words, _ = _tokens(text)
                fixed = [_closest(w, table) or w for w in words]
                if fixed != words:
                    close = " ".join(fixed)
            if close is not None and not _rank(table, close).empty:
                found = _rank(table, close)
                if sdmx_found.empty:
                    sdmx_found = _rank(sdmx, close)
                lines.append(f'No results for "{text}"; showing the closest match "{close}":')
        if found.empty:
            found = _rank(table, text, partial=True)
        if found.empty and sdmx_found.empty:
            lines.append(
                f'No results for "{text}". If the data you need is not in the catalog, '
                f"you can ask for it at {ISSUES_URL}"
            )
        elif not found.empty:
            lines.append(f"{len(found)} result{'' if len(found) == 1 else 's'}:\n")
            lines.extend(_entry(i, row) for i, (_, row) in enumerate(found.iterrows(), 1))
            _, province = _tokens(text)
            if province is not None:
                lines.append(
                    f'For {province} only, add province="{province}" to datasets with a '
                    f'province level, e.g. tuik.get("{found.iloc[0]["id"]}", province="{province}")'
                )
        if not sdmx_found.empty:
            lines.extend(_sdmx_lines(sdmx_found))
    if as_frame:
        out: pd.DataFrame = pd.concat(
            [found[_COLUMNS].assign(source="catalog"), sdmx_found[_COLUMNS].assign(source="sdmx")],
            ignore_index=True,
        )
        return out
    print("\n".join(lines).rstrip("\n"))
    return None
