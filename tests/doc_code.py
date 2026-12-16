"""Checks for the ``tuik`` calls written in documents (llms.txt and the site)."""

from __future__ import annotations

import ast
import inspect
import re

import tuik
from tuik._sdmx_catalog import sdmx_catalog
from tuik.registry import resolve


def blocks(text: str) -> list[str]:
    """The Python code blocks of a Markdown text."""
    return re.findall(r"```python\n(.*?)```", text, re.DOTALL)


def calls(text: str) -> list[ast.Call]:
    """Every ``tuik.name(...)`` call in the code blocks and inline code of ``text``."""
    inline = re.findall(r"`(tuik\.\w+\([^`]*\))`", text)
    return [
        node
        for code in [*blocks(text), *inline]
        for node in ast.walk(ast.parse(code))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "tuik"
    ]


def _first(call: ast.Call) -> str | None:
    arg = call.args[0] if call.args else None
    return arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None


def check_calls(text: str) -> None:
    """Each call names a public function and fits its real signature."""
    for call in calls(text):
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


def check_sdmx_ids(text: str) -> set[str]:
    """Every ``DF_`` id in ``text`` is one of TÜİK's tables; returns them."""
    ids = set(re.findall(r"\bDF_[A-Z0-9_]+\b", text))
    assert ids <= set(sdmx_catalog()["id"])
    return ids
