"""llms.txt is what AI assistants read: every name and call in it must be real."""

from __future__ import annotations

import re
from pathlib import Path

from tests import doc_code

import tuik
from tuik.registry import registry

TEXT = (Path(__file__).resolve().parent.parent / "llms.txt").read_text(encoding="utf-8")


def test_every_public_name_is_described() -> None:
    missing = [n for n in tuik.__all__ if n != "__version__" and f"tuik.{n}" not in TEXT]
    assert missing == []


def test_every_call_fits_the_real_signature() -> None:
    assert len(doc_code.calls(TEXT)) > 30
    doc_code.check_calls(TEXT)


def test_every_dataset_is_listed_with_its_years() -> None:
    for row in registry().to_dict("records"):
        assert f"`{row['id']}`" in TEXT, row["id"]
        years = re.findall(r"\b\d{4}\b", str(row["coverage"]))
        if row["frequency"] == "annual" and len(years) == 2:
            line = next(x for x in TEXT.splitlines() if x.startswith(f"- `{row['id']}`"))
            assert years[0] in line, row["id"]


def test_every_sdmx_id_exists() -> None:
    assert doc_code.check_sdmx_ids(TEXT)
