import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "catalog_table", ROOT / "scripts" / "catalog_table.py"
)
assert _spec is not None and _spec.loader is not None
catalog_table = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(catalog_table)


@pytest.mark.parametrize(
    ("lang", "file"),
    [(lang, file) for lang, t in catalog_table._TEXT.items() for file in t["files"]],
)
def test_readme_catalog_matches_registry(lang: str, file: str) -> None:
    text = (ROOT / file).read_text(encoding="utf-8")
    assert catalog_table.section(text) == catalog_table.render(lang), (
        f"{file} catalog is out of date: run python scripts/catalog_table.py"
    )


def test_catalog_lists_education() -> None:
    assert "| `education` | Educational attainment |" in catalog_table.render("en")
