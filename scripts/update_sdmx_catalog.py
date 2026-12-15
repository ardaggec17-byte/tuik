"""Refresh ``src/tuik/data/sdmx_catalog.csv`` from TÜİK's own list of SDMX tables.

Usage: python scripts/update_sdmx_catalog.py [--check]

Needs ``TUIK_API_KEY``. ``--check`` prints the differences as Markdown (nothing when
there are none) and writes nothing; the weekly workflow puts that text in an issue.
Without it the csv is rewritten. TÜİK's list does not say how often a table appears,
so one small request per new or empty table asks for its frequency.

The csv holds metadata only, never TÜİK data. The size flag (``large``) comes from
``scripts/build_sdmx_catalog.py``, which needs the downloaded tables.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from tuik._sdmx_catalog import _bundled, changes, download, summary
from tuik._sdmx_filter import available
from tuik.errors import TuikAuthError, TuikError

OUT = Path(__file__).resolve().parents[1] / "src" / "tuik" / "data" / "sdmx_catalog.csv"
FREQ_NAMES = {"A": "annual", "Q": "quarterly", "M": "monthly"}


def markdown(found: pd.DataFrame) -> str:
    def cell(text: object) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ")

    lines = [
        f"TÜİK's list of SDMX tables differs from the bundled one: **{summary(found)}**.",
        "",
        "Refresh it with `python scripts/update_sdmx_catalog.py`.",
        "",
        "| Change | Table | Title | Detail |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r.change} | `{r.id}` | {cell(r.title_tr)} | {cell(r.detail)} |"
        for r in found.itertuples()
    ]
    return "\n".join(lines)


def frequency(codes: list[str]) -> str:
    return "mixed" if len(codes) > 1 else FREQ_NAMES.get("".join(codes), "")


def complete(new: pd.DataFrame, ids: list[str]) -> pd.DataFrame:
    """``new`` with the frequency of ``ids``, and ``no_data`` cleared where TÜİK has data."""
    for i in ids:
        at = new["id"] == i
        try:
            used, _ = available(i, str(new.loc[at, "version"].iloc[0]))
        except TuikAuthError:
            raise
        except TuikError as exc:
            print(f"{i}: not confirmed ({str(exc)[:80]})", file=sys.stderr)
            continue
        new.loc[at, "frequency"] = frequency(used.get("FREQ", []))
        new.loc[at, "no_data"] = False
        print(f"{i}: {new.loc[at, 'frequency'].iloc[0] or 'no frequency'}", file=sys.stderr)
    return new


def main(argv: list[str]) -> None:
    if argv not in ([], ["--check"]):
        raise SystemExit(__doc__)
    old = _bundled()
    new = download(old)
    found = changes(old, new)
    if argv:
        if not found.empty:
            print(markdown(found))
        return
    added = list(found.loc[found["change"] == "new", "id"])
    new = complete(new, added + list(new.loc[new["no_data"], "id"]))
    new.to_csv(OUT, index=False, encoding="utf-8", lineterminator="\n")
    print(f"{len(new)} tables ({summary(found) or 'no change'}) -> {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    main(sys.argv[1:])
