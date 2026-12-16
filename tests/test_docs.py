"""The documentation site: real code, the same pages in both languages, no dead links."""

from __future__ import annotations

import importlib
import inspect
import re
from pathlib import Path

import pytest
from tests import doc_code

import tuik
from tuik.registry import registry

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PAGES = sorted([*DOCS.glob("tr/*.md"), *DOCS.glob("en/*.md")])
CONFIGS = {"tr": "mkdocs.yml", "en": "mkdocs.en.yml"}


def _id(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_code_on_the_page_is_real(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    doc_code.check_calls(text)
    doc_code.check_sdmx_ids(text)


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_links_and_images_exist(page: Path) -> None:
    for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
        if not target.startswith(("http://", "https://")):
            assert (page.parent / target.split("#")[0]).is_file(), target


@pytest.mark.parametrize("lang", CONFIGS)
def test_every_page_is_in_the_menu(lang: str) -> None:
    config = (ROOT / CONFIGS[lang]).read_text(encoding="utf-8")
    menu = re.findall(r": (\S+\.md)$", config, re.MULTILINE)
    assert sorted(menu) == sorted(p.name for p in PAGES if p.parent.name == lang)


def test_both_languages_have_the_same_pages_and_code() -> None:
    for page in DOCS.glob("tr/*.md"):
        tr = page.read_text(encoding="utf-8")
        en = (DOCS / "en" / page.name).read_text(encoding="utf-8")
        assert len(re.findall(r"^#+ ", tr, re.MULTILINE)) == len(
            re.findall(r"^#+ ", en, re.MULTILINE)
        ), page.name
        names = [
            [call.func.attr for call in doc_code.calls(text)]  # type: ignore[attr-defined]
            for text in (tr, en)
        ]
        assert names[0] == names[1], page.name


@pytest.mark.parametrize("lang", CONFIGS)
def test_every_public_name_has_a_reference(lang: str) -> None:
    text = (DOCS / lang / "reference.md").read_text(encoding="utf-8")
    # "search" is a module too, so its function is written tuik.search.search
    listed = re.findall(r"^::: tuik\.(?:\w+\.)?(\w+)$", text, re.MULTILINE)
    assert sorted(listed) == sorted(n for n in tuik.__all__ if n != "__version__")
    for path in re.findall(r"^::: (\S+)$", text, re.MULTILINE):
        module, _, name = path.rpartition(".")
        shown = getattr(importlib.import_module(module), name)
        assert not inspect.ismodule(shown), path


@pytest.mark.parametrize("lang", CONFIGS)
def test_the_number_of_datasets_is_right(lang: str) -> None:
    text = (DOCS / lang / "index.md").read_text(encoding="utf-8")
    count = int((registry()["frequency"] != "").sum())
    assert re.search(rf"\*\*{count} (hazır|ready)", text)
