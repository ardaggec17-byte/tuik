"""llms.txt is what AI assistants read: every name and call in it must be real."""

from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

import tuik
from tuik._sdmx_catalog import sdmx_catalog
from tuik.registry import registry, resolve

TEXT = (Path(__file__).resolve().parent.parent / "llms.txt").read_text(encoding="utf-8")
BLOCKS = re.findall(r"```python\n(.*?)```", TEXT, re.DOTALL)
INLINE = re.findall(r"`(tuik\.\w+\([^`]*\))`", TEXT)


def _calls() -> list[ast.Call]:
    trees = [ast.parse(code) for code in [*BLOCKS, *INLINE]]
    return [
        node
        for tree in trees
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "tuik"
    ]


def _first(call: ast.Call) -> str | None:
    arg = call.args[0] if call.args else None
    return arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None


def test_every_public_name_is_described() -> None:
    missing = [n for n in tuik.__all__ if n != "__version__" and f"tuik.{n}" not in TEXT]
    assert missing == []


def test_every_call_fits_the_real_signature() -> None:
    assert len(_calls()) > 30
    for call in _calls():
        assert isinstance(call.func, ast.Attribute)
        name = call.func.attr
        assert name in tuik.__all__, name
        if not (call.args or call.keywords) or (_first(call) or "").startswith("<"):
            continue  # the name of a function in a sentence, or a placeholder
        func = getattr(tuik, name)
        target = _first(call) if name == "get" else None
        positional = len(call.args)
        if target is not None:
            func = tuik.sdmx_table if target.startswith("DF_") else resolve(target)
            positional -= 0 if target.startswith("DF_") else 1
        keywords = {k.arg: None for k in call.keywords if k.arg}
        inspect.signature(func).bind(*[None] * positional, **keywords)


def test_every_dataset_is_listed_with_its_years() -> None:
    for row in registry().to_dict("records"):
        assert f"`{row['id']}`" in TEXT, row["id"]
        years = re.findall(r"\b\d{4}\b", str(row["coverage"]))
        if row["frequency"] == "annual" and len(years) == 2:
            line = next(x for x in TEXT.splitlines() if x.startswith(f"- `{row['id']}`"))
            assert years[0] in line, row["id"]


def test_every_sdmx_id_exists() -> None:
    ids = set(re.findall(r"\bDF_[A-Z0-9_]+\b", TEXT))
    assert ids and ids <= set(sdmx_catalog()["id"])
